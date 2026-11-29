import React from 'react';
import {AbsoluteFill, Audio, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

export type Shot = {src: string; seconds: number};
export type Line = {start: number; end: number; text: string};
export type StoryProps = {
  fps: number;
  title: string;
  crossfade: number;
  shots: Shot[];
  narration: null | {src: string; startAt: number; timing: Line[]};
  narrations?: {src: string; startAt: number; timing: Line[]}[];   // one per scene (episode mode)
  music: null | {src: string; volume: number};
  mix?: string;                 // the finished sound (narration + ambience + music, mixed and mastered): played alone
  captions?: Line[];            // exact sentence timings on the film's clock
};

/** Shots overlap by the crossfade, so the film is the sum of shots minus the overlaps. */
export const shotStarts = (p: StoryProps) => {
  const starts: number[] = [];
  let t = 0;
  for (const s of p.shots) {
    starts.push(t);
    t += s.seconds - p.crossfade;
  }
  return {starts, end: t + p.crossfade};
};
export const totalFrames = (p: StoryProps) => Math.round(shotStarts(p).end * p.fps);

/** Captions: long narration lines are split into sentences, each shown for its share of the line's time. */
const captionChunks = (timing: Line[], offset: number) => {
  const out: Line[] = [];
  for (const l of timing) {
    const parts = l.text.match(/[^.!?]+[.!?]*["”']?\s*/g) ?? [l.text];
    const total = parts.reduce((a, s) => a + s.length, 0);
    let t = l.start + offset;
    for (const s of parts) {
      const d = ((l.end - l.start) * s.length) / total;
      out.push({start: t, end: t + d, text: s.trim()});
      t += d;
    }
  }
  return out;
};

const speaking = (timing: Line[], offset: number, t: number) =>
  timing.some((l) => t >= l.start + offset - 0.3 && t <= l.end + offset + 0.4);

export const Story: React.FC<StoryProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const {starts} = shotStarts(p);
  const cf = p.crossfade;
  const fadeAll = interpolate(frame, [0, fps * 1.5, durationInFrames - fps * 2.5, durationInFrames - 1], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const narr = p.narration;
  const all = [...(narr ? [narr] : []), ...(p.narrations ?? [])];
  const caps = p.captions ?? all.flatMap((n) => captionChunks(n.timing, n.startAt));
  const cap = caps.find((c) => t >= c.start && t < c.end);
  const talking = (tt: number) => all.some((n) => speaking(n.timing, n.startAt, tt));

  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{opacity: fadeAll}}>
        {p.shots.map((s, i) => {
          const from = Math.round(starts[i] * fps);
          const dur = Math.round(s.seconds * fps);
          return (
            <Sequence key={i} from={from} durationInFrames={dur}>
              <ShotLayer src={s.src} dur={dur} cf={Math.round(cf * fps)} first={i === 0} last={i === p.shots.length - 1} muted={!!p.mix} />
            </Sequence>
          );
        })}
      </AbsoluteFill>

      {p.title ? (
        <Sequence from={Math.round(fps * 1.0)} durationInFrames={Math.round(fps * 4.5)}>
          <Title text={p.title} />
        </Sequence>
      ) : null}

      {cap ? <Caption key={cap.start} text={cap.text} start={cap.start} end={cap.end} /> : null}

      {p.mix ? <Audio src={staticFile(p.mix)} volume={1} /> : null}

      {(p.mix ? [] : all).map((n, i) => (
        <Sequence key={`n${i}`} from={Math.round(n.startAt * fps)}>
          <Audio src={staticFile(n.src)} volume={1} />
        </Sequence>
      ))}

      {p.music && !p.mix ? (
        <Audio
          src={staticFile(p.music.src)}
          loop
          volume={(f) => {
            const tt = f / fps;
            // the music steps back while the storyteller speaks, and breathes in the pauses
            const duck = talking(tt) ? 0.45 : 1;
            const edge = interpolate(f, [0, fps * 3, durationInFrames - fps * 4, durationInFrames], [0, 1, 1, 0], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            });
            return p.music!.volume * duck * edge;
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

/** One shot: its own picture and its own natural sound, both crossfading with the neighbours. */
const ShotLayer: React.FC<{src: string; dur: number; cf: number; first: boolean; last: boolean; muted?: boolean}> = ({src, dur, cf, first, last, muted}) => {
  const f = useCurrentFrame();
  const fadeIn = first ? 1 : interpolate(f, [0, cf], [0, 1], {extrapolateRight: 'clamp'});
  const fadeOut = last ? 1 : interpolate(f, [dur - cf, dur], [1, 0], {extrapolateLeft: 'clamp'});
  const o = Math.min(fadeIn, fadeOut);
  return (
    <AbsoluteFill style={{opacity: o}}>
      <OffthreadVideo src={staticFile(src)} muted={muted} volume={muted ? 0 : () => 0.9 * o} />
    </AbsoluteFill>
  );
};

const Title: React.FC<{text: string}> = ({text}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const o = interpolate(f, [0, fps, fps * 3.3, fps * 4.5], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', opacity: o}}>
      <div
        style={{
          fontFamily: 'Georgia, "Times New Roman", serif',
          fontSize: 76,
          color: '#fbf6ec',
          letterSpacing: 2,
          textShadow: '0 2px 18px rgba(0,0,0,0.65)',
          fontStyle: 'italic',
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

const Caption: React.FC<{text: string; start: number; end: number}> = ({text, start, end}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  // a very short line (or one whose end came out before its start) still fades: the fades never cross
  const d = Math.max(0.04, end - start);
  const fi = Math.min(0.35, d * 0.4);
  const fo = Math.min(0.25, d * 0.3);
  const o = interpolate(t, [start, start + fi, start + d - fo, start + d], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{justifyContent: 'flex-end', alignItems: 'center', paddingBottom: 80}}>
      <div
        style={{
          maxWidth: 1400,
          textAlign: 'center',
          fontFamily: 'Georgia, "Times New Roman", serif',
          fontSize: 44,
          lineHeight: 1.35,
          color: '#fffaf0',
          opacity: o,
          textShadow: '0 0 6px rgba(0,0,0,0.9), 0 2px 14px rgba(0,0,0,0.7)',
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};
