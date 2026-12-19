Both one-second clips were created from FFmpeg's geometric test pattern.

```sh
ffmpeg -f lavfi -i 'testsrc2=size=96x64:rate=12:duration=1' \
  -c:v libx264 -pix_fmt yuv420p -movflags +faststart -map_metadata -1 video.mp4

ffmpeg -f lavfi -i 'testsrc2=size=98x66:rate=12:duration=1' \
  -c:v libx265 -x265-params 'pools=none:frame-threads=1:log-level=error' \
  -pix_fmt yuv420p -movflags +faststart -map_metadata -1 -tag:v hvc1 hevc.mp4
```

The VP9 and VP8 fixtures were made with FFmpeg 9.0.2 and libvpx. The reader
tests compare every decoded plane with libvpx's output for the same file,
`ffmpeg -c:v libvpx-vp9 -i FILE -fps_mode passthrough -f rawvideo -pix_fmt yuv420p -`
(`-c:v libvpx` for VP8).

`vp9.mp4` has twelve frames with a key frame every fourth, and alt-ref
frames hidden in superframes.

```sh
ffmpeg -f lavfi -i 'testsrc2=size=96x64:rate=12:duration=1' \
  -c:v libvpx-vp9 -crf 30 -b:v 0 -g 4 -threads 1 -pix_fmt yuv420p \
  -movflags +faststart -map_metadata -1 -fflags +bitexact -flags:v +bitexact vp9.mp4
```

`vp9.webm` is 35x27 (odd, for the chroma rounding), tagged BT.709, with
eight unevenly spaced frames beside an audio track longer than the video.

```sh
ffmpeg -f lavfi -i 'testsrc2=size=36x28:rate=8:duration=1' -f lavfi -i 'anullsrc=r=48000:cl=mono:d=2' \
  -map 0:v -map 1:a -vf 'crop=35:27:0:0:exact=1,setpts=if(lt(N\,4)\,N\,2*N-4)/(8*TB)' -fps_mode passthrough \
  -c:v libvpx-vp9 -crf 30 -b:v 0 -threads 1 -pix_fmt yuv420p -colorspace bt709 -c:a libopus \
  -fflags +bitexact -flags:v +bitexact -flags:a +bitexact -metadata encoder= vp9.webm
```

`vp9-444.mp4` is VP9 profile 1 (4:4:4), which the reader refuses.

```sh
ffmpeg -f lavfi -i 'testsrc2=size=16x16:rate=2:duration=1' \
  -c:v libvpx-vp9 -crf 30 -b:v 0 -threads 1 -pix_fmt yuv444p \
  -movflags +faststart -map_metadata -1 -fflags +bitexact -flags:v +bitexact vp9-444.mp4
```

`vp8.webm` comes from the VP8 study: eight frames, uneven presentation
spacing, and audio longer than the visible video.

```sh
ffmpeg -f lavfi -i 'testsrc2=size=34x26:rate=8:duration=1' -f lavfi -i 'anullsrc=r=48000:cl=mono:d=2' \
  -map 0:v -map 1:a -vf 'setpts=if(lt(N\,4)\,N\,2*N-4)/(8*TB)' -fps_mode passthrough \
  -c:v libvpx -threads 1 -deadline good -b:v 100k -c:a libopus -fflags +bitexact \
  -flags:v +bitexact -flags:a +bitexact -metadata encoder= vp8.webm
```

The photos in `heic/` were made on macOS with Pillow and `sips`. They show one
picture, 96 by 64 pixels, in four plain colours: as it is, stored on its side
(EXIF orientation 6), stored on its side and mirrored (orientation 7), tagged
Display P3 instead of sRGB, and with a transparency ramp.

```python
from PIL import Image
picture = Image.new("RGB", (96, 64))
for at, colour in {(0, 0): (200, 60, 60), (48, 0): (60, 170, 70), (0, 32): (60, 80, 190), (48, 32): (210, 190, 70)}.items():
    picture.paste(colour, (*at, at[0] + 48, at[1] + 32))
picture.save("upright.png")
for name, orientation in {"rotated": 6, "mirrored": 7}.items():
    exif = Image.Exif()
    exif[0x0112] = orientation
    picture.save(f"{name}.png", exif=exif)
picture.save("display-p3.png", icc_profile=open("/System/Library/ColorSync/Profiles/Display P3.icc", "rb").read())
clear = picture.convert("RGBA")
clear.putalpha(Image.linear_gradient("L").resize(picture.size))
clear.save("transparent.png")
```

```sh
for name in upright rotated mirrored display-p3 transparent; do
  sips -s format heic -s formatOptions 80 $name.png --out heic/$name.heic
done
```
