// Mirrors the backend's response shapes (backend/app/core/models.py, radar.py, reel.py).

export interface TimeRange { start: number; end: number }

export interface Section {
  title: string; start: number; end: number; summary: string; key_points: string[]; concepts: string[];
}

export type CueType = 'exam_mention' | 'importance' | 'warning' | 'repetition';
export interface Emphasis { time: number; quote: string; cue: CueType; concept: string }

/** The browser never receives the answers: the server grades the quiz. */
export interface QuizQuestion { id: string; question: string; options: string[]; concept: string; clips: TimeRange[] }

export interface Flashcard { front: string; back: string; time: number }

export interface Analysis {
  title: string; duration: number; sections: Section[]; emphasis: Emphasis[]; quiz: QuizQuestion[]; flashcards: Flashcard[];
}

export interface RadarItem {
  section_index: number; title: string; start: number; end: number; score: number;
  level: 'high' | 'medium' | 'low'; reasons: string[];
}
export interface Radar { ranking: RadarItem[]; heatmap: number[] }

export interface LectureSource { type: 'youtube' | 'upload' | 'demo'; youtube_id: string | null; video_url: string | null }

export interface Lecture {
  id: number; status: 'processing' | 'ready' | 'failed'; error: string | null;
  source: LectureSource; analysis?: Analysis; radar?: Radar; has_transcript?: boolean;
}

export interface LectureSummary { id: number; status: string; source_type: string; title: string | null }

export interface ReelClip { start: number; end: number; question_ids: string[] }

export interface QuizResult {
  score: number; total: number; missed_ids: string[]; missed_concepts: string[];
  reel: { clips: ReelClip[]; total_seconds: number };
  time_saved_seconds: number;
  answers: Record<string, { correct_index: number; explanation: string }>;
}

export interface ChatMessage { role: 'user' | 'assistant'; content: string }
export interface ChatReply { answer: string; sources: TimeRange[] }

/** What the server allows. The public website turns the chat off and limits lectures per day. */
export interface AppConfig {
  ai_enabled: boolean; chat_enabled: boolean; public_mode: boolean; visitor_daily_limit: number; max_upload_mb: number;
}
