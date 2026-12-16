import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import type { LectureSource } from '../lib/types';

/** What the rest of the app can do with the video, whichever player is underneath. */
export interface PlayerHandle {
  seek(seconds: number, play?: boolean): void;
  pause(): void;
  currentTime(): number;
}

// ---- Minimal types for the YouTube IFrame Player API (loaded from YouTube at runtime) ----
interface YTPlayer {
  seekTo(seconds: number, allowSeekAhead: boolean): void;
  playVideo(): void;
  pauseVideo(): void;
  getCurrentTime(): number;
  destroy(): void;
}
declare global {
  interface Window {
    YT?: { Player: new (el: HTMLElement, opts: object) => YTPlayer };
    onYouTubeIframeAPIReady?: () => void;
  }
}

let youTubeApi: Promise<void> | null = null;
function loadYouTubeApi(): Promise<void> {
  if (window.YT?.Player) return Promise.resolve();
  youTubeApi ??= new Promise((resolve) => {
    window.onYouTubeIframeAPIReady = () => resolve();
    const script = document.createElement('script');
    script.src = 'https://www.youtube.com/iframe_api';
    document.head.appendChild(script);
  });
  return youTubeApi;
}

const YouTubePlayer = forwardRef<PlayerHandle, { videoId: string }>(({ videoId }, ref) => {
  const host = useRef<HTMLDivElement>(null);
  const player = useRef<YTPlayer | null>(null);
  const ready = useRef(false);
  const pendingSeek = useRef<{ t: number; play: boolean } | null>(null);

  useEffect(() => {
    let cancelled = false;
    loadYouTubeApi().then(() => {
      if (cancelled || !host.current || !window.YT) return;
      const mount = document.createElement('div');
      host.current.appendChild(mount);
      player.current = new window.YT.Player(mount, {
        videoId,
        width: '100%',
        height: '100%',
        playerVars: { rel: 0, modestbranding: 1, playsinline: 1 },
        events: {
          onReady: () => {
            ready.current = true;
            if (pendingSeek.current) {
              player.current?.seekTo(pendingSeek.current.t, true);
              if (pendingSeek.current.play) player.current?.playVideo();
              pendingSeek.current = null;
            }
          },
        },
      });
    });
    return () => {
      cancelled = true;
      player.current?.destroy();
      player.current = null;
      ready.current = false;
    };
  }, [videoId]);

  useImperativeHandle(ref, () => ({
    seek(t, play = true) {
      if (!ready.current) {
        pendingSeek.current = { t, play };
        return;
      }
      player.current?.seekTo(t, true);
      if (play) player.current?.playVideo();
    },
    pause: () => player.current?.pauseVideo(),
    currentTime: () => (ready.current ? player.current?.getCurrentTime() ?? 0 : 0),
  }), []);

  return <div className="player-frame" ref={host} />;
});

const FilePlayer = forwardRef<PlayerHandle, { src: string }>(({ src }, ref) => {
  const video = useRef<HTMLVideoElement>(null);
  useImperativeHandle(ref, () => ({
    seek(t, play = true) {
      const v = video.current;
      if (!v) return;
      v.currentTime = t;
      if (play) void v.play().catch(() => undefined); // autoplay may be blocked until the user interacts
    },
    pause: () => video.current?.pause(),
    currentTime: () => video.current?.currentTime ?? 0,
  }), []);
  return <video className="player-frame" ref={video} src={src} controls preload="metadata" playsInline />;
});

export const Player = forwardRef<PlayerHandle, { source: LectureSource }>(({ source }, ref) =>
  source.type === 'youtube' && source.youtube_id
    ? <YouTubePlayer ref={ref} videoId={source.youtube_id} />
    : <FilePlayer ref={ref} src={source.video_url ?? ''} />,
);
