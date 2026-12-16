import time
from collections.abc import Iterator

from app.core.chat import ChatMessage, fmt
from app.core.models import LectureAnalysis, TranscriptChunk
from app.core.retrieval import Passage, search
from app.demo.lecture import DEMO_ANALYSIS
from app.demo.transcript import DEMO_TRANSCRIPT

from .base import Source


class DemoProvider:
    """
    Works without an API key: returns the built-in sample lecture, and answers questions
    by quoting the most relevant parts of its transcript (no AI involved).
    Used for the sample lecture and for tests.
    """

    def analyze(self, source: Source) -> LectureAnalysis:
        return DEMO_ANALYSIS.model_copy(deep=True)

    def transcribe(self, source: Source) -> list[TranscriptChunk]:
        return [c.model_copy() for c in DEMO_TRANSCRIPT]

    def chat(self, system: str, messages: list[ChatMessage]) -> str:
        question = messages[-1].content
        passages = [Passage(c.start, c.end, c.text, "transcript") for c in DEMO_TRANSCRIPT]
        hits = search(passages, question, k=2)
        if not hits:
            return ("In sample mode I can only quote this lecture, and it doesn't seem to cover that. "
                    "Try asking about recursion, base cases, the call stack, stack overflow or loops.\n\n"
                    "(With a Gemini API key, the tutor can answer anything: questions about the lecture "
                    "and beyond it.)")
        quotes = "\n".join(f"- [{fmt(h.start)}] {h.text}" for h in hits)  # most relevant first
        return (f"Here's what the professor says about that:\n\n{quotes}\n\n"
                "(Sample mode: answers are quoted straight from the lecture. With a Gemini API key, "
                "the tutor explains things in its own words.)")

    def chat_stream(self, system: str, messages: list[ChatMessage]) -> Iterator[str]:
        """Sends the answer a few words at a time, like a real streamed reply."""
        words = self.chat(system, messages).split(" ")
        for i in range(0, len(words), 4):
            yield " ".join(words[i:i + 4]) + (" " if i + 4 < len(words) else "")
            time.sleep(0.01)
