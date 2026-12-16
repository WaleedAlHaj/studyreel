import type { ReelClip } from './types';

export type ReelStep =
  | { action: 'keep-playing' }
  | { action: 'next-clip'; index: number; seekTo: number }
  | { action: 'finished' };

/**
 * Decides what the reel player should do, given the clip it's on and where the video is.
 * Pure function so the playback logic can be unit tested without a real video player.
 */
export function reelStep(clips: ReelClip[], index: number, currentTime: number): ReelStep {
  const clip = clips[index];
  if (!clip) return { action: 'finished' };
  // A small tolerance, because players report time in coarse steps.
  if (currentTime < clip.end - 0.25) return { action: 'keep-playing' };
  const next = index + 1;
  if (next >= clips.length) return { action: 'finished' };
  return { action: 'next-clip', index: next, seekTo: clips[next].start };
}

/** Overall reel progress from 0 to 1, for the progress bar. */
export function reelProgress(clips: ReelClip[], index: number, currentTime: number): number {
  const total = clips.reduce((sum, c) => sum + (c.end - c.start), 0);
  if (total <= 0) return 0;
  const done = clips.slice(0, index).reduce((sum, c) => sum + (c.end - c.start), 0);
  const clip = clips[index];
  const inClip = clip ? Math.min(Math.max(currentTime - clip.start, 0), clip.end - clip.start) : 0;
  return Math.min(1, (done + inClip) / total);
}
