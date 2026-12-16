import pytest

from app.core.models import Emphasis, CueType, QuizQuestion, Section, TimeRange
from app.core.validate import validate_analysis


def test_demo_lecture_passes_unchanged(analysis):
    cleaned, report = validate_analysis(analysis)
    assert report.fixed == [] and report.dropped == []
    assert len(cleaned.sections) == len(analysis.sections)


def test_clamps_times_past_the_end_of_the_video(analysis):
    analysis.sections[-1] = analysis.sections[-1].model_copy(update={"end": 99999})
    cleaned, report = validate_analysis(analysis)
    assert cleaned.sections[-1].end == analysis.duration
    assert report.fixed


def test_fixes_overlapping_sections(analysis):
    analysis.sections[1] = analysis.sections[1].model_copy(update={"start": 100})  # overlaps section 0 (0-180)
    cleaned, _ = validate_analysis(analysis)
    assert cleaned.sections[1].start == cleaned.sections[0].end


def test_sorts_sections_into_time_order(analysis):
    analysis.sections.reverse()
    cleaned, _ = validate_analysis(analysis)
    starts = [s.start for s in cleaned.sections]
    assert starts == sorted(starts)


def test_drops_tiny_sections(analysis):
    analysis.sections.append(Section(title="Blip", start=1799, end=1800, summary="x"))
    cleaned, report = validate_analysis(analysis)
    assert "Blip" not in [s.title for s in cleaned.sections]
    assert report.dropped


def test_drops_quiz_question_whose_answer_does_not_exist(analysis):
    analysis.quiz.append(QuizQuestion(id="bad", question="?", options=["a", "b"], answer_index=7,
                                      explanation="", concept="x", clips=[TimeRange(start=1, end=30)]))
    cleaned, report = validate_analysis(analysis)
    assert "bad" not in [q.id for q in cleaned.quiz]


def test_keeps_the_right_answer_when_empty_options_are_removed(analysis):
    analysis.quiz.append(QuizQuestion(id="gaps", question="?", options=["", "wrong", "", "right"], answer_index=3,
                                      explanation="", concept="x", clips=[TimeRange(start=1, end=30)]))
    cleaned, _ = validate_analysis(analysis)
    q = next(q for q in cleaned.quiz if q.id == "gaps")
    assert q.options[q.answer_index] == "right"


def test_drops_question_with_no_valid_clip(analysis):
    analysis.quiz.append(QuizQuestion(id="noclip", question="?", options=["a", "b"], answer_index=0,
                                      explanation="", concept="x", clips=[TimeRange(start=5000, end=6000)]))
    cleaned, _ = validate_analysis(analysis)
    assert "noclip" not in [q.id for q in cleaned.quiz]


def test_shortens_overlong_clips(analysis):
    analysis.quiz[0] = analysis.quiz[0].model_copy(update={"clips": [TimeRange(start=0, end=900)]})
    cleaned, report = validate_analysis(analysis)
    clip = cleaned.quiz[0].clips[0]
    assert clip.end - clip.start == 180
    assert report.fixed


def test_drops_emphasis_outside_the_video(analysis):
    analysis.emphasis.append(Emphasis(time=5000, quote="late", cue=CueType.importance, concept="x"))
    cleaned, _ = validate_analysis(analysis)
    assert all(e.time <= analysis.duration for e in cleaned.emphasis)


def test_normalizes_concept_names(analysis):
    analysis.sections[0] = analysis.sections[0].model_copy(update={"concepts": ["  Recursion ", "recursion", ""]})
    cleaned, _ = validate_analysis(analysis)
    assert cleaned.sections[0].concepts == ["recursion"]


def test_rejects_analysis_with_no_usable_sections(analysis):
    analysis.sections = [Section(title="", start=0, end=1, summary="")]
    with pytest.raises(ValueError):
        validate_analysis(analysis)


def test_rejects_a_missing_video_length(analysis):
    analysis.duration = 0
    with pytest.raises(ValueError):
        validate_analysis(analysis)


def test_transcript_is_sorted_clamped_and_cleaned():
    from app.core.models import TranscriptChunk
    from app.core.validate import validate_transcript
    chunks = [
        TranscriptChunk(start=100, end=160, text="second   part"),
        TranscriptChunk(start=0, end=60, text="first part"),
        TranscriptChunk(start=50, end=60, text="   "),
        TranscriptChunk(start=170, end=9999, text="last part"),
    ]
    cleaned = validate_transcript(chunks, duration=200)
    assert [c.text for c in cleaned] == ["first part", "second part", "last part"]
    assert cleaned[-1].end == 200
