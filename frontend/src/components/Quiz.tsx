import { useState } from 'react';
import { api } from '../lib/api';
import type { QuizQuestion, QuizResult, ReelClip } from '../lib/types';
import { formatDuration } from '../lib/time';

interface Props {
  lectureId: number;
  questions: QuizQuestion[];
  duration: number;
  onPlayReel: (clips: ReelClip[]) => void;
}

type Mode = 'answering' | 'results' | 'retry' | 'retry-results';

export function Quiz({ lectureId, questions, duration, onPlayReel }: Props) {
  const [mode, setMode] = useState<Mode>('answering');
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<QuizResult | null>(null);
  const [retryAnswers, setRetryAnswers] = useState<Record<string, number>>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      setResult(await api.submitQuiz(lectureId, answers));
      setMode('results');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  const restart = () => {
    setAnswers({});
    setRetryAnswers({});
    setResult(null);
    setMode('answering');
  };

  // Retry only the questions you missed, graded with the answers the server returned.
  const retryQuestions = result ? questions.filter((q) => result.missed_ids.includes(q.id)) : [];
  const retryScore = result ? retryQuestions.filter((q) => retryAnswers[q.id] === result.answers[q.id].correct_index).length : 0;

  const shown = mode === 'retry' || mode === 'retry-results' ? retryQuestions : questions;
  const chosen = mode === 'retry' || mode === 'retry-results' ? retryAnswers : answers;
  const setChosen = mode === 'retry' ? setRetryAnswers : setAnswers;
  const reviewing = mode === 'results' || mode === 'retry-results';
  const allAnswered = shown.every((q) => chosen[q.id] !== undefined);

  return (
    <div className="quiz">
      {mode === 'results' && result && (
        <div className="result-box">
          <div className="score">{result.score} / {result.total}</div>
          {result.reel.clips.length === 0 ? (
            <p>Perfect. Nothing to rewatch.</p>
          ) : (
            <>
              <p>
                You missed <strong>{result.missed_concepts.join(', ')}</strong>. Instead of rewatching the
                whole {formatDuration(duration)} lecture, watch the <strong>{formatDuration(result.reel.total_seconds)}</strong> where
                those were explained.
              </p>
              <div className="row">
                <button className="primary" onClick={() => onPlayReel(result.reel.clips)}>
                  ▶ Play my rewatch reel ({result.reel.clips.length} clip{result.reel.clips.length > 1 ? 's' : ''})
                </button>
                <button onClick={() => setMode('retry')}>Retry the {result.missed_ids.length} I missed</button>
              </div>
            </>
          )}
        </div>
      )}
      {mode === 'retry-results' && result && (
        <div className="result-box">
          <div className="score">{retryScore} / {retryQuestions.length}</div>
          <p>{retryScore === retryQuestions.length ? 'You got them all this time.' : 'Still some to review: play the reel again or check the slides.'}</p>
          <div className="row">
            {retryScore < retryQuestions.length && (
              <button className="primary" onClick={() => onPlayReel(result.reel.clips)}>▶ Play the reel again</button>
            )}
            <button onClick={restart}>Take the full quiz again</button>
          </div>
        </div>
      )}
      {mode === 'retry' && <p className="hint">Retrying only the questions you missed.</p>}

      {shown.map((q, n) => {
        const correct = result?.answers[q.id]?.correct_index;
        return (
          <fieldset key={q.id} className="question" disabled={reviewing}>
            <legend>{n + 1}. {q.question}</legend>
            {q.options.map((opt, i) => {
              const state = reviewing && correct !== undefined
                ? i === correct ? 'option-correct' : chosen[q.id] === i ? 'option-wrong' : ''
                : '';
              return (
                <label key={i} className={`option ${state}`}>
                  <input
                    type="radio"
                    name={`${mode}-${q.id}`}
                    checked={chosen[q.id] === i}
                    onChange={() => setChosen((prev) => ({ ...prev, [q.id]: i }))}
                  />
                  {opt}
                </label>
              );
            })}
            {reviewing && result && <p className="explanation">{result.answers[q.id].explanation}</p>}
          </fieldset>
        );
      })}

      {error && <p className="error">{error}</p>}
      {mode === 'answering' && (
        <button className="primary" disabled={!allAnswered || submitting} onClick={submit}>
          {submitting ? 'Checking…' : allAnswered ? 'Check my answers' : `Answer all ${questions.length} questions`}
        </button>
      )}
      {mode === 'retry' && (
        <button className="primary" disabled={!allAnswered} onClick={() => setMode('retry-results')}>Check</button>
      )}
      {mode === 'results' && <button onClick={restart}>Start over</button>}
    </div>
  );
}
