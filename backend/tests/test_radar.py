from app.core.models import CueType, Emphasis, LectureAnalysis, Section
from app.core.radar import HEATMAP_BINS, build_radar


def lecture(emphasis=(), concepts=(["a"], ["b"], ["c"]), lengths=(600, 600, 600)):
    sections, t = [], 0
    for i, (c, length) in enumerate(zip(concepts, lengths)):
        sections.append(Section(title=f"S{i}", start=t, end=t + length, summary="", concepts=list(c)))
        t += length
    return LectureAnalysis(title="T", duration=t, sections=sections, emphasis=list(emphasis))


def test_exam_mention_puts_its_section_on_top():
    radar = build_radar(lecture(emphasis=[Emphasis(time=700, quote="on the exam", cue=CueType.exam_mention, concept="b")]))
    assert radar.ranking[0].title == "S1"
    assert radar.ranking[0].level == "high"
    assert any("on the exam" in r for r in radar.ranking[0].reasons)


def test_exam_mention_beats_a_general_importance_cue():
    radar = build_radar(lecture(emphasis=[
        Emphasis(time=100, quote="important", cue=CueType.importance, concept="a"),
        Emphasis(time=1300, quote="on the exam", cue=CueType.exam_mention, concept="c"),
    ]))
    assert [r.title for r in radar.ranking][:2] == ["S2", "S0"]


def test_repeated_concepts_raise_a_section():
    radar = build_radar(lecture(concepts=(["x"], ["y"], ["x"])))
    top_two = {r.title for r in radar.ranking[:2]}
    assert top_two == {"S0", "S2"}
    assert any("again" in reason for reason in radar.ranking[0].reasons)


def test_longer_sections_score_higher_when_nothing_else_differs():
    radar = build_radar(lecture(lengths=(300, 1200, 300)))
    assert radar.ranking[0].title == "S1"
    assert any("min of the lecture" in r for r in radar.ranking[0].reasons)


def test_reasons_include_the_timestamp():
    radar = build_radar(lecture(emphasis=[Emphasis(time=754, quote="remember this", cue=CueType.importance, concept="b")]))
    assert any("12:34" in r for r in radar.ranking[0].reasons)


def test_heatmap_spikes_where_the_cue_happens():
    radar = build_radar(lecture(emphasis=[Emphasis(time=1500, quote="exam", cue=CueType.exam_mention, concept="c")]))
    assert len(radar.heatmap) == HEATMAP_BINS
    peak = radar.heatmap.index(max(radar.heatmap))
    assert peak == int(1500 / (1800 / HEATMAP_BINS))
    assert all(0 <= v <= 1 for v in radar.heatmap)


def test_same_lecture_always_gets_the_same_ranking(analysis):
    assert build_radar(analysis) == build_radar(analysis)


def test_demo_lecture_ranks_stack_overflow_section_highly(analysis):
    titles = [r.title for r in build_radar(analysis).ranking[:3]]
    assert "Stack overflow and missing base cases" in titles
