import type { RadarItem, Section } from '../lib/types';
import { formatTime } from '../lib/time';
import { Heatmap } from './Heatmap';

interface Props {
  ranking: RadarItem[];
  heatmap: number[];
  sections: Section[];
  duration: number;
  currentTime: number;
  onSeek: (t: number) => void;
}

export function RadarList({ ranking, heatmap, sections, duration, currentTime, onSeek }: Props) {
  return (
    <div className="radar">
      <p className="lead">
        What your professor signalled matters, from exam mentions, "remember this", warnings, repetition and time spent.
        Short on time? Start at the top.
      </p>
      <Heatmap heatmap={heatmap} sections={sections} duration={duration} currentTime={currentTime} onSeek={onSeek} />
      <ol className="radar-list">
        {ranking.map((r, rank) => (
          <li key={r.section_index} className={`radar-item radar-${r.level}`}>
            <div className="radar-head">
              <span className="radar-rank">{rank + 1}</span>
              <h3>{r.title}</h3>
              <span className={`badge badge-${r.level}`}>{r.level}</span>
            </div>
            {r.reasons.length > 0 ? (
              <ul className="reasons">{r.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
            ) : (
              <p className="muted">No special emphasis detected.</p>
            )}
            <button className="play-button small" onClick={() => onSeek(r.start)}>▶ Watch from {formatTime(r.start)}</button>
          </li>
        ))}
      </ol>
    </div>
  );
}
