/**
 * Turns the tutor's plain-text answer into simple blocks (paragraphs, bullet lists,
 * a "Beyond the lecture" note) with inline bold text and clickable [12:34] timestamps.
 * Builds data, not HTML, so nothing in an answer can inject markup into the page.
 */
export type Inline = { type: 'text'; text: string } | { type: 'bold'; text: string } | { type: 'time'; label: string; seconds: number };
export type Block = { type: 'paragraph' | 'beyond'; content: Inline[] } | { type: 'list'; items: Inline[][] };

const INLINE = /(\*\*[^*]+\*\*|\[\d{1,2}:\d{2}(?::\d{2})?\])/g;

export function parseTimestamp(label: string): number {
  const parts = label.replace(/[[\]]/g, '').split(':').map(Number);
  return parts.reduce((total, n) => total * 60 + n, 0);
}

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  for (const piece of text.split(INLINE)) {
    if (!piece) continue;
    if (piece.startsWith('**') && piece.endsWith('**')) out.push({ type: 'bold', text: piece.slice(2, -2) });
    else if (/^\[\d{1,2}:\d{2}(?::\d{2})?\]$/.test(piece)) out.push({ type: 'time', label: piece.slice(1, -1), seconds: parseTimestamp(piece) });
    else out.push({ type: 'text', text: piece });
  }
  return out;
}

export function parseAnswer(answer: string): Block[] {
  const blocks: Block[] = [];
  for (const chunk of answer.trim().split(/\n\s*\n/)) {
    const lines = chunk.split('\n').map((l) => l.trim()).filter(Boolean);
    if (lines.length === 0) continue;
    if (lines.every((l) => /^[-*•]\s+/.test(l))) {
      blocks.push({ type: 'list', items: lines.map((l) => parseInline(l.replace(/^[-*•]\s+/, ''))) });
    } else if (/^\**beyond the lecture/i.test(lines[0])) {
      blocks.push({ type: 'beyond', content: parseInline(lines.join(' ').replace(/^\**beyond the lecture:?\**:?\s*/i, '')) });
    } else {
      // A paragraph followed by bullets in the same chunk: split them.
      const bulletStart = lines.findIndex((l) => /^[-*•]\s+/.test(l));
      if (bulletStart > 0 && lines.slice(bulletStart).every((l) => /^[-*•]\s+/.test(l))) {
        blocks.push({ type: 'paragraph', content: parseInline(lines.slice(0, bulletStart).join(' ')) });
        blocks.push({ type: 'list', items: lines.slice(bulletStart).map((l) => parseInline(l.replace(/^[-*•]\s+/, ''))) });
      } else {
        blocks.push({ type: 'paragraph', content: parseInline(lines.join(' ')) });
      }
    }
  }
  return blocks;
}
