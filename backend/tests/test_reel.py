from app.core.models import QuizQuestion, TimeRange
from app.core.reel import MERGE_GAP, PAD_BEFORE, build_reel, grade_quiz


def q(qid, *ranges):
    return QuizQuestion(id=qid, question="?", options=["a", "b"], answer_index=0, explanation="",
                        concept=qid, clips=[TimeRange(start=s, end=e) for s, e in ranges])


def test_no_missed_questions_means_an_empty_reel():
    reel = build_reel([], 1800)
    assert reel.clips == [] and reel.total_seconds == 0


def test_pads_clips_with_a_short_lead_in():
    reel = build_reel([q("a", (100, 130))], 1800)
    assert reel.clips[0].start == 100 - PAD_BEFORE


def test_never_goes_before_the_start_or_past_the_end():
    reel = build_reel([q("a", (1, 20)), q("b", (1790, 1800))], 1800)
    assert reel.clips[0].start == 0
    assert reel.clips[-1].end == 1800


def test_plays_clips_in_video_order():
    reel = build_reel([q("late", (900, 950)), q("early", (100, 150))], 1800)
    assert [c.question_ids for c in reel.clips] == [["early"], ["late"]]


def test_merges_overlapping_and_nearby_clips():
    reel = build_reel([q("a", (100, 160)), q("b", (150, 200)), q("c", (200 + MERGE_GAP, 240))], 1800)
    assert len(reel.clips) == 1
    assert reel.clips[0].question_ids == ["a", "b", "c"]


def test_keeps_distant_clips_separate():
    reel = build_reel([q("a", (100, 130)), q("b", (600, 630))], 1800)
    assert len(reel.clips) == 2


def test_total_time_adds_up():
    reel = build_reel([q("a", (100, 130)), q("b", (600, 630))], 1800)
    assert reel.total_seconds == sum(c.end - c.start for c in reel.clips)


def test_grading_counts_unanswered_as_missed(analysis):
    answers = {analysis.quiz[0].id: analysis.quiz[0].answer_index}
    result = grade_quiz(analysis, answers)
    assert result.score == 1
    assert len(result.missed_ids) == len(analysis.quiz) - 1


def test_perfect_score_needs_no_rewatching(analysis):
    result = grade_quiz(analysis, {qq.id: qq.answer_index for qq in analysis.quiz})
    assert result.score == result.total
    assert result.reel.clips == []
    assert result.time_saved_seconds == analysis.duration


def test_reel_is_much_shorter_than_the_lecture(analysis):
    result = grade_quiz(analysis, {})  # got everything wrong
    assert result.reel.total_seconds < analysis.duration * 0.5
    assert set(result.missed_concepts) == {qq.concept for qq in analysis.quiz}
