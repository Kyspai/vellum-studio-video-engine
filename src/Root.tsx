import React from "react";
import { Composition, staticFile } from "remotion";
import { VellumReel, VellumReelProps } from "./VellumReel";
import { TimelineData } from "./types";

const FALLBACK_TIMELINE: TimelineData = {
  campaign_id: "01_where_we_met_map",
  brand: "Vellum Studio",
  title: "Where We Met",
  promo_code: "VELLUM15",
  promo_text: "15% OFF • CODE: VELLUM15",
  fps: 30,
  width: 1080,
  height: 1920,
  total_duration_sec: 36,
  total_frames: 1080,
  voice_provider: "edge-tts",
  voice_name: "en-US-AndrewMultilingualNeural",
  configured_default_voice: "Sadaltager",
  single_voice_lock: true,
  audio_file: "audio/master_mix.mp3",
  cta_silence_drop_sec: 0.45,
  scenes: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="VellumReel"
      component={VellumReel}
      durationInFrames={1080}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{ timeline: FALLBACK_TIMELINE } as VellumReelProps}
      calculateMetadata={async () => {
        const res = await fetch(staticFile("audio/timeline.json"));
        const timeline = (await res.json()) as TimelineData;
        return {
          durationInFrames: Math.max(90, timeline.total_frames),
          fps: timeline.fps || 30,
          width: timeline.width || 1080,
          height: timeline.height || 1920,
          props: { timeline },
        };
      }}
    />
  );
};
