import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { KaraokeSubtitles } from "./components/KaraokeSubtitles";
import { SceneSlide } from "./components/SceneSlide";
import { loadVellumFonts } from "./fonts";
import { TimelineData } from "./types";

export type VellumReelProps = {
  timeline: TimelineData;
};

export const VellumReel: React.FC<VellumReelProps> = ({ timeline }) => {
  loadVellumFonts();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const globalSec = frame / fps;

  const scenes = timeline.scenes;
  let activeSceneIndex = scenes.findIndex((s) => globalSec >= s.start_sec && globalSec < s.end_sec);
  if (activeSceneIndex === -1) {
    activeSceneIndex = scenes.length - 1;
  }
  const activeScene = scenes[activeSceneIndex];

  return (
    <AbsoluteFill style={{ backgroundColor: "#1E1E1E" }}>
      <Audio src={staticFile(timeline.audio_file)} />

      {scenes.map((scene, idx) => {
        const from = Math.round(scene.start_sec * fps);
        const nextStart = idx < scenes.length - 1 ? Math.round(scenes[idx + 1].start_sec * fps) : timeline.total_frames;
        const durationInFrames = Math.max(1, nextStart - from);

        return (
          <Sequence key={scene.id} from={from} durationInFrames={durationInFrames}>
            <SceneSlide
              scene={scene}
              sceneIndex={idx}
              totalScenes={scenes.length}
              promoText={timeline.promo_text}
              brand={timeline.brand || "VELLUM STUDIO"}
            />
          </Sequence>
        );
      })}

      {activeScene && (
        <KaraokeSubtitles
          words={activeScene.words}
          globalSec={globalSec}
          darkSurface={activeScene.theme === "charcoal" || activeScene.theme === "tarmac_dark"}
          accentColor={
            activeScene.theme === "tarmac_dark" || activeScene.theme === "tarmac_bone"
              ? "#D93829"
              : "#B86B4B"
          }
        />
      )}
    </AbsoluteFill>
  );
};
