/** 754 → "12:34", 3725 → "1:02:05" */
export function formatTime(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, '0');
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`;
}

/** 242 → "4 min", 45 → "45 sec", 3725 → "1 h 2 min" */
export function formatDuration(seconds: number): string {
  const s = Math.round(seconds);
  if (s < 60) return `${s} sec`;
  const minutes = Math.round(s / 60);
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

/** Which section is playing at this time (or -1). */
export function sectionIndexAt(sections: { start: number; end: number }[], time: number): number {
  return sections.findIndex((s, i) => time >= s.start && (time < s.end || (i === sections.length - 1 && time <= s.end)));
}
