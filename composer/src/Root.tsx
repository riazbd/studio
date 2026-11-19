import React from 'react';
import {Composition} from 'remotion';
import {Story, StoryProps, totalFrames} from './Story';

const defaults: StoryProps = {fps: 30, title: '', crossfade: 1.5, shots: [], narration: null, music: null};

export const Root: React.FC = () => (
  <Composition
    id="Story"
    component={Story}
    width={1920}
    height={1080}
    fps={30}
    durationInFrames={300}
    defaultProps={defaults}
    calculateMetadata={({props}) => ({durationInFrames: Math.max(30, totalFrames(props)), fps: props.fps})}
  />
);
