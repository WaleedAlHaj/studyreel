"""
Exam radar: ranks the lecture's topics by how strongly the professor signalled
they matter, and explains why.

The AI only *finds* the signals (quotes and the concepts each section covers).
The scoring is plain, deterministic code: easy to test, easy to explain, and
the same lecture always gets the same ranking.

Signals, per section:
  - explicit exam mentions ("this will be on the exam")          strongest
  - importance cues ("make sure you understand this")
  - warnings about common mistakes
  - repetition: the professor comes back to the same concept in other sections
  - time spent: share of the lecture devoted to the section
"""
from collections import Counter

from pydantic import BaseModel

from .models import CueType, LectureAnalysis, Section

WEIGHTS = {
    CueType.exam_mention: 5.0,
    CueType.importance: 2.5,
    CueType.warning: 1.5,
    CueType.repetition: 1.5,
}
TIME_WEIGHT = 4.0          # a section that is the whole lecture would add 4 points
REPEAT_WEIGHT = 1.0        # per extra section that revisits one of this section's concepts
HEATMAP_BINS = 60


class RadarItem(BaseModel):
    section_index: int
    title: str
    start: float
    end: float
    score: float
    level: str               # "high" | "medium" | "low"
    reasons: list[str]


class Radar(BaseModel):
    ranking: list[RadarItem]
    heatmap: list[float]      # HEATMAP_BINS values from 0 to 1 across the video


def _fmt(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def _section_at(sections: list[Section], time: float) -> int | None:
    for i, s in enumerate(sections):
        if s.start <= time < s.end or (i == len(sections) - 1 and time == s.end):
            return i
    return None


def build_radar(a: LectureAnalysis) -> Radar:
    sections = a.sections
    scores = [0.0] * len(sections)
    reasons: list[list[str]] = [[] for _ in sections]

    # 1. Professor's cues, attributed to the section they happen in.
    for e in sorted(a.emphasis, key=lambda e: e.time):
        i = _section_at(sections, e.time)
        if i is None:
            continue
        scores[i] += WEIGHTS[e.cue]
        label = {
            CueType.exam_mention: "Said it's on the exam",
            CueType.importance: "Stressed as important",
            CueType.warning: "Warned about a common mistake",
            CueType.repetition: "Explained it again",
        }[e.cue]
        reasons[i].append(f'{label} at {_fmt(e.time)}: "{e.quote}"')

    # 2. Repetition: concepts that come up in several sections.
    concept_counts = Counter(c for s in sections for c in set(s.concepts))
    for i, s in enumerate(sections):
        revisits = sum(concept_counts[c] - 1 for c in set(s.concepts))
        if revisits:
            scores[i] += REPEAT_WEIGHT * revisits
            repeated = sorted(c for c in set(s.concepts) if concept_counts[c] > 1)
            reasons[i].append(f"Comes up again elsewhere in the lecture: {', '.join(repeated)}")

    # 3. Time spent.
    for i, s in enumerate(sections):
        share = (s.end - s.start) / a.duration
        scores[i] += TIME_WEIGHT * share
        minutes = (s.end - s.start) / 60
        if share >= 0.15:
            reasons[i].append(f"{minutes:.0f} min of the lecture ({share:.0%})")

    top = max(scores) if scores else 0
    ranking = []
    for i, s in enumerate(sections):
        relative = scores[i] / top if top else 0
        level = "high" if relative >= 0.66 else "medium" if relative >= 0.33 else "low"
        ranking.append(RadarItem(
            section_index=i, title=s.title, start=s.start, end=s.end,
            score=round(scores[i], 2), level=level, reasons=reasons[i],
        ))
    ranking.sort(key=lambda r: (-r.score, r.start))

    return Radar(ranking=ranking, heatmap=build_heatmap(a, scores))


def build_heatmap(a: LectureAnalysis, section_scores: list[float]) -> list[float]:
    """Intensity across the video: section scores as a base, with spikes at each cue."""
    bins = [0.0] * HEATMAP_BINS
    width = a.duration / HEATMAP_BINS
    for b in range(HEATMAP_BINS):
        mid = (b + 0.5) * width
        i = _section_at(a.sections, mid)
        if i is not None:
            bins[b] = section_scores[i] * 0.3
    for e in a.emphasis:
        b = min(HEATMAP_BINS - 1, int(e.time / width))
        bins[b] += WEIGHTS[e.cue]
    peak = max(bins) or 1
    return [round(v / peak, 3) for v in bins]
