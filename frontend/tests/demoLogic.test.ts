import { describe, expect, it } from 'vitest';
import { buildReel, gradeQuiz, quoteAnswer, search, tokenize, type Passage, type QuizWithAnswers } from '../src/lib/demoLogic';

// The exported sample lecture, exactly as the online demo loads it.
import lecture from '../public/demo-data/lecture-1.json';
const quiz = lecture.analysis.quiz as QuizWithAnswers[];
const transcript: Passage[] = lecture.transcript.map((c) => ({ ...c, kind: 'transcript' as const }));

describe('grading and the rewatch reel match the Python backend', () => {
  it('builds the same reel as backend/app/core/reel.py for the same mistakes', () => {
    // Same case as the Python check: q3 and q4 wrong → clips 927–1041, 1177–1261, 1287–1331.
    const answers = Object.fromEntries(quiz.map((q) => [q.id, q.answer_index]));
    answers.q3 = (answers.q3 + 1) % 4;
    answers.q4 = (answers.q4 + 1) % 4;
    const result = gradeQuiz(quiz, lecture.analysis.duration, answers);
    expect(result.score).toBe(4);
    expect(result.reel.clips.map((c) => [c.start, c.end])).toEqual([[927, 1041], [1177, 1261], [1287, 1331]]);
    expect(result.reel.total_seconds).toBe(242);
    expect(result.answers.q3.correct_index).toBe(quiz.find((q) => q.id === 'q3')!.answer_index);
  });

  it('merges nearby clips and stays inside the video', () => {
    const q = (id: string, start: number, end: number): QuizWithAnswers =>
      ({ id, concept: id, clips: [{ start, end }], answer_index: 0, explanation: '' });
    expect(buildReel([q('a', 1, 20), q('b', 25, 40)], 1800).clips).toEqual([{ start: 0, end: 41, question_ids: ['a', 'b'] }]);
  });

  it('needs no rewatching after a perfect score', () => {
    const result = gradeQuiz(quiz, 1800, Object.fromEntries(quiz.map((q) => [q.id, q.answer_index])));
    expect(result.reel.clips).toEqual([]);
  });
});

describe('search matches backend/app/core/retrieval.py', () => {
  it('stems and drops filler words the same way', () => {
    expect(tokenize('Recursion')).toEqual(tokenize('recursive'));
    expect(tokenize('How does it work?')).toEqual([]);
  });

  it('finds the right part of the lecture', () => {
    expect(search(transcript, 'What happens if the base case is missing?')[0].start).toBe(1140);
    expect(search(transcript, 'How does photosynthesis work?')).toEqual([]);
  });

  it('quotes the lecture with clickable timestamps, or says it cannot', () => {
    expect(quoteAnswer(transcript, 'what causes a stack overflow')).toMatch(/- \[\d+:\d{2}\]/);
    expect(quoteAnswer(transcript, 'photosynthesis')).toContain("doesn't seem to cover that");
  });
});
