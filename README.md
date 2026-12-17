# ▶ StudyReel

![CI](https://github.com/WaleedAlHaj/studyreel/actions/workflows/ci.yml/badge.svg)

**Study the lecture, not the whole video.**

▶️ **Try it: [studyreel-tvtb.onrender.com](https://studyreel-tvtb.onrender.com/)**: analyze your own YouTube lectures or uploads, no sign-up (free demo, 3 lectures a day; the first load can take a minute while the server wakes up)

Just browsing? The [quick demo](https://waleedalhaj.github.io/studyreel/) opens the sample lecture instantly.

Paste a YouTube lecture or upload a recording. StudyReel turns it into study slides, flashcards and a quiz, and lets you ask questions about the lecture. It also does two things other study tools don't:

1. **Exam radar** shows what your professor stressed: every "this will be on the exam", "remember this", warning and repeated explanation, on a heatmap across the video and as a ranked list of topics with the reasons and timestamps.
2. **Rewatch reel:** when you get quiz questions wrong, it plays you **only the clips where those concepts were explained**, back to back, then lets you retry just the questions you missed. In the sample lecture, getting 2 of 6 wrong gives a 4-minute reel instead of rewatching 30 minutes.

![Study slides](docs/study-slides.png)

## Why I built it
As a student I lost hours rewatching full lecture recordings to find the 5 minutes I didn't understand. Summaries help, but they don't tell you what the professor thought was important, and they don't send you back to the explanation you actually need.

## Features
- **Input:** YouTube link (public videos) or a video upload (MP4, MOV, WEBM, MKV)
- **Study slides:** one big slide per topic (← → keys), or all of them as a page. They can follow the video, so the slide changes as the lecture moves on.
- **Exam radar:** clickable heatmap under the video and a ranked list of topics, each with the professor's own words and the time they said them
- **Quiz:** graded on the server, with explanations
- **Rewatch reel:** plays only the clips for missed questions, with a progress bar and the question each clip is for, then a retry of just those questions
- **Flashcards:** one big card at a time with a flip animation; mark each "Got it" or "Still learning", then review only the ones you don't know yet
- **Ask the lecture:** a chat tutor you can ask anything, like any AI chat. When the lecture covers it, answers are built on what the professor actually said and cite clickable timestamps. Answers stream in as they're written. Every slide has an "Ask about this" button.
- **Built for long study sessions:** warm paper-style colours, a dark night mode, large text in Atkinson Hyperlegible (a typeface designed for readability), and a layout where the video sits beside the slides instead of covering them
- **Sample lecture** that works with no setup or API key

![Exam radar](docs/exam-radar.png)

![Rewatch reel](docs/rewatch-reel.png)

![Ask the lecture](docs/ask-the-lecture.png)

![Night mode](docs/night-mode.png)

## Tech stack
| Part | Technology |
|---|---|
| Backend | Python 3.13, FastAPI, SQLModel + SQLite, Pydantic |
| AI | Google Gemini API (video understanding, structured JSON output) |
| Frontend | React 19, TypeScript, Vite, YouTube IFrame Player API |
| Testing | pytest (101 tests), Vitest (21 tests) |
| CI/CD | GitHub Actions: backend tests, frontend tests, type check and build on every push; publishes the online demo to GitHub Pages |

## How it works
```
YouTube link / video upload
        │
        ▼
FastAPI ── background job ──► Gemini: watches the video, returns structured JSON
        │                              (topics, emphasis quotes, quiz with clip times, flashcards)
        │                                          │
        │                                          ▼
        │                     validate.py: clamps times, fixes overlaps, drops broken questions
        │                                          │
        ▼                                          ▼
     SQLite  ◄──────────────────────────────── saved analysis
        │
        ├─► radar.py: deterministic scoring of the professor's emphasis → ranking + heatmap
        ├─► reel.py:  missed questions → padded, merged clips → rewatch reel
        └─► chat:     question → BM25 search over the timestamped transcript → top passages + outline
                      → Gemini answers with [mm:ss] citations
        │
        ▼
React app: player + slides / radar / quiz / flashcards, all linked to timestamps
```

## Design decisions
- **YouTube without scraping.** YouTube's official API only lets a video's owner download captions, and transcript-scraping libraries break YouTube's terms and get blocked from servers. Instead, links go to Gemini, which supports public YouTube videos officially. Nothing is downloaded.
- **Never trust AI output.** The model can return timestamps past the end of the video, overlapping topics, or a quiz answer that points at an option that doesn't exist. `validate.py` repairs or drops these and logs what it changed. Tests cover each case.
- **AI finds the signals, code does the scoring.** Gemini only extracts the professor's quotes and the concepts in each topic. The exam radar's ranking is plain, deterministic Python, so it's explainable ("said it's on the exam at 7:50"), testable, and the same lecture always ranks the same way.
- **Answers stay on the server.** The browser never receives the quiz answers; the server grades submissions and returns explanations afterwards.
- **Swappable AI provider.** The app talks to a small `AnalysisProvider` interface. Gemini is one implementation; the demo provider is another, which lets the tests and the sample lecture run with no network or API key.
- **Ask the lecture is retrieval-augmented generation (RAG).** When a lecture is analyzed, a second request gets a timestamped transcript. For each question, a BM25 keyword search (written from scratch in `retrieval.py`) finds the most relevant passages, and only those go to the model, along with the lecture outline. The prompt asks for timestamp citations whenever an answer draws on the lecture, while still answering any other question from general knowledge. Follow-up questions ("why?") are searched together with the previous question so they keep their context.
- **Streamed answers.** Chat replies stream to the browser as plain text while Gemini writes them, so the first words appear in a second or two instead of after the whole answer. The first piece is fetched before the response starts, so a bad API key still returns a proper error, and a connection that drops mid-answer says so instead of silently stopping. Chat also asks Gemini for a low "thinking" level for faster replies, and automatically retries without that setting if a model doesn't support it.
- **Handles Google being busy.** Gemini sometimes returns "503 UNAVAILABLE: high demand". The app retries with short increasing waits (only before anything has been shown to the student, so answers are never duplicated), then tries an optional fallback model, and only then shows a plain-English message with a Try again button. Errors caused by our own requests, like a bad API key, are not retried.
- **The transcript can't break the analysis.** It's fetched in a separate request after the lecture is already usable, so a very long transcript failing only means the chat falls back to the lecture notes.
- **BM25 before vector embeddings.** Keyword search needs no extra services, is fast, and is easy to debug; generic words like "work" or "happen" are ignored so off-topic questions get "the lecture doesn't cover that". Embeddings with pgvector are the next step, and only `retrieval.py` would change.
- **Background processing.** Analysis takes minutes, so it runs as a background job and the page polls for status. The pipeline is separate from the API so it can move to a real job queue later.
- **Safe uploads.** File type allow-list, size limit enforced while streaming, files stored under random names (never the user's file name), and range requests so the video can seek.
- **Caught before it shipped:** a test that mocks the Gemini network call found that Gemini's schema format rejects numeric constraints like `exclusiveMinimum`. Range checks moved into the validation step.

## Public website
The full app also runs as a public website, [studyreel-tvtb.onrender.com](https://studyreel-tvtb.onrender.com/), on [Render](https://render.com)'s free plan, where anyone can
analyze their own YouTube links or uploads with no sign-up. One Docker container (`Dockerfile`) builds the
React site and serves it together with the API, and `render.yaml` sets it up. Because the site uses one
shared Gemini key, the public settings protect it:

- **Private lectures without accounts:** each browser gets a random anonymous cookie, and lectures are only visible to the browser that created them (someone else's lecture looks exactly like a missing one).
- **Daily limits:** a cap per visitor (also matched by IP, so clearing cookies doesn't reset it) and a cap for everyone together. The sample lecture doesn't use the AI, so it never counts.
- **Chat switched off** (`CHAT_ENABLED=false`): the tab says "coming soon", and the extra transcript request is skipped to save quota.
- The API key is set in Render's dashboard, never in the repo.

The free plan sleeps after 15 minutes without visitors (the first visit then takes about a minute) and
its disk is temporary, so lectures on the public site are cleared from time to time.

## Online demo (GitHub Pages)
The demo on GitHub Pages runs entirely in the browser, with no backend and no API key: lectures are
analyzed in advance, exported to static JSON, and the quiz grading, rewatch reel and chat search run as
TypeScript ports of the Python code (tests check both give the same results). In the demo, the chat
quotes the lecture instead of calling an AI.

To change which lectures are in the demo, analyze them locally, then:
```powershell
cd backend
python scripts/export_static_demo.py --lectures 4      # IDs from the address bar, e.g. #/lecture/4
```
Commit the files in `frontend/public/demo-data/` and push; GitHub Actions rebuilds and publishes the demo.

## Run it locally (Windows)
You need **Python 3.12+** and **Node.js 22+**.

**1. Backend**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env      # then paste your key into .env (optional: the sample lecture works without it)
uvicorn app.main:app --reload
```
Get a free Gemini API key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

**2. Frontend** (in a second terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**.

On macOS/Linux, use `source .venv/bin/activate` and `cp .env.example .env`.

## Tests
```powershell
cd backend;  pytest          # 111 tests: validation, exam radar, rewatch reel, retrieval, chat, API, public-site rules, Gemini requests
cd frontend; npm test        # reel playback, answer formatting, demo logic matching the Python backend
```

## Limits
- YouTube analysis works for **public** videos only (a Gemini limitation). Private course videos can be uploaded as files instead.
- Gemini's free tier allows about 8 hours of YouTube video per day.
- The sample lecture and its video are made up for demonstration; there is no real course behind them.

## Roadmap
- [ ] Vector search (pgvector embeddings) for the chat, alongside BM25
- [ ] Local transcription with Whisper for uploads, so they don't need to leave your machine
- [ ] Course mode: connect concepts across a whole semester of lectures
- [ ] Accounts, and spaced repetition for missed questions

## License
MIT
