PROMPT = """
You are helping a university student study a recorded lecture faster than rewatching it.
Watch and listen to the whole video, then return JSON matching the schema.

Rules:
- All times are in SECONDS from the start of the video (e.g. 754.0 for 12:34).
- "duration": the length of the video in seconds.
- "sections": split the lecture into 4-12 topics in time order, covering the whole lecture.
  Each has a short title, a 1-2 sentence summary, 2-5 key points written as study-slide bullets,
  and 1-4 short lowercase concept names (reuse the exact same name when a concept comes up again).
- "emphasis": every moment where the lecturer signals importance. Use the lecturer's actual words
  as the quote (under 20 words). cue is one of:
    exam_mention  - they say it will be on an exam, test, quiz or assignment
    importance    - they say it is important / key / must understand / remember this
    warning       - they warn about a common mistake or misconception
    repetition    - they deliberately explain the same idea again
  Do not invent cues that were not said. An empty list is fine.
- "quiz": 6-10 multiple-choice questions testing understanding (not trivia), 4 options each,
  answer_index is the 0-based index of the correct option, a one-sentence explanation,
  the concept name it tests, and "clips": the time range(s) where the lecture explains it
  (each clip 20-120 seconds).
- "flashcards": 8-15 cards (front: term or question, back: short answer) with the time it is covered.
- Be faithful to what is actually said and shown. If something is unclear, leave it out.
"""


TRANSCRIPT_PROMPT = """
Transcribe this lecture so a student can search it. Return JSON matching the schema.

- "chunks": everything the lecturer says, in order, split into chunks of about 30-60 seconds.
- Each chunk has "start" and "end" times in SECONDS from the start of the video, and "text".
- Keep the lecturer's wording. You may drop filler words (um, uh, you know) and false starts.
- If the lecturer reads from or points at a slide, include the slide's key text in that chunk.
- Do not summarize, do not add commentary, and do not invent anything that wasn't said.
"""
