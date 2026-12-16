/**
 * Browser versions of backend logic, used only by the online demo (no server):
 * quiz grading + rewatch reel (backend/app/core/reel.py) and BM25 search (backend/app/core/retrieval.py).
 * Tests check they give the same results as the Python versions.
 */
import type { QuizResult, ReelClip, TimeRange } from './types';

// ---------- Rewatch reel ----------
const PAD_BEFORE = 3;
const PAD_AFTER = 1;
const MERGE_GAP = 8;

export interface QuizWithAnswers {
  id: string; concept: string; clips: TimeRange[]; answer_index: number; explanation: string;
}

export function buildReel(missed: QuizWithAnswers[], duration: number): { clips: ReelClip[]; total_seconds: number } {
  const raw: [number, number, string][] = [];
  for (const q of missed) {
    for (const c of q.clips) {
      const start = Math.max(0, c.start - PAD_BEFORE);
      const end = Math.min(duration, c.end + PAD_AFTER);
      if (end > start) raw.push([start, end, q.id]);
    }
  }
  raw.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2].localeCompare(b[2]));
  const clips: ReelClip[] = [];
  for (const [start, end, qid] of raw) {
    const last = clips[clips.length - 1];
    if (last && start <= last.end + MERGE_GAP) {
      last.end = Math.max(last.end, end);
      if (!last.question_ids.includes(qid)) last.question_ids.push(qid);
    } else {
      clips.push({ start, end, question_ids: [qid] });
    }
  }
  const total = clips.reduce((sum, c) => sum + (c.end - c.start), 0);
  return { clips, total_seconds: Math.round(total * 10) / 10 };
}

export function gradeQuiz(quiz: QuizWithAnswers[], duration: number, answers: Record<string, number>): QuizResult {
  const missed = quiz.filter((q) => answers[q.id] !== q.answer_index);
  const reel = buildReel(missed, duration);
  return {
    score: quiz.length - missed.length,
    total: quiz.length,
    missed_ids: missed.map((q) => q.id),
    missed_concepts: [...new Set(missed.map((q) => q.concept))].sort(),
    reel,
    time_saved_seconds: Math.round((duration - reel.total_seconds) * 10) / 10,
    answers: Object.fromEntries(quiz.map((q) => [q.id, { correct_index: q.answer_index, explanation: q.explanation }])),
  };
}

// ---------- BM25 search ----------
const STOPWORDS = new Set(`
a an and are as at be but by can could did do does for from had has have how i if in into is it its
just me my of on or our so that the their them then there these they this to too was we were what
when where which who why will with would you your about also more much very than like get got let
explain tell please again lecture professor says said talk talking mean means
work works working happen happens happening thing things make makes give example simple terms detail
way ways kind use using used help show need want know does doing done one
`.split(/\s+/).filter(Boolean));
const SUFFIXES = ['ions', 'ion', 'ive', 'ing', 'es', 's'];
const K1 = 1.5;
const B = 0.75;

export function tokenize(text: string): string[] {
  const out: string[] = [];
  for (let w of text.toLowerCase().match(/[a-z0-9]+/g) ?? []) {
    if (STOPWORDS.has(w) || w.length < 2) continue;
    for (const s of SUFFIXES) {
      if (w.endsWith(s) && w.length - s.length >= 4) { w = w.slice(0, -s.length); break; }
    }
    out.push(w);
  }
  return out;
}

export interface Passage { start: number; end: number; text: string; kind: 'transcript' | 'notes' }

export function search(passages: Passage[], query: string, k = 6): Passage[] {
  const terms = tokenize(query);
  if (terms.length === 0 || passages.length === 0) return [];
  const docs = passages.map((p) => tokenize(p.text));
  const avgLen = docs.reduce((s, d) => s + d.length, 0) / docs.length || 1;
  const df = new Map<string, number>();
  for (const d of docs) for (const t of new Set(d)) df.set(t, (df.get(t) ?? 0) + 1);
  const n = docs.length;

  const scored: [number, Passage][] = [];
  passages.forEach((p, i) => {
    const tf = new Map<string, number>();
    for (const t of docs[i]) tf.set(t, (tf.get(t) ?? 0) + 1);
    let score = 0;
    for (const t of terms) {
      const f = tf.get(t);
      if (!f) continue;
      const d = df.get(t) ?? 0;
      const idf = Math.log(1 + (n - d + 0.5) / (d + 0.5));
      score += (idf * f * (K1 + 1)) / (f + K1 * (1 - B + (B * docs[i].length) / avgLen));
    }
    if (score > 0) scored.push([score, p]);
  });
  scored.sort((a, b) => b[0] - a[0] || a[1].start - b[1].start);
  return scored.slice(0, k).map(([, p]) => p);
}

const fmt = (t: number) => {
  const s = Math.floor(t);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, '0');
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`;
};

/** The online demo has no AI, so the chat answers by quoting the most relevant parts of the lecture. */
export function quoteAnswer(passages: Passage[], question: string): string {
  const hits = search(passages, question, 2);
  const note = '(This is the online demo, so answers are quoted from the lecture. The full app uses Gemini, '
    + 'which explains things in its own words and can answer any question.)';
  if (hits.length === 0) {
    return `The demo can only quote this lecture, and it doesn't seem to cover that. Try asking about one of its topics.\n\n${note}`;
  }
  const label = (p: Passage) => (p.kind === 'notes' ? `${p.text}` : p.text);
  return `Here's what the lecture says about that:\n\n${hits.map((h) => `- [${fmt(h.start)}] ${label(h)}`).join('\n')}\n\n${note}`;
}
