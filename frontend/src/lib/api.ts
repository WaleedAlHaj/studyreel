import { staticApi } from './staticApi';
import type { ChatMessage, ChatReply, Lecture, LectureSummary, QuizResult } from './types';

/** True in the online demo build (GitHub Pages), which has no backend. */
export const isStaticDemo = import.meta.env.VITE_STATIC_DEMO === 'true';

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === 'string') return body.detail;
  } catch {
    // not JSON: use the generic message
  }
  return `Request failed (${res.status})`;
}

const TIMEOUT_MS = 20_000;
const UNREACHABLE = "Can't reach the StudyReel server. Is the backend running? (Check its terminal, then refresh.)";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // Uploads can take a long time; everything else should answer quickly, so don't wait forever.
  const isUpload = init?.body instanceof FormData;
  const controller = new AbortController();
  const timer = isUpload ? undefined : window.setTimeout(() => controller.abort(), TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetch(path, { ...init, signal: controller.signal });
  } catch {
    throw new Error(UNREACHABLE);
  } finally {
    window.clearTimeout(timer);
  }
  // The dev server answers 502/504 when the backend isn't running.
  if (res.status === 502 || res.status === 504) {
    const message = await errorMessage(res);
    throw new Error(message.startsWith('Request failed') ? UNREACHABLE : message);
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json() as Promise<T>;
}

/** Reads a streamed text answer, calling onText with everything received so far. */
const STALL_MS = 75_000;
const STALLED = 'No reply from Gemini after more than a minute. It may be busy right now. Try again in a moment.';

async function streamText(path: string, init: RequestInit, onText: (soFar: string) => void): Promise<string> {
  // If nothing arrives for a while (no first words, or the answer stops mid-way), give up with a clear message.
  const controller = new AbortController();
  let stalled = false;
  let timer = window.setTimeout(() => { stalled = true; controller.abort(); }, STALL_MS);
  const stillAlive = () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => { stalled = true; controller.abort(); }, STALL_MS);
  };
  try {
    return await readStream(path, { ...init, signal: controller.signal }, (soFar) => { stillAlive(); onText(soFar); });
  } catch (e) {
    if (stalled) throw new Error(STALLED);
    throw e;
  } finally {
    window.clearTimeout(timer);
  }
}

async function readStream(path: string, init: RequestInit, onText: (soFar: string) => void): Promise<string> {
  let res: Response;
  try {
    res = await fetch(path, init);
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e;
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  if (!res.body) {
    const text = await res.text();
    onText(text);
    return text;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let text = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    text += decoder.decode(value, { stream: true });
    onText(text);
  }
  text += decoder.decode();
  onText(text);
  return text;
}

const json = (body: unknown): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
});

const liveApi = {
  config: () => request<{ ai_enabled: boolean }>('/api/config'),
  list: () => request<LectureSummary[]>('/api/lectures'),
  get: (id: number) => request<Lecture>(`/api/lectures/${id}`),
  addYouTube: (url: string) => request<{ id: number }>('/api/lectures/youtube', json({ url })),
  addDemo: () => request<{ id: number }>('/api/lectures/demo', { method: 'POST' }),
  upload: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<{ id: number }>('/api/lectures/upload', { method: 'POST', body: form });
  },
  submitQuiz: (id: number, answers: Record<string, number>) =>
    request<QuizResult>(`/api/lectures/${id}/quiz`, json({ answers })),
  chat: (id: number, messages: ChatMessage[]) => request<ChatReply>(`/api/lectures/${id}/chat`, json({ messages })),
  chatStream: (id: number, messages: ChatMessage[], onText: (soFar: string) => void) =>
    streamText(`/api/lectures/${id}/chat/stream`, json({ messages }), onText),
};

export const api = isStaticDemo ? staticApi : liveApi;
