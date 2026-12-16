import { describe, expect, it } from 'vitest';
import { reelProgress, reelStep } from '../src/lib/reel';
import { formatDuration, formatTime, sectionIndexAt } from '../src/lib/time';

const clips = [
  { start: 100, end: 160, question_ids: ['a'] },
  { start: 500, end: 540, question_ids: ['b'] },
];

describe('reelStep', () => {
  it('keeps playing inside a clip', () => {
    expect(reelStep(clips, 0, 130)).toEqual({ action: 'keep-playing' });
  });
  it('jumps to the next clip when one ends', () => {
    expect(reelStep(clips, 0, 160)).toEqual({ action: 'next-clip', index: 1, seekTo: 500 });
  });
  it('finishes after the last clip', () => {
    expect(reelStep(clips, 1, 541)).toEqual({ action: 'finished' });
  });
  it('treats an empty reel as finished', () => {
    expect(reelStep([], 0, 0)).toEqual({ action: 'finished' });
  });
});

describe('reelProgress', () => {
  it('goes from 0 to 1 across all clips', () => {
    expect(reelProgress(clips, 0, 100)).toBe(0);
    expect(reelProgress(clips, 0, 160)).toBe(0.6); // 60 of 100 seconds
    expect(reelProgress(clips, 1, 540)).toBe(1);
  });
  it('never goes outside 0 to 1, even if the player reports odd times', () => {
    expect(reelProgress(clips, 0, 5)).toBe(0);
    expect(reelProgress(clips, 1, 9999)).toBe(1);
  });
});

describe('time formatting', () => {
  it('formats timestamps', () => {
    expect(formatTime(0)).toBe('0:00');
    expect(formatTime(754)).toBe('12:34');
    expect(formatTime(3725)).toBe('1:02:05');
  });
  it('formats durations', () => {
    expect(formatDuration(45)).toBe('45 sec');
    expect(formatDuration(242)).toBe('4 min');
    expect(formatDuration(3725)).toBe('1 h 2 min');
  });
});

describe('sectionIndexAt', () => {
  const sections = [{ start: 0, end: 100 }, { start: 100, end: 200 }];
  it('finds the playing section', () => {
    expect(sectionIndexAt(sections, 50)).toBe(0);
    expect(sectionIndexAt(sections, 100)).toBe(1);
    expect(sectionIndexAt(sections, 200)).toBe(1);
    expect(sectionIndexAt(sections, 250)).toBe(-1);
  });
});
