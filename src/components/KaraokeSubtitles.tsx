import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { WordTiming } from "../types";

interface Props {
  words: WordTiming[];
  globalSec: number;
  darkSurface: boolean;
  accentColor?: string;
}

/**
 * Taban Cizgisi Kilitli Parlayan Karaoke Serif Altyazi (Y: 1100 - 1240 px)
 * - 3-5 kelimelik akici bloklar halinde gosterilir (TikTok/Reels/Shorts UI'leriyle SIFIR cakisma)
 * - Aktif kelime yumusak parilti + hafif spring scale alir
 * - Sabit inline-flex kutular sayesinde komsu kelimelere ASLA carpmaz, yukari-asagi ziplamaz
 */
export const KaraokeSubtitles: React.FC<Props> = ({ words, globalSec, darkSurface, accentColor = "#B86B4B" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!words || words.length === 0) return null;

  // Aktif kelimeyi bul
  let activeIdx = words.findIndex((w) => globalSec >= w.start && globalSec <= w.end + 0.05);
  if (activeIdx === -1) {
    for (let i = words.length - 1; i >= 0; i--) {
      if (globalSec >= words[i].start) {
        activeIdx = i;
        break;
      }
    }
  }
  if (activeIdx === -1) activeIdx = 0;

  // 4 kelimelik temiz bloklara bol
  const chunkSize = 4;
  const chunkIndex = Math.floor(activeIdx / chunkSize);
  const visibleWords = words.slice(chunkIndex * chunkSize, (chunkIndex + 1) * chunkSize);
  const localActive = activeIdx - chunkIndex * chunkSize;

  const activeWordStartFrame = Math.round((words[activeIdx]?.start ?? 0) * fps);
  const pop = spring({
    frame: Math.max(0, frame - activeWordStartFrame),
    fps,
    config: { damping: 14, stiffness: 260, mass: 0.6 },
  });

  const pillBg = darkSurface ? "rgba(247, 245, 240, 0.94)" : "rgba(30, 30, 30, 0.88)";
  const spokenColor = darkSurface ? "#1E1E1E" : "#F7F5F0";
  const upcomingColor = darkSurface ? "rgba(30, 30, 30, 0.48)" : "rgba(247, 245, 240, 0.52)";

  return (
    <div
      style={{
        position: "absolute",
        top: 1100,
        left: 70,
        right: 70,
        height: 140,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          backgroundColor: pillBg,
          borderRadius: 28,
          padding: "20px 36px",
          boxShadow: "0 18px 42px rgba(0,0,0,0.22)",
          border: darkSurface ? "1px solid rgba(30,30,30,0.08)" : "1px solid rgba(247,245,240,0.12)",
          display: "flex",
          flexDirection: "row",
          flexWrap: "wrap",
          alignItems: "baseline",
          justifyContent: "center",
          columnGap: 18,
          rowGap: 6,
          maxWidth: 920,
        }}
      >
        {visibleWords.map((w, idx) => {
          const isActive = idx === localActive;
          const isSpoken = idx < localActive;
          const scale = isActive ? 1 + 0.06 * pop : 1;

          return (
            <span
              key={`${chunkIndex}-${idx}-${w.word}`}
              style={{
                display: "inline-block",
                fontFamily: "'Cormorant Garamond', Georgia, serif",
                fontWeight: 600,
                fontSize: 54,
                lineHeight: 1.15,
                padding: "4px 12px",
                borderRadius: 14,
                backgroundColor: isActive ? accentColor : "transparent",
                color: isActive ? "#FFFFFF" : isSpoken ? spokenColor : upcomingColor,
                boxShadow: isActive ? `0 6px 20px ${accentColor}73` : "none",
                transform: `scale(${scale})`,
                transformOrigin: "center bottom",
                whiteSpace: "nowrap",
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </div>
  );
};
