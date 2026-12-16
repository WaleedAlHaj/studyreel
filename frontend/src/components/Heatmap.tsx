import type { Section } from '../lib/types';
import { formatTime } from '../lib/time';

interface Props {
  heatmap: number[];
  sections: Section[];
  duration: number;
  currentTime: number;
  onSeek: (t: number) => void;
  compact?: boolean;
}

/** A strip across the video's timeline: warmer where the professor signalled importance. Click to jump. */
export function Heatmap({ heatmap, sections, duration, currentTime, onSeek, compact = false }: Props) {
  const binWidth = duration / heatmap.length;
  return (
    <div className={`heatmap ${compact ? 'heatmap-compact' : ''}`} aria-label="Exam radar timeline">
      <div className="heatmap-bins">
        {heatmap.map((v, i) => (
          <button
            key={i}
            className="heatmap-bin"
            style={{ '--heat': v } as React.CSSProperties}
            title={`${formatTime(i * binWidth)}: ${v >= 0.66 ? 'high' : v >= 0.33 ? 'medium' : 'low'} emphasis`}
            onClick={() => onSeek(i * binWidth)}
          />
        ))}
        {sections.slice(1).map((s) => (
          <span key={s.start} className="heatmap-divider" style={{ left: `${(s.start / duration) * 100}%` }} />
        ))}
        <span className="heatmap-playhead" style={{ left: `${Math.min(100, (currentTime / duration) * 100)}%` }} />
      </div>
      <div className="heatmap-legend">
        <span>0:00</span>
        {!compact && <span>Warmer = your professor stressed it · click anywhere to jump there</span>}
        <span>{formatTime(duration)}</span>
      </div>
    </div>
  );
}
