import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneData } from "../types";

interface Props {
  scene: SceneData;
  sceneIndex: number;
  totalScenes: number;
  promoText: string;
  brand: string;
}

const THEMES = {
  linen: {
    bg: "#F7F5F0",
    bg2: "#EFEAE2",
    card: "rgba(255, 255, 255, 0.94)",
    cardBorder: "#DDD6CA",
    ink: "#1E1E1E",
    muted: "#6B665D",
    accent: "#B86B4B",
  },
  warm_sand: {
    bg: "#EFEAE2",
    bg2: "#E6DFD3",
    card: "rgba(251, 249, 245, 0.95)",
    cardBorder: "#D7CFC2",
    ink: "#1E1E1E",
    muted: "#645F56",
    accent: "#B86B4B",
  },
  charcoal: {
    bg: "#1E1E1E",
    bg2: "#161614",
    card: "rgba(42, 42, 39, 0.94)",
    cardBorder: "rgba(247, 245, 240, 0.16)",
    ink: "#F7F5F0",
    muted: "#C5BFB4",
    accent: "#C97D5D",
  },
  sage: {
    bg: "#7D8B75",
    bg2: "#6C7A65",
    card: "rgba(247, 245, 240, 0.95)",
    cardBorder: "#DCE1D7",
    ink: "#1E1E1E",
    muted: "#5B6058",
    accent: "#B86B4B",
  },
  tarmac_dark: {
    bg: "#121214",
    bg2: "#0B0B0D",
    card: "rgba(28, 28, 32, 0.96)",
    cardBorder: "rgba(237, 234, 226, 0.16)",
    ink: "#EDEAE2",
    muted: "#8C8F94",
    accent: "#D93829",
  },
  tarmac_bone: {
    bg: "#E6E2D8",
    bg2: "#DBD6C9",
    card: "rgba(245, 242, 235, 0.96)",
    cardBorder: "#C8C2B4",
    ink: "#18181A",
    muted: "#5A5C60",
    accent: "#D93829",
  },
};

