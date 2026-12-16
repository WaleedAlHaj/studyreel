import type { RadarItem, Section } from '../lib/types';
import { formatTime } from '../lib/time';

interface Props {
  sections: Section[];
  radar: RadarItem[];
  selected: number;
  playing: number;
  onSelect: (i: number) => void;
}

/** The lecture's topics in order: where you are, and what matters most. */
export function Outline({ sections, radar, selected, playing, onSelect }: Props) {
  const level = (i: number) => radar.find((r) => r.section_index === i)?.level ?? 'low';
  return (
    <nav className="outline" aria-label="Lecture topics">
      <p className="outline-label">Topics</p>
      <ol>
        {sections.map((s, i) => (
          <li key={s.start}>
            <button className={`outline-item ${i === selected ? 'outline-selected' : ''}`} onClick={() => onSelect(i)}>
              <span className={`priority-dot dot-${level(i)}`} title={`${level(i)} priority`} />
              <span className="outline-text">
                <span className="outline-title">{s.title}</span>
                <span className="outline-time">{formatTime(s.start)}{i === playing ? ' · playing' : ''}</span>
              </span>
            </button>
          </li>
        ))}
      </ol>
      <div className="outline-legend">
        <span><span className="priority-dot dot-high" /> high</span>
        <span><span className="priority-dot dot-medium" /> medium</span>
        <span><span className="priority-dot dot-low" /> low</span>
      </div>
    </nav>
  );
}
