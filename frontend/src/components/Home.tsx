import { useEffect, useState } from 'react';
import { api, isStaticDemo } from '../lib/api';
import type { AppConfig, LectureSummary } from '../lib/types';

const go = (id: number) => { window.location.hash = `#/lecture/${id}`; };
const GITHUB_URL = 'https://github.com/WaleedAlHaj/studyreel';
const LIVE_URL = 'https://studyreel-tvtb.onrender.com/';

export function Home() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const aiEnabled = config ? config.ai_enabled : null;
  const [recent, setRecent] = useState<LectureSummary[]>([]);
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isStaticDemo) {
      api.config().then(setConfig).catch(() => setError("Can't reach the StudyReel server. Is the backend running?"));
    }
    api.list().then(setRecent).catch((e) => isStaticDemo && setError((e as Error).message));
  }, []);

  const run = async (action: () => Promise<{ id: number }>) => {
    setBusy(true);
    setError(null);
    try {
      go((await action()).id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="page home">
      <section className="hero">
        <h1>Study the lecture, not the whole video.</h1>
        <p>
          Paste a YouTube lecture or upload a recording. StudyReel turns it into study slides, flashcards and a quiz,
          shows you what your professor stressed for the exam, and when you get a question wrong, plays you
          <strong> only the parts you need to rewatch</strong>.
        </p>
      </section>

      {isStaticDemo ? (
        <>
          <div className="notice">
            <strong>Online demo.</strong> These lectures were analyzed in advance with Google Gemini, so everything
            works right here: slides, exam radar, quiz, rewatch reel, flashcards and chat. To analyze your own
            lectures, use the <a href={LIVE_URL}>full version of StudyReel</a> (free, no sign-up). See
            the <a href={GITHUB_URL} target="_blank" rel="noreferrer">project on GitHub</a>.
          </div>
          <section className="inputs">
            {recent.map((l) => (
              <a key={l.id} className="input-card demo-card" href={`#/lecture/${l.id}`}>
                <span className="demo-kind">{l.source_type === 'youtube' ? 'Real lecture · analyzed by Gemini' : 'Sample lecture'}</span>
                <h2>{l.title}</h2>
                <span className="demo-open">Open →</span>
              </a>
            ))}
            <a className="input-card demo-card" href={GITHUB_URL} target="_blank" rel="noreferrer">
              <span className="demo-kind">Source code</span>
              <h2>How it's built</h2>
              <p className="muted">FastAPI, React + TypeScript, Gemini, RAG chat, 100+ tests.</p>
              <span className="demo-open">View on GitHub →</span>
            </a>
          </section>
          {error && <p className="error">{error}</p>}
        </>
      ) : (<>
      {config?.public_mode && config.ai_enabled && (
        <div className="notice">
          <strong>Free public demo.</strong> Analyze your own lectures
          {config.visitor_daily_limit > 0 && <> (up to {config.visitor_daily_limit} a day)</>}. Your lectures are private
          to this browser, and they're cleared from time to time, so keep anything important. The first analysis of a
          one-hour lecture takes a few minutes. <a href={GITHUB_URL} target="_blank" rel="noreferrer">How it's built</a>
        </div>
      )}
      {aiEnabled === false && !config?.public_mode && (
        <div className="notice">
          No Gemini API key is set yet, so only the sample lecture works. Add <code>GEMINI_API_KEY</code> to <code>backend/.env</code> to use your own lectures.
        </div>
      )}

      <section className="inputs">
        <form className="input-card" onSubmit={(e) => { e.preventDefault(); void run(() => api.addYouTube(url)); }}>
          <h2>YouTube link</h2>
          <p className="muted">Any public lecture video.</p>
          <input type="url" placeholder="https://www.youtube.com/watch?v=…" value={url} onChange={(e) => setUrl(e.target.value)} required />
          <button className="primary" disabled={busy || !aiEnabled}>Analyze</button>
        </form>

        <div className="input-card">
          <h2>Upload a recording</h2>
          <p className="muted">MP4, MOV, WEBM or MKV, e.g. a lecture capture or Zoom recording{config?.public_mode && config.max_upload_mb ? ` (up to ${config.max_upload_mb} MB)` : ''}.</p>
          <label className={`file-button ${busy || !aiEnabled ? 'disabled' : ''}`}>
            Choose video file
            <input type="file" accept="video/mp4,video/quicktime,video/webm,video/x-matroska,.mkv" disabled={busy || !aiEnabled}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) void run(() => api.upload(f)); }} />
          </label>
        </div>

        <div className="input-card">
          <h2>Just looking?</h2>
          <p className="muted">Open a sample 30-minute lecture on recursion. No setup needed.</p>
          <button disabled={busy} onClick={() => void run(api.addDemo)}>Try the sample lecture</button>
        </div>
      </section>

      {error && <p className="error">{error}</p>}

      </>)}

      {!isStaticDemo && recent.length > 0 && (
        <section>
          <h2>Your lectures</h2>
          <ul className="recent">
            {recent.map((l) => (
              <li key={l.id}>
                <a href={`#/lecture/${l.id}`}>{l.title ?? 'Untitled lecture'}</a>
                <span className={`status status-${l.status}`}>{l.status}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
