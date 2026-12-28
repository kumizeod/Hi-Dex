"""Make a short, silent MP4 and eight-frame overview locally. Never calls git."""
import argparse
import json
import math
import shutil
import subprocess
from pathlib import Path


def encoder():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise SystemExit("Use an existing environment with ffmpeg or imageio-ffmpeg.") from exc


def run(source, out, start, duration):
    if not source.is_file():
        raise ValueError("Missing local video")
    if not math.isfinite(start) or start < 0 or not 1 <= duration <= 30:
        raise ValueError("Select a finite start in seconds and a duration of 1 to 30 seconds")
    cmd = [encoder(), "-hide_banner", "-loglevel", "error", "-nostdin", "-n"]
    out.mkdir(parents=True, exist_ok=False)
    video, overview = out / "clip.mp4", out / "overview.jpg"
    subprocess.run(cmd + ["-ss", str(start), "-i", str(source.resolve()), "-t", str(duration),
        "-map", "0:v:0", "-map_metadata", "-1", "-map_chapters", "-1", "-an",
        "-vf", "scale=w='min(1280,iw)':h=-2:force_divisible_by=2,setsar=1,pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(video)], check=True)
    subprocess.run(cmd + ["-i", str(video), "-an", "-vf",
        f"fps=8/{duration}:round=near,scale=400:-2,tile=4x2:padding=3:margin=3",
        "-frames:v", "1", "-q:v", "3", str(overview)], check=True)
    if not overview.is_file() or not overview.stat().st_size:
        raise ValueError("No preview frames. Check source duration and choose a new output path.")
    info = dict(start_s=start, requested_duration_s=duration,
                overview="4 by 2, left to right, top row first. Approximate timing only.",
                mp4_bytes=video.stat().st_size, jpeg_bytes=overview.stat().st_size)
    (out / "media.json").write_text(json.dumps(info, indent=2) + chr(10), encoding="utf-8")
    print("Review clip.mp4 and overview.jpg before sharing. Record exact control ticks separately.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--start", type=float, default=0.)
    p.add_argument("--duration", type=float, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    run(args.source, args.out, args.start, args.duration)
