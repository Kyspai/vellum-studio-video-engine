export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface SceneData {
  id: number;
  kicker: string;
  headline: string;
  asset: string;
  theme: "linen" | "warm_sand" | "charcoal" | "sage" | "tarmac_dark" | "tarmac_bone";
  motion: "zoom_in" | "zoom_out" | "pan_up" | "pan_down" | "dolly_left" | "dolly_right";
  transition: "whip_left" | "whip_right" | "light_leak" | "none";
  is_cta?: boolean;
  text: string;
  start_sec: number;
  end_sec: number;
  duration_sec: number;
  words: WordTiming[];
}

export interface TimelineData {
  campaign_id: string;
  brand: string;
  title: string;
  promo_code: string;
  promo_text: string;
  fps: number;
  width: number;
  height: number;
  total_duration_sec: number;
  total_frames: number;
  voice_provider: string;
  voice_name: string;
  configured_default_voice: string;
  single_voice_lock: boolean;
  audio_file: string;
  cta_silence_drop_sec: number;
  scenes: SceneData[];
}
