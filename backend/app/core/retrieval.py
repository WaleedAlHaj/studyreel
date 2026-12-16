"""
Retrieval for "Ask the lecture": finds the parts of the lecture most relevant to a
question, so the AI answers from what the professor actually said.

Uses BM25, the classic keyword-ranking formula behind many search engines. No extra
services or embeddings needed, it's fast, and results are easy to inspect. (Swapping in
vector embeddings later only means replacing this module.)
"""
import math
import re
from collections import Counter
from dataclasses import dataclass

from .models import LectureAnalysis, TranscriptChunk

STOPWORDS = set("""
a an and are as at be but by can could did do does for from had has have how i if in into is it its
just me my of on or our so that the their them then there these they this to too was we were what
when where which who why will with would you your about also more much very than like get got let
explain tell please again lecture professor says said talk talking mean means
work works working happen happens happening thing things make makes give example simple terms detail
way ways kind use using used help show need want know does doing done one
""".split())

K1 = 1.5
B = 0.75


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    # Light stemming so "recursion"/"recursive" and "cases"/"case" match.
    out = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        for suffix in ("ions", "ion", "ive", "ing", "es", "s"):
            if w.endswith(suffix) and len(w) - len(suffix) >= 4:
                w = w[: -len(suffix)]
                break
        out.append(w)
    return out


@dataclass
class Passage:
    start: float
    end: float
    text: str
    kind: str  # "transcript" | "notes"


def build_passages(analysis: LectureAnalysis, transcript: list[TranscriptChunk]) -> list[Passage]:
    """Everything the chat can draw on: the transcript (if any) plus the study notes for each topic."""
    passages = [Passage(c.start, c.end, c.text, "transcript") for c in transcript if c.text.strip()]
    for s in analysis.sections:
        notes = f"{s.title}. {s.summary} " + " ".join(s.key_points)
        passages.append(Passage(s.start, s.end, notes, "notes"))
    for e in analysis.emphasis:
        passages.append(Passage(e.time, e.time + 15, f'The professor said: "{e.quote}" ({e.concept})', "notes"))
    return passages


def search(passages: list[Passage], query: str, k: int = 6) -> list[Passage]:
    """Returns up to k passages ranked by BM25 relevance to the query (most relevant first)."""
    terms = tokenize(query)
    if not terms or not passages:
        return []
    docs = [tokenize(p.text) for p in passages]
    avg_len = sum(len(d) for d in docs) / len(docs) or 1
    df = Counter(t for d in docs for t in set(d))
    n = len(docs)

    scored = []
    for p, doc in zip(passages, docs):
        tf = Counter(doc)
        score = 0.0
        for t in terms:
            if t not in tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * tf[t] * (K1 + 1) / (tf[t] + K1 * (1 - B + B * len(doc) / avg_len))
        if score > 0:
            scored.append((score, p))
    scored.sort(key=lambda x: (-x[0], x[1].start))
    return [p for _, p in scored[:k]]
