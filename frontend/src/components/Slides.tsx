import { useEffect, useState } from 'react';
import type { RadarItem, Section } from '../lib/types';
import { formatTime } from '../lib/time';

interface Props {
  sections: Section[];
  radar: RadarItem[];
  index: number;
  onIndexChange: (i: number) => void;
  activeIndex: number;           // the section the video is currently in
  follow: boolean;
  onFollowChange: (v: boolean) => void;
  onPlay: (t: number) => void;
  /** Only the visible tab listens to the keyboard. */
  active: boolean;
  /** Left out when the chat is turned off. */
  onAsk?: (question: string) => void;
}

const levelOf = (radar: RadarItem[], i: number) => radar.find((r) => r.section_index === i)?.level ?? 'low';

function Slide({ s, i, total, level, playing, onPlay, onAsk }: {
  s: Section; i: number; total: number; level: string; playing: boolean; onPlay: (t: number) => void; onAsk?: (q: string) => void;
}) {
  return (
    <article className={`slide ${playing ? 'slide-playing' : ''}`}>
      <div className="slide-meta">
        <span>Topic {i + 1} of {total}</span>
        <span className={`badge badge-${level}`}>{level} priority</span>
        {playing && <span className="now-playing">● Now playing</span>}
      </div>
      <h2 className="slide-title">{s.title}</h2>
      <p className="slide-summary">{s.summary}</p>
      <ul className="slide-points">
        {s.key_points.map((p) => <li key={p}>{p}</li>)}
      </ul>
      <div className="slide-footer">
        <div className="row">
          <button className="play-button" onClick={() => onPlay(s.start)}>
            ▶ Watch this part · {formatTime(s.start)}–{formatTime(s.end)}
          </button>
          {onAsk && (
            <button className="ask-button" onClick={() => onAsk(`Explain "${s.title}" in more detail, with an example.`)}>
              💬 Ask about this
            </button>
          )}
        </div>
        <div className="tags">{s.concepts.map((c) => <span key={c} className="tag">{c}</span>)}</div>
      </div>
    </article>
  );
}

/** Study slides: one big slide at a time (← → to move), or all of them as a scrolling page. */
export function Slides({ sections, radar, index, onIndexChange, activeIndex, follow, onFollowChange, onPlay, active, onAsk }: Props) {
  const [showAll, setShowAll] = useState(false);
  const last = sections.length - 1;
  const go = (i: number) => onIndexChange(Math.max(0, Math.min(last, i)));

  useEffect(() => {
    if (showAll || !active) return;
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (target.closest('input, textarea, select, [contenteditable="true"]')) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); go(index + 1); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); go(index - 1); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  return (
    <div className="slides">
      <div className="slides-toolbar">
        <div className="segmented">
          <button className={!showAll ? 'on' : ''} onClick={() => setShowAll(false)}>One at a time</button>
          <button className={showAll ? 'on' : ''} onClick={() => setShowAll(true)}>All slides</button>
        </div>
        <label className="switch">
          <input type="checkbox" checked={follow} onChange={(e) => onFollowChange(e.target.checked)} />
          Follow the video
        </label>
      </div>

      {showAll ? (
        <div className="slide-stack">
          {sections.map((s, i) => (
            <Slide key={s.start} s={s} i={i} total={sections.length} level={levelOf(radar, i)} playing={i === activeIndex} onPlay={onPlay} onAsk={onAsk} />
          ))}
        </div>
      ) : (
        <>
          <Slide s={sections[index]} i={index} total={sections.length} level={levelOf(radar, index)} playing={index === activeIndex} onPlay={onPlay} onAsk={onAsk} />
          <div className="slide-nav">
            <button onClick={() => go(index - 1)} disabled={index === 0}>← Previous</button>
            <div className="dots">
              {sections.map((s, i) => (
                <button key={s.start} className={`dot ${i === index ? 'dot-on' : ''} dot-${levelOf(radar, i)}`}
                  onClick={() => go(i)} aria-label={`Topic ${i + 1}: ${s.title}`} />
              ))}
            </div>
            <button onClick={() => go(index + 1)} disabled={index === last}>Next →</button>
          </div>
          <p className="kbd-hint">Tip: use the ← → keys</p>
        </>
      )}
    </div>
  );
}
