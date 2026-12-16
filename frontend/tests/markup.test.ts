import { describe, expect, it } from 'vitest';
import { parseAnswer, parseInline, parseTimestamp } from '../src/lib/markup';

describe('parseTimestamp', () => {
  it('reads m:ss and h:mm:ss', () => {
    expect(parseTimestamp('[12:34]')).toBe(754);
    expect(parseTimestamp('1:02:05')).toBe(3725);
  });
});

describe('parseInline', () => {
  it('turns timestamps into clickable parts and keeps the text around them', () => {
    expect(parseInline('Explained at [5:00] and **again** later')).toEqual([
      { type: 'text', text: 'Explained at ' },
      { type: 'time', label: '5:00', seconds: 300 },
      { type: 'text', text: ' and ' },
      { type: 'bold', text: 'again' },
      { type: 'text', text: ' later' },
    ]);
  });

  it('leaves other brackets and HTML-like text as plain text', () => {
    expect(parseInline('see [note] <b>x</b>')).toEqual([{ type: 'text', text: 'see [note] <b>x</b>' }]);
  });
});

describe('parseAnswer', () => {
  it('splits paragraphs, bullet lists and the "Beyond the lecture" note', () => {
    const blocks = parseAnswer('First paragraph [1:00].\n\n- one\n- two\n\nBeyond the lecture: extra detail.');
    expect(blocks.map((b) => b.type)).toEqual(['paragraph', 'list', 'beyond']);
    expect(blocks[1]).toMatchObject({ type: 'list', items: [[{ text: 'one' }], [{ text: 'two' }]] });
    expect(blocks[2]).toMatchObject({ type: 'beyond', content: [{ type: 'text', text: 'extra detail.' }] });
  });

  it('handles a paragraph followed directly by bullets', () => {
    expect(parseAnswer('Here is why:\n- a\n- b').map((b) => b.type)).toEqual(['paragraph', 'list']);
  });

  it('recognises a bold "Beyond the lecture" heading', () => {
    expect(parseAnswer('**Beyond the lecture:** more')[0]).toMatchObject({ type: 'beyond' });
  });
});
