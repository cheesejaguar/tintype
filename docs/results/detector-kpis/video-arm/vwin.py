"""Window rule of PROTOCOL-V11.md.  windows(path) -> uint8 (2,16,224,224,3) or None when nothing decodes."""
import subprocess
import numpy as np
FF = r'C:\ffmpeg\bin\ffmpeg.exe'
VF = "scale=w='if(lt(iw,ih),256,-2)':h='if(lt(iw,ih),-2,256)',crop=224:224"
def windows(path):
    raw = subprocess.run([FF, '-v', 'error', '-i', path, '-frames:v', '96', '-vf', VF, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    n = len(raw) // (224 * 224 * 3)
    if n == 0: return None
    fr = np.frombuffer(raw[:n * 224 * 224 * 3], np.uint8).reshape(n, 224, 224, 3)
    if n < 16: fr = np.pad(fr, ((0, 16 - n), (0, 0), (0, 0), (0, 0)), mode='reflect' if n > 16 - n else 'edge'); n = 16
    s0 = min(n // 4, max(0, n - 16)); s1 = min(6 * n // 10, max(0, n - 16))
    return np.stack([fr[s0:s0 + 16], fr[s1:s1 + 16]])
