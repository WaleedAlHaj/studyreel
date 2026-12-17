/**
 * The online demo's "backend": reads pre-analyzed lectures from static JSON files
 * (made by backend/scripts/export_static_demo.py) and does grading, the rewatch reel
 * and chat search in the browser. Same interface as the real API in api.ts.
 */
import { gradeQuiz, quoteAnswer, type Passage, type QuizWithAnswers } from './demoLogic';
import type { Analysis, AppConfig, ChatMessage, Lecture, LectureSummary, QuizQuestion, QuizResult } from './types';

const BASE = import.meta.env.BASE_URL; // "/studyreel/" on GitHub Pages
const NOT_IN_DEMO = 'The online demo only includes lectures that were analyzed in advance. To analyze your own, run StudyReel on your computer with a free Gemini API key (see the GitHub page).';

type QuizWithKey = QuizQuestion & { answer_index: number; explanation: string };
type DemoLecture = Omit<Lecture, 'analysis'> & {
  analysis: Omit<Analysis, 'quiz'> & { quiz: QuizWithKey[] };
  transcript: { start: number; end: number; text: string }[];
};

const cache = new Map<number, Promise<DemoLecture>>();

async function getJson<T>(file: string): Promise<T> {
  const res = await fetch(`${BASE}demo-data/${file}`, { cache: 'no-cache' });
  if (!res.ok) throw new Error(res.status === 404 ? 'That lecture is not in the demo.' : `Couldn't load the demo (${res.status}).`);
  try {
    return (await res.json()) as T;
  } catch {
    // Some hosts answer unknown files with the website's HTML page instead of a 404.
    throw new Error('That lecture is not in the demo.');
  }
}

function load(id: number): Promise<DemoLecture> {
  if (!cache.has(id)) cache.set(id, getJson<DemoLecture>(`lecture-${id}.json`));
  return cache.get(id)!;
}

function passagesFor(l: DemoLecture): Passage[] {
  const passages: Passage[] = l.transcript.filter((c) => c.text.trim()).map((c) => ({ ...c, kind: 'transcript' }));
  for (const s of l.analysis.sections) {
    passages.push({ start: s.start, end: s.end, kind: 'notes', text: `${s.title}. ${s.summary} ${s.key_points.join(' ')}` });
  }
  for (const e of l.analysis.emphasis) {
    passages.push({ start: e.time, end: e.time + 15, kind: 'notes', text: `The professor said: "${e.quote}" (${e.concept})` });
  }
  return passages;
}

export const staticApi = {
  config: async (): Promise<AppConfig> => ({ ai_enabled: false, chat_enabled: true, public_mode: true, visitor_daily_limit: 0, max_upload_mb: 0 }),
  list: () => getJson<LectureSummary[]>('lectures.json'),
  get: async (id: number): Promise<Lecture> => {
    const l = await load(id);
    const source = l.source.video_url ? { ...l.source, video_url: `${BASE}${l.source.video_url}` } : l.source;
    // Hide answers from the page, like the real API does.
    const quiz = l.analysis.quiz.map(({ answer_index: _a, explanation: _e, ...q }) => q);
    const { transcript: _t, ...rest } = l;
    return { ...rest, source, analysis: { ...l.analysis, quiz } };
  },
  addYouTube: async (_url: string): Promise<{ id: number }> => { throw new Error(NOT_IN_DEMO); },
  addDemo: async () => ({ id: 1 }),
  upload: async (_file: File): Promise<{ id: number }> => { throw new Error(NOT_IN_DEMO); },
  submitQuiz: async (id: number, answers: Record<string, number>): Promise<QuizResult> => {
    const l = await load(id);
    return gradeQuiz(l.analysis.quiz as QuizWithAnswers[], l.analysis.duration, answers);
  },
  chat: async (id: number, messages: ChatMessage[]) => {
    const l = await load(id);
    return { answer: quoteAnswer(passagesFor(l), messages[messages.length - 1].content), sources: [] };
  },
  chatStream: async (id: number, messages: ChatMessage[], onText: (soFar: string) => void) => {
    const l = await load(id);
    const userTurns = messages.filter((m) => m.role === 'user').map((m) => m.content);
    const answer = quoteAnswer(passagesFor(l), userTurns.slice(-2).join(' '));
    // Reveal it a few words at a time, like the real streamed answers.
    const words = answer.split(' ');
    for (let i = 4; i < words.length + 4; i += 4) {
      onText(words.slice(0, i).join(' '));
      await new Promise((r) => setTimeout(r, 25));
    }
    return answer;
  },
};
