"""Memory-only sanitization and Google screening. Never log media or provider replies."""
import hashlib
from io import BytesIO
import math
import subprocess
from urllib.parse import urlsplit

from PIL import Image, ImageOps
import requests

from policy import MAX_BYTES, MAX_PIXELS, Refused, require

# Map EXIF orientation to a lossless DCT transform. Never trim edge blocks.
ORIENTATION = {1: [], 2: ["-flip", "horizontal"], 3: ["-rotate", "180"],
               4: ["-flip", "vertical"], 5: ["-transpose"], 6: ["-rotate", "90"],
               7: ["-transverse"], 8: ["-rotate", "270"]}


def difference_hash(picture):
    grid = picture.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    value = 0
    for y in range(0, 72, 9):
        for x in range(y, y + 8):
            value = (value << 1) | (grid[x] > grid[x + 1])
    return f"{value:016x}"


def sanitize(raw):
    require(0 < len(raw) <= MAX_BYTES, 413)
    try:
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as original:
            require(original.format in ("JPEG", "PNG", "WEBP") and
                    getattr(original, "n_frames", 1) == 1 and not getattr(original, "is_animated", False))
            require(max(original.size) <= 32768 and original.width * original.height <= MAX_PIXELS, 413)
            # No hidden RGB behind alpha or secondary frames.
            require(original.mode in ("RGB", "L", "P", "RGBA", "LA"))
            if original.has_transparency_data:
                require(original.convert("RGBA").getchannel("A").getextrema() == (255, 255))
            orientation = original.getexif().get(274, 1)
            require(orientation in ORIENTATION)
            original.load()
            data = None
            if original.format == "JPEG":
                # Regenerate the coded stream without APP/COM payloads, EXIF or trailing data.
                result = subprocess.run(
                    ["jpegtran", "-copy", "none", "-perfect", *ORIENTATION[orientation]],
                    input=raw, capture_output=True, timeout=12)
                if result.returncode == 0:
                    data, ext = result.stdout, "jpg"
                elif orientation == 1 or b"not perfect" not in result.stderr:
                    raise Refused()
            if data is None:
                frame = ImageOps.exif_transpose(original).convert("RGB")
                frame.info.clear()
                out = BytesIO()
                frame.save(out, format="PNG", compress_level=2)
                data, ext = out.getvalue(), "png"
            source = original.format.lower()
            expected = original.size if orientation < 5 else original.size[::-1]
        require(len(data) < 20_000_000, 413)
        with Image.open(BytesIO(data)) as clean:
            require(clean.size == expected and not clean.getexif())
            fingerprint = difference_hash(clean)
            return data, {"width": clean.width, "height": clean.height, "source": source,
                          "ext": ext, "sha256": hashlib.sha256(data).hexdigest(),
                          "dhash": fingerprint}
    except (ValueError, OSError, SyntaxError, TypeError, IndexError, Image.DecompressionBombError,
            subprocess.TimeoutExpired):
        raise Refused() from None


def vision_decision(client, data):
    """SafeSearch alone can never authorize a submission."""
    from google.cloud import vision
    result = client.safe_search_detection(image=vision.Image(content=data), timeout=12, retry=None)
    require(not result.error.code and not result.error.message, 503)
    annotation = result.safe_search_annotation
    scores = [getattr(annotation, name) for name in ("adult", "violence", "medical", "racy")]
    require(all(1 <= score <= 5 for score in scores), 503)
    return "reject" if max(scores) >= vision.Likelihood.POSSIBLE else "clear"


class Screening:
    """The two partner functions are injected only after partner and responder qualification."""
    def __init__(self, vision_client, specialist, escalate):
        self.client = vision_client
        self.specialist = specialist
        self.escalate = escalate

    def screen(self, data):
        general = vision_decision(self.client, data)
        # Run the specialist even when general moderation would reject an image.
        result = self.specialist(data)
        if result == "escalate":
            self.escalate(data)
            return False
        require(result in ("clear", "reject"), 503)
        return general == result == "clear"


def replay(endpoint, token, model, data, ext, *, identity):
    """Only replay on the pinned private Google Cloud Run Tintype API."""
    url = urlsplit(endpoint)
    require(url.scheme == "https" and url.netloc.endswith(".run.app") and
            url.hostname == url.netloc and not url.path and not url.query and not url.fragment, 503)
    require(bool(token) and bool(identity), 503)
    headers = {"X-Serverless-Authorization": "Bearer " + identity}
    health = requests.get(endpoint + "/health", headers=headers, timeout=12, allow_redirects=False)
    require(health.status_code == 200 and health.json().get("version") == model and
            "demo" not in health.json(), 503)
    response = requests.post(endpoint + "/v1/detect", headers={**headers, "Authorization": "Bearer " + token},
                             files={"file": ("photo." + ext, data)}, params={"mode": "standard"},
                             timeout=25, allow_redirects=False)
    require(response.status_code == 200, 503)
    result = response.json()
    score = result.get("score")
    require(result.get("kind") == "image" and result.get("profile") == "default" and
            result.get("mode", "standard") == "standard" and
            type(score) in (float, int) and math.isfinite(score) and 0 <= score <= 1 and
            result.get("verdict") == ("ai-generated" if score > .5 else "likely-real"), 503)
    return score
