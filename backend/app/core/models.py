"""
The shape of a lecture analysis. The AI is asked to return exactly this structure,
and everything it returns is checked by validate.py before the app uses it.

All times are in seconds from the start of the video.

No numeric constraints (like ge=0) are declared here on purpose: this model is also sent to
Gemini as the response schema, and Gemini's schema format rejects them. Range checks live in
validate.py instead.
"""
from enum import Enum

from pydantic import BaseModel


class TimeRange(BaseModel):
    start: float
    end: float


class Section(BaseModel):
    """One topic of the lecture: becomes one study slide."""
    title: str
    start: float
    end: float
    summary: str
    key_points: list[str] = []
    # Short concept names covered here, e.g. ["recursion", "base case"]. Used to spot repetition.
    concepts: list[str] = []


class CueType(str, Enum):
    exam_mention = "exam_mention"   # "this will be on the exam"
    importance = "importance"       # "make sure you understand this", "this is key"
    warning = "warning"             # "a common mistake is..."
    repetition = "repetition"       # the professor explains the same idea again


class Emphasis(BaseModel):
    """A moment where the professor signals that something matters."""
    time: float
    quote: str
    cue: CueType
    concept: str


class QuizQuestion(BaseModel):
    id: str
    question: str
    options: list[str]
    answer_index: int
    explanation: str
    concept: str
    # Where in the video this is explained: used to build the rewatch reel.
    clips: list[TimeRange]


class Flashcard(BaseModel):
    front: str
    back: str
    time: float


class TranscriptChunk(BaseModel):
    """About 30-60 seconds of what was said, used to answer questions about the lecture."""
    start: float
    end: float
    text: str


class Transcript(BaseModel):
    chunks: list[TranscriptChunk]


class LectureAnalysis(BaseModel):
    title: str
    duration: float
    sections: list[Section]
    emphasis: list[Emphasis] = []
    quiz: list[QuizQuestion] = []
    flashcards: list[Flashcard] = []
