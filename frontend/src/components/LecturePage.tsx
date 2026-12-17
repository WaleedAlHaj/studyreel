import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../lib/api';
import { reelProgress, reelStep } from '../lib/reel';
import { formatDuration, formatTime, sectionIndexAt } from '../lib/time';
import type { Lecture, ReelClip } from '../lib/types';
import { Chat } from './Chat';
import { Flashcards } from './Flashcards';
import { Heatmap } from './Heatmap';
import { Outline } from './Outline';
import { Player, type PlayerHandle } from './Player';
import { Quiz } from './Quiz';
import { RadarList } from './RadarList';
import { Slides } from './Slides';

type Tab = 'slides' | 'radar' | 'quiz' | 'cards' | 'ask';
/** The video sits in its own column beside the study material: small, large (for reels) or tucked away. */
type Dock = 'small' | 'large' | 'hidden';
const POLL_MS = 3000;

interface ReelState { clips: ReelClip[]; index: number; finished: boolean }

export function LecturePage({ id }: { id: number }) {
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>('slides');
  const [time, setTime] = useState(0);
  const [reel, setReel] = useState<ReelState | null>(null);
  const [dock, setDock] = useState<Dock>('small');
  const [slide, setSlide] = useState(0);
  const [follow, setFollow] = useState(true);
  const [queuedQuestion, setQueuedQuestion] = useState<string | null>(null);
  const [chatEnabled, setChatEnabled] = useState(true);
  const player = useRef<PlayerHandle>(null);

  useEffect(() => {
    api.config().then((c) => setChatEnabled(c.chat_enabled)).catch(() => undefined);
  }, []);

  // Load the lecture, and keep checking while the AI is still working on it.
  useEffect(() => {
    let timer: number | undefined;
    let stopped = false;
    const load = async () => {
      try {
        const data = await api.get(id);
        if (stopped) return;
        setLecture(data);
        if (data.status === 'processing') timer = window.setTimeout(load, POLL_MS);
      } catch (e) {
        if (!stopped) setLoadError((e as Error).message);
      }
    };
    void load();
    return () => { stopped = true; window.clearTimeout(timer); };
  }, [id]);

  // Follow the video's position: drives the rewatch reel and the "now playing" topic.
  useEffect(() => {
    const interval = window.setInterval(() => {
      const t = player.current?.currentTime() ?? 0;
      setTime(t);
      setReel((r) => {
        if (!r || r.finished) return r;
        const step = reelStep(r.clips, r.index, t);
        if (step.action === 'next-clip') {
          player.current?.seek(step.seekTo);
          return { ...r, index: step.index };
        }
        if (step.action === 'finished') {
          player.current?.pause();
          return { ...r, finished: true };
        }
        return r;
      });
    }, 250);
    return () => window.clearInterval(interval);
  }, []);

  const sections = lecture?.analysis?.sections ?? [];
  const active = sectionIndexAt(sections, time);

  // "Follow the video": when playback moves into a new topic, show that slide.
  useEffect(() => {
    if (follow && active >= 0) setSlide(active);
  }, [active, follow]);

  const seek = useCallback((t: number) => {
    setReel(null); // jumping somewhere manually ends the reel
    setDock((d) => (d === 'hidden' ? 'small' : d));
    player.current?.seek(t);
  }, []);

  const playReel = useCallback((clips: ReelClip[]) => {
    if (clips.length === 0) return;
    setReel({ clips, index: 0, finished: false });
    setDock('large');
    player.current?.seek(clips[0].start);
    // On phones and tablets the video is at the top of the page, so bring it into view.
    if (window.matchMedia('(max-width: 1100px)').matches) window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  if (loadError) {
    return (
      <div className="page">
        <p className="error">{loadError}</p>
        <div className="row">
          <button onClick={() => window.location.reload()}>↻ Try again</button>
          <a href="#/">← Back to all lectures</a>
        </div>
      </div>
    );
  }
  if (!lecture) return <div className="page"><p className="muted">Loading…</p></div>;

  if (lecture.status === 'processing') {
    return (
      <div className="page center">
        <div className="spinner" />
        <h2>Gemini is watching your lecture…</h2>
        <p className="muted">This usually takes 1–3 minutes for an hour-long lecture. You can leave this page open.</p>
      </div>
    );
  }
  if (lecture.status === 'failed' || !lecture.analysis || !lecture.radar) {
    return (
      <div className="page">
        <h2>Something went wrong</h2>
        <p className="error">{lecture.error ?? 'The analysis is missing.'}</p>
        <a href="#/">← Try another lecture</a>
      </div>
    );
  }

  const { analysis, radar } = lecture;
  const questionText = (qid: string) => analysis.quiz.find((q) => q.id === qid)?.question ?? '';
  const tabs: [Tab, string][] = [['slides', 'Slides'], ['radar', 'Exam radar'], ['quiz', 'Quiz'], ['cards', 'Flashcards'], ['ask', chatEnabled ? '💬 Ask the lecture' : '💬 Ask · soon']];
  const ask = (question: string) => { setQueuedQuestion(question); setTab('ask'); };
  // Suggested questions, built from what the exam radar ranks highest.
  const top = radar.ranking.slice(0, 2);
  const suggestions = [
    ...(top[0] ? [`Explain "${top[0].title}" in simple terms`, `Why might "${top[0].title}" be on the exam?`] : []),
    ...(top[1] ? [`Give me an example of "${top[1].title}"`] : []),
    'What are the most important things to remember from this lecture?',
  ];

  return (
    <div className={`lecture-layout layout-dock-${dock}`}>
      <aside className="lecture-sidebar">
        <a href="#/" className="back">← All lectures</a>
        <Outline sections={analysis.sections} radar={radar.ranking} selected={slide} playing={active}
          onSelect={(i) => { setFollow(false); setSlide(i); setTab('slides'); }} />
      </aside>

      <main className="lecture-main">
        <header className="lecture-header">
          <h1>{analysis.title}</h1>
          <p className="muted">{formatDuration(analysis.duration)} lecture · {analysis.sections.length} topics · {analysis.quiz.length} quiz questions · {analysis.flashcards.length} flashcards</p>
        </header>

        <nav className="tabs" role="tablist">
          {tabs.map(([key, label]) => (
            <button key={key} role="tab" aria-selected={tab === key} className={tab === key ? 'tab tab-active' : 'tab'} onClick={() => setTab(key)}>{label}</button>
          ))}
        </nav>

        {/* Every tab stays mounted, so quiz answers survive switching tabs. */}
        <div hidden={tab !== 'slides'}>
          <Slides sections={analysis.sections} radar={radar.ranking} index={slide}
            onIndexChange={(i) => { setFollow(false); setSlide(i); }}
            activeIndex={active} follow={follow} onFollowChange={setFollow} onPlay={seek} active={tab === 'slides'} onAsk={chatEnabled ? ask : undefined} />
        </div>
        <div hidden={tab !== 'radar'}>
          <RadarList ranking={radar.ranking} heatmap={radar.heatmap} sections={analysis.sections}
            duration={analysis.duration} currentTime={time} onSeek={seek} />
        </div>
        <div hidden={tab !== 'quiz'}>
          <Quiz lectureId={lecture.id} questions={analysis.quiz} duration={analysis.duration} onPlayReel={playReel} />
        </div>
        <div hidden={tab !== 'cards'}>
          <Flashcards cards={analysis.flashcards} onSeek={seek} active={tab === 'cards'} />
        </div>
        <div hidden={tab !== 'ask'}>
          {chatEnabled ? (
            <Chat lectureId={lecture.id} suggestions={suggestions} hasTranscript={lecture.has_transcript ?? false}
              onSeek={seek} queued={queuedQuestion} onQueuedHandled={() => setQueuedQuestion(null)} />
          ) : (
            <div className="coming-soon">
              <h2>💬 Ask the lecture is coming soon</h2>
              <p className="muted">
                Soon you'll be able to ask questions about this lecture and get answers with clickable timestamps
                that jump to the exact moment it was explained. Until then, the slides, exam radar, quiz and
                flashcards are all ready to use.
              </p>
            </div>
          )}
        </div>
      </main>

      <section className={`video-dock dock-${dock}`} aria-label="Lecture video">
        <div className="dock-bar">
          <span className="dock-title">{active >= 0 ? `${active + 1}. ${analysis.sections[active].title}` : 'Lecture video'} · {formatTime(time)}</span>
          <div className="dock-buttons">
            {dock !== 'hidden' && (
              <button onClick={() => setDock(dock === 'small' ? 'large' : 'small')} title={dock === 'small' ? 'Bigger video' : 'Smaller video'}>
                {dock === 'small' ? '⤢ Bigger' : '⤡ Smaller'}
              </button>
            )}
            <button onClick={() => { if (dock !== 'hidden') player.current?.pause(); setDock(dock === 'hidden' ? 'small' : 'hidden'); }}>
              {dock === 'hidden' ? '▶ Show video' : '— Hide'}
            </button>
          </div>
        </div>
        <div className="dock-body">
          <Player ref={player} source={lecture.source} />
          {reel && (
            <div className={`reel-banner ${reel.finished ? 'reel-done' : ''}`}>
              {reel.finished ? (
                <>
                  <span><strong>Reel finished.</strong> Now retry the questions you missed.</span>
                  <button onClick={() => { setReel(null); setDock('small'); setTab('quiz'); }}>Go to quiz</button>
                </>
              ) : (
                <>
                  <div className="reel-head">
                    <strong>Rewatch reel · clip {reel.index + 1} of {reel.clips.length}</strong>
                    <span className="muted">{formatTime(reel.clips[reel.index].start)}–{formatTime(reel.clips[reel.index].end)}</span>
                    <button onClick={() => { setReel(null); player.current?.pause(); setDock('small'); }}>Stop</button>
                  </div>
                  <p className="reel-for">For: {reel.clips[reel.index].question_ids.map(questionText).join(' · ')}</p>
                  <div className="progress"><div style={{ width: `${reelProgress(reel.clips, reel.index, time) * 100}%` }} /></div>
                </>
              )}
            </div>
          )}
          <Heatmap compact heatmap={radar.heatmap} sections={analysis.sections} duration={analysis.duration} currentTime={time} onSeek={seek} />
        </div>
      </section>
    </div>
  );
}
