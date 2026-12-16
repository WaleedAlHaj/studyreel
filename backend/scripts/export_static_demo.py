"""
Exports lectures you've already analyzed into static files for the online demo
(GitHub Pages). The demo website loads these files instead of talking to the backend,
so it needs no server and no API key.

    python scripts/export_static_demo.py --lectures 1 4

Lecture IDs are the ones in the address bar, e.g. #/lecture/4. The sample lecture is
always included. Output goes to frontend/public/demo-data/.
"""
import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.models import LectureAnalysis  # noqa: E402
from app.core.radar import build_radar  # noqa: E402
from app.demo.lecture import DEMO_ANALYSIS  # noqa: E402
from app.demo.transcript import DEMO_TRANSCRIPT  # noqa: E402

DEMO_VIDEO = ROOT / "app" / "demo" / "demo-lecture.mp4"
DEFAULT_OUT = ROOT.parent / "frontend" / "public" / "demo-data"


def lecture_record(new_id: int, source: dict, analysis: LectureAnalysis, transcript: list[dict]) -> dict:
    return {
        "id": new_id,
        "status": "ready",
        "error": None,
        "source": source,
        "analysis": analysis.model_dump(),       # includes quiz answers: the demo grades in the browser
        "radar": build_radar(analysis).model_dump(),
        "has_transcript": bool(transcript),
        "transcript": transcript,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lectures", type=int, nargs="*", default=[], help="IDs of analyzed YouTube lectures to include")
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "studyreel.db")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    out: Path = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    records = [lecture_record(
        1, {"type": "demo", "youtube_id": None, "video_url": "demo-data/demo-lecture.mp4"},
        DEMO_ANALYSIS, [c.model_dump() for c in DEMO_TRANSCRIPT],
    )]
    shutil.copy(DEMO_VIDEO, out / "demo-lecture.mp4")

    if args.lectures:
        conn = sqlite3.connect(args.db)
        for lecture_id in args.lectures:
            row = conn.execute(
                "SELECT source_type, youtube_id, status, analysis_json, transcript_json FROM lecture WHERE id = ?",
                (lecture_id,),
            ).fetchone()
            if row is None or row[2] != "ready" or not row[3]:
                sys.exit(f"Lecture {lecture_id} isn't an analyzed lecture in {args.db}")
            source_type, youtube_id, _, analysis_json, transcript_json = row
            if source_type != "youtube":
                sys.exit(f"Lecture {lecture_id} is an uploaded video; only YouTube lectures can go in the public demo")
            records.append(lecture_record(
                len(records) + 1, {"type": "youtube", "youtube_id": youtube_id, "video_url": None},
                LectureAnalysis.model_validate_json(analysis_json), json.loads(transcript_json) if transcript_json else [],
            ))

    for r in records:
        (out / f"lecture-{r['id']}.json").write_text(json.dumps(r), encoding="utf-8")
    index = [{"id": r["id"], "status": "ready", "source_type": r["source"]["type"], "title": r["analysis"]["title"]}
             for r in records]
    (out / "lectures.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    for r in index:
        print(f"  lecture-{r['id']}.json  {r['title']}")
    print(f"Exported {len(records)} lectures to {out}")


if __name__ == "__main__":
    main()
