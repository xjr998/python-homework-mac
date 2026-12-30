"""转码用户自己的屏幕录制，不制作演示证据、不覆盖已有视频。"""
import subprocess
import sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from tools.ensure_ffmpeg import ensure
ensure(root)
if len(sys.argv) != 2:
    raise SystemExit("Usage: compress_video.command /path/to/your-recording.mov")
source = Path(sys.argv[1]).expanduser().resolve()
if not source.is_file():
    raise SystemExit("Recording does not exist")
output = root.parent / "12_开发演示视频.mp4"
subprocess.run([str(root / "runtime/ffmpeg/bin/ffmpeg"), "-n", "-i", str(source),
    "-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "medium",
    "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(output)], check=True)
print("Output:", output, "bytes:", output.stat().st_size)
if output.stat().st_size > 200 * 1024 * 1024:
    raise SystemExit("Output exceeds 200MB; shorten recording or increase CRF.")
