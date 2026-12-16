import { useEffect, useRef, useState } from 'react';
import { api, isStaticDemo } from '../lib/api';
import { parseAnswer, type Block, type Inline } from '../lib/markup';
import type { ChatMessage } from '../lib/types';

interface Props {
  lectureId: number;
  suggestions: string[];
  hasTranscript: boolean;
  onSeek: (t: number) => void;
  /** A question sent from elsewhere (e.g. "Ask about this" on a slide). */
  queued: string | null;
  onQueuedHandled: () => void;
}

function InlineText({ parts, onSeek }: { parts: Inline[]; onSeek: (t: number) => void }) {
  return (
    <>
      {parts.map((p, i) =>
        p.type === 'bold' ? <strong key={i}>{p.text}</strong>
          : p.type === 'time' ? <button key={i} className="ts-chip" onClick={() => onSeek(p.seconds)}>▶ {p.label}</button>
            : <span key={i}>{p.text}</span>)}
    </>
  );
}

function Answer({ blocks, onSeek }: { blocks: Block[]; onSeek: (t: number) => void }) {
  return (
    <>
      {blocks.map((b, i) =>
        b.type === 'list' ? (
          <ul key={i}>{b.items.map((item, j) => <li key={j}><InlineText parts={item} onSeek={onSeek} /></li>)}</ul>
        ) : b.type === 'beyond' ? (
          <div key={i} className="beyond"><span className="beyond-label">Beyond the lecture</span><p><InlineText parts={b.content} onSeek={onSeek} /></p></div>
        ) : (
          <p key={i}><InlineText parts={b.content} onSeek={onSeek} /></p>
        ))}
    </>
  );
}

/** "Ask the lecture": questions answered from what the professor actually said, with clickable timestamps. */
export function Chat({ lectureId, suggestions, hasTranscript, onSeek, queued, onQueuedHandled }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [thinking, setThinking] = useState(false);
  // True from sending until the answer is complete (the dots only show until the first words arrive).
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const send = async (text: string) => {
    const question = text.trim();
    if (!question || busy) return;
    setBusy(true);
    const next: ChatMessage[] = [...messages, { role: 'user', content: question }];
    setMessages(next);
    setDraft('');
    setError(null);
    setThinking(true);
    try {
      // Show the answer as it's written: the dots disappear as soon as the first words arrive.
      const answer = await api.chatStream(lectureId, next, (soFar) => {
        if (!soFar) return;
        setThinking(false);
        setMessages([...next, { role: 'assistant', content: soFar }]);
      });
      if (!answer.trim()) {
        setMessages([...next, { role: 'assistant', content: "Sorry, I couldn't come up with an answer. Try rephrasing the question." }]);
      }
    } catch (e) {
      setError((e as Error).message);
      setMessages(messages); // drop the unanswered question so it can be retried
      setDraft(question);
    } finally {
      setThinking(false);
      setBusy(false);
    }
  };

  useEffect(() => {
    if (queued) {
      void send(queued);
      onQueuedHandled();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queued]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [messages, thinking]);

  return (
    <div className="chat">
      <p className="lead">
        Ask anything, about this lecture or beyond it. When the answer comes from the lecture, you'll get
        timestamps you can click to watch that part.
        {isStaticDemo
          ? ' In this online demo, answers are quoted from the lecture; the full app answers with Gemini.'
          : !hasTranscript && ' (Tip: this lecture was analyzed before transcripts existed. Add it again for more precise timestamps.)'}
      </p>

      <div className="chat-log" aria-live="polite">
        {messages.length === 0 && (
          <div className="chat-empty">
            <p className="muted">Try one of these:</p>
            <div className="suggestions">
              {suggestions.map((s) => <button key={s} disabled={busy} onClick={() => void send(s)}>{s}</button>)}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg msg-${m.role}`}>
            {m.role === 'user' ? <p>{m.content}</p> : <Answer blocks={parseAnswer(m.content)} onSeek={onSeek} />}
          </div>
        ))}
        {thinking && <div className="msg msg-assistant thinking"><span /><span /><span /></div>}
        <div ref={bottom} />
      </div>

      {error && (
        <div className="chat-error">
          <p>{error}</p>
          <button onClick={() => void send(draft)} disabled={busy || !draft.trim()}>↻ Try again</button>
        </div>
      )}

      <form className="chat-input" onSubmit={(e) => { e.preventDefault(); void send(draft); }}>
        <textarea
          value={draft}
          rows={2}
          maxLength={2000}
          placeholder="Ask anything…"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(draft); }
          }}
        />
        <button className="primary" disabled={!draft.trim() || busy}>{busy ? 'Answering…' : 'Ask'}</button>
      </form>
      <p className="kbd-hint">Enter to send · Shift + Enter for a new line</p>
    </div>
  );
}