export const SceneSlide: React.FC<Props> = ({ scene, sceneIndex, totalScenes, promoText, brand }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const th = THEMES[scene.theme] ?? THEMES.linen;

  // 1) Spring overshoot baslik karti animasyonu
  const headerSpring = spring({
    frame,
    fps,
    config: { damping: 11, stiffness: 185, mass: 0.75 },
  });
  const headerScale = interpolate(headerSpring, [0, 1], [0.84, 1]);
  const headerY = interpolate(headerSpring, [0, 1], [28, 0]);
  const headerOpacity = interpolate(frame, [0, 6], [0, 1], { extrapolateRight: "clamp" });

  // 2) Sahne giris / cikis gecisleri (whip-pan + motion blur / warm light-leak)
  const enterProgress = interpolate(frame, [0, 9], [0, 1], { extrapolateRight: "clamp" });
  const exitProgress = interpolate(frame, [Math.max(0, durationInFrames - 8), durationInFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  let stageTx = 0;
  let stageBlur = 0;
  let leakOpacity = 0;

  if (scene.transition === "whip_left") {
    stageTx = interpolate(enterProgress, [0, 1], [95, 0]) - interpolate(exitProgress, [0, 1], [0, 95]);
    stageBlur = interpolate(enterProgress, [0, 0.5, 1], [8, 2, 0]) + interpolate(exitProgress, [0, 1], [0, 7]);
  } else if (scene.transition === "whip_right") {
    stageTx = interpolate(enterProgress, [0, 1], [-95, 0]) + interpolate(exitProgress, [0, 1], [0, 95]);
    stageBlur = interpolate(enterProgress, [0, 0.5, 1], [8, 2, 0]) + interpolate(exitProgress, [0, 1], [0, 7]);
  } else if (scene.transition === "light_leak") {
    leakOpacity =
      interpolate(enterProgress, [0, 0.4, 1], [0.55, 0.25, 0]) +
      interpolate(exitProgress, [0, 1], [0, 0.48]);
  }

  // 3) Sub-pixel akici Ken Burns / dolly hareketi
  const progress = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  let imgScale = 1.04;
  let imgX = 0;
  let imgY = 0;

  switch (scene.motion) {
    case "zoom_in":
      imgScale = interpolate(progress, [0, 1], [1.02, 1.13]);
      break;
    case "zoom_out":
      imgScale = interpolate(progress, [0, 1], [1.14, 1.02]);
      break;
    case "pan_up":
      imgScale = 1.12;
      imgY = interpolate(progress, [0, 1], [24, -24]);
      break;
    case "pan_down":
      imgScale = 1.12;
      imgY = interpolate(progress, [0, 1], [-24, 24]);
      break;
    case "dolly_left":
      imgScale = 1.11;
      imgX = interpolate(progress, [0, 1], [22, -22]);
      break;
    case "dolly_right":
      imgScale = 1.11;
      imgX = interpolate(progress, [0, 1], [-22, 22]);
      break;
  }

  // 4) 9. sahne CTA spring rozeti
  const ctaSpring = spring({
    frame: Math.max(0, frame - 6),
    fps,
    config: { damping: 10, stiffness: 190, mass: 0.7 },
  });

  const barTextCol = scene.theme === "sage" ? "#F7F5F0" : th.muted;

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(165deg, ${th.bg} 0%, ${th.bg2} 100%)`,
        overflow: "hidden",
      }}
    >
      {/* Ust 9-bolmeli ilerleme cubugu + Vellum Studio marka imzasi (Y: 200-270 px) */}
      <div
        style={{
          position: "absolute",
          top: 204,
          left: 72,
          right: 72,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 14,
        }}
      >
        <div style={{ display: "flex", width: "100%", gap: 10 }}>
          {Array.from({ length: totalScenes }).map((_, i) => (
            <div
              key={i}
              style={{
                flex: 1,
                height: 6,
                borderRadius: 4,
                backgroundColor:
                  i <= sceneIndex
                    ? th.accent
                    : scene.theme === "charcoal" || scene.theme === "tarmac_dark"
                    ? "rgba(247,245,240,0.2)"
                    : "rgba(30,30,30,0.14)",
              }}
            />
          ))}
        </div>
        <div
          style={{
            fontFamily: "'Montserrat', sans-serif",
            fontWeight: 600,
            fontSize: 20,
            letterSpacing: "0.26em",
            color: barTextCol,
            textTransform: "uppercase",
          }}
        >
          {brand || "VELLUM STUDIO"}
        </div>
      </div>

      {/* Spring Overshoot Baslik Karti (Y: 300 - 430 px, 9:16 Guvenli Alan) */}
      <div
        style={{
          position: "absolute",
          top: 300,
          left: 72,
          right: 72,
          height: 130,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          backgroundColor: th.card,
          border: `2px solid ${th.cardBorder}`,
          borderRadius: 24,
          boxShadow: "0 14px 36px rgba(0, 0, 0, 0.10)",
          transform: `translateY(${headerY}px) scale(${headerScale})`,
          opacity: headerOpacity,
          padding: "0 32px",
        }}
      >
        <div
          style={{
            fontFamily: "'Montserrat', sans-serif",
            fontWeight: 600,
            fontSize: 20,
            letterSpacing: "0.22em",
            color: th.accent,
            marginBottom: 6,
            textTransform: "uppercase",
          }}
        >
          {scene.kicker}
        </div>
        <div
          style={{
            fontFamily: "'Cormorant Garamond', Georgia, serif",
            fontWeight: 600,
            fontSize: 44,
            letterSpacing: "0.06em",
            color: th.ink,
            textAlign: "center",
            lineHeight: 1.05,
            whiteSpace: "nowrap",
          }}
        >
          {scene.headline}
        </div>
      </div>

      {/* Fotogercekci Mockup veya MP4/WebM B-Roll Sahnesi (Y: 450 - 1060 px, 9:16 Guvenli Alan) */}
      <div
        style={{
          position: "absolute",
          top: 450,
          left: 72,
          right: 72,
          height: 610,
          borderRadius: 30,
          overflow: "hidden",
          boxShadow: "0 26px 64px rgba(18, 17, 15, 0.24)",
          border: `2px solid ${th.cardBorder}`,
          transform: `translateX(${stageTx}px)`,
          filter: stageBlur > 0.2 ? `blur(${stageBlur.toFixed(1)}px)` : undefined,
        }}
      >
        {/\.(mp4|webm)$/i.test(scene.asset) ? (
          <OffthreadVideo
            muted
            src={staticFile(scene.asset)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `translate3d(${imgX}px, ${imgY}px, 0) scale(${imgScale})`,
            }}
          />
        ) : (
          <Img
            src={staticFile(scene.asset)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `translate3d(${imgX}px, ${imgY}px, 0) scale(${imgScale})`,
            }}
          />
        )}
      </div>

      {/* 9. Sahne Imza CTA Karti (Y: 1272 - 1372 px, alt UI'dan guvenli) */}
      {scene.is_cta && (
        <div
          style={{
            position: "absolute",
            top: 1272,
            left: 96,
            right: 96,
            height: 92,
            borderRadius: 46,
            backgroundColor: th.accent,
            boxShadow: `0 18px 40px ${th.accent}70`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(ctaSpring, [0, 1], [0.8, 1])})`,
          }}
        >
          <span
            style={{
              fontFamily: "'Montserrat', sans-serif",
              fontWeight: 600,
              fontSize: 25,
              letterSpacing: "0.12em",
              color: "#FFFFFF",
              whiteSpace: "nowrap",
            }}
          >
            {promoText}
          </span>
        </div>
      )}

      {/* Sicak Light-Leak Gecis Katmani */}
      {leakOpacity > 0.01 && (
        <AbsoluteFill
          style={{
            background:
              "radial-gradient(circle at 78% 28%, rgba(235, 178, 128, 0.85) 0%, rgba(184, 107, 75, 0.35) 45%, rgba(247, 245, 240, 0) 78%)",
            opacity: leakOpacity,
            mixBlendMode: "screen",
            pointerEvents: "none",
          }}
        />
      )}

      {/* Sicak Japandi Vinyet */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse at center, rgba(0,0,0,0) 62%, rgba(20,18,15,0.22) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Ince %3 Film Gren Dokusu */}
      <AbsoluteFill style={{ opacity: 0.032, pointerEvents: "none", mixBlendMode: "overlay" }}>
        <svg width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
          <filter id={`grain-${sceneIndex}`}>
            <feTurbulence type="fractalNoise" baseFrequency="0.78" numOctaves="2" seed={sceneIndex * 17 + (frame % 7)} />
          </filter>
          <rect width="100%" height="100%" filter={`url(#grain-${sceneIndex})`} />
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
