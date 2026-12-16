"""
Generates the demo lecture video: a 30-minute slideshow showing each section's
title and a large clock, so it's easy to see the rewatch reel jump to the right moments.
Requires ffmpeg. The output is committed, so you only need this to regenerate it.

    python scripts/make_demo_video.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.demo.lecture import DEMO_ANALYSIS  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "app" / "demo" / "demo-lecture.mp4"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace(",", "\\,")


def main():
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not installed")
    a = DEMO_ANALYSIS
    filters = [
        f"drawtext=fontfile={FONT}:text='SAMPLE LECTURE  ·  Recursion and the Call Stack':fontsize=15:fontcolor=0x9fb8cc:x=30:y=24"
    ]
    for i, s in enumerate(a.sections):
        filters.append(
            f"drawtext=fontfile={FONT}:text='{i + 1}. {esc(s.title)}':fontsize=26:fontcolor=white:"
            f"x=30:y=90:enable='between(t,{s.start},{s.end - 0.01})'"
        )
        for j, point in enumerate(s.key_points):
            filters.append(
                f"drawtext=fontfile={FONT}:text='•  {esc(point)}':fontsize=17:fontcolor=0xd8ecff:"
                f"x=50:y={150 + j * 30}:enable='between(t,{s.start},{s.end - 0.01})'"
            )
    filters.append(
        f"drawtext=fontfile={FONT}:text='%{{eif\\:floor(t/60)\\:d\\:2}}\\:%{{eif\\:mod(floor(t)\\,60)\\:d\\:2}}':"
        f"fontsize=32:fontcolor=0xffe066:x=w-tw-30:y=h-th-24"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"color=c=0x16324a:s=640x360:r=1:d={a.duration}",
        "-f", "lavfi", "-i", f"anullsrc=r=22050:cl=mono",
        "-vf", ",".join(filters),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "34", "-g", "5", "-tune", "stillimage", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "16k", "-shortest", "-movflags", "+faststart",
        str(OUT),
    ]
    subprocess.run(cmd, check=True)
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
