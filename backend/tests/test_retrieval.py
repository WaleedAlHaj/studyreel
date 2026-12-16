from app.core.chat import ChatMessage, build_context, trim_history
from app.core.models import TranscriptChunk
from app.core.retrieval import Passage, build_passages, search, tokenize
from app.demo.transcript import DEMO_TRANSCRIPT


def passages():
    return [Passage(c.start, c.end, c.text, "transcript") for c in DEMO_TRANSCRIPT]


def test_tokenize_drops_filler_words_and_matches_word_forms():
    assert "the" not in tokenize("the call stack")
    assert tokenize("Recursion") == tokenize("recursive")
    assert tokenize("cases") == tokenize("case")


def test_finds_the_part_of_the_lecture_that_answers_the_question():
    top = search(passages(), "what causes a stack overflow?")[0]
    assert "stack overflow" in top.text.lower()


def test_finds_the_trace_of_factorial():
    top = search(passages(), "when does the multiplication happen in factorial")[0]
    assert "multipl" in top.text.lower()
    assert 900 <= top.start <= 1080


def test_returns_nothing_for_unrelated_questions():
    assert search(passages(), "photosynthesis chlorophyll") == []
    # Generic words like "work" must not make an off-topic question look relevant.
    assert search(passages(), "How does photosynthesis work?") == []


def test_missing_base_case_question_finds_that_part_first():
    top = search(passages(), "What happens if the base case is missing?")[0]
    assert 1140 <= top.start < 1290


def test_returns_nothing_for_an_empty_question():
    assert search(passages(), "the and of") == []


def test_respects_the_result_limit():
    assert len(search(passages(), "base case recursion call stack", k=3)) <= 3


def test_works_without_a_transcript_using_the_lecture_notes(analysis):
    p = build_passages(analysis, [])
    assert p and all(x.kind == "notes" for x in p)
    assert 1140 <= search(p, "stack overflow")[0].start < 1440  # inside the stack overflow topic


def test_context_lists_outline_and_timestamped_excerpts(analysis):
    hits = search(build_passages(analysis, list(DEMO_TRANSCRIPT)), "stack overflow exam")
    context = build_context(analysis, hits)
    assert "OUTLINE:" in context and "LECTURE EXCERPTS:" in context
    assert "[21:30] (transcript)" in context  # the chunk at 1290 s


def test_context_says_when_nothing_matched(analysis):
    assert "No excerpt matched" in build_context(analysis, [])


def test_history_is_trimmed_and_starts_with_the_student():
    msgs = [ChatMessage(role="user" if i % 2 == 0 else "assistant", content=f"m{i}") for i in range(30)]
    msgs.append(ChatMessage(role="user", content="last question"))
    trimmed = trim_history(msgs)
    assert len(trimmed) <= 12
    assert trimmed[0].role == "user"
    assert trimmed[-1].content == "last question"


def test_transcript_chunks_round_trip():
    c = TranscriptChunk(start=1, end=2, text="hi")
    assert TranscriptChunk.model_validate(c.model_dump()) == c



def test_tutor_may_answer_questions_beyond_the_lecture():
    from app.core.chat import SYSTEM_PROMPT
    assert "ask you anything" in SYSTEM_PROMPT
    assert "Never refuse" in SYSTEM_PROMPT
    assert "[12:34]" in SYSTEM_PROMPT  # still cites the lecture when it covers the topic
