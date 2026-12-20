"""
Vellum Studio Video Engine — Neural TTS + 1:1 WordBoundary + 3-Layer Stereo Mastering
- Varsayilan ses: voice-config.json -> Google Gemini TTS 'Sadaltager' (GEMINI_API_KEY varsa)
- GEMINI_API_KEY yoksa: edge-tts tek tutarli sinematik neural ses (SAPI KULLANILMAZ!)
  + gercek milisaniye WordBoundary zamanlamalari
- Sifir olu hava: cumleler arasi 0.06s dogal nefes + 9. sahne CTA oncesi 0.45s sessizlik dususu
- 3 Katmanli Stereo Miks (48 kHz Stereo, -14 LUFS):
    1) VO: highpass 90Hz + 3.5kHz netlik + kompresyon
    2) Telifsiz sicak Japandi akustik piyano/Rhodes (Cmaj9-Am9-Fmaj7-G6, stereo) -16 dB ducking + CTA silence drop
    3) Sahne gecislerinde yumusak low-pass air whoosh / foley
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
VOICE_CONFIG_PATH = BASE_DIR / "voice-config.json"
PUBLIC_AUDIO_DIR = BASE_DIR / "public" / "audio"
BUILD_DIR = BASE_DIR / "build" / "audio"

SR = 48000  # Broadcast 48 kHz Stereo


def get_ffmpeg_exe() -> str:
    sys_ff = shutil.which("ffmpeg")
    if sys_ff:
        return sys_ff
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load_voice_config() -> Dict[str, Any]:
    return json.loads(VOICE_CONFIG_PATH.read_text(encoding="utf-8"))


def _run_ffmpeg(args: List[str]) -> str:
    cmd = [get_ffmpeg_exe(), "-y"] + args
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stderr = res.stderr.decode("utf-8", errors="ignore")
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg error ({res.returncode}): {stderr[-500:]}")
    return stderr


def _read_wav_float_mono(wav_path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    return arr, sr


def _write_wav_stereo_16(stereo: np.ndarray, wav_path: Path, sr: int = SR) -> None:
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    clean = np.nan_to_num(stereo, nan=0.0, posinf=0.99, neginf=-0.99)
    clipped = np.clip(clean, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _trim_silence(audio: np.ndarray, sr: int = SR, thresh: float = 0.008, pad_sec: float = 0.025) -> Tuple[np.ndarray, float]:
    """Bas ve sondaki olu havayi keser; bastan kesilen sureyi (saniye) dondurur."""
    idx = np.where(np.abs(audio) > thresh)[0]
    if len(idx) == 0:
        return audio, 0.0
    pad = int(pad_sec * sr)
    start = max(0, int(idx[0]) - pad)
    end = min(len(audio), int(idx[-1]) + pad)
    return audio[start:end], start / float(sr)


def _proportional_words(text: str, duration: float, offset: float) -> List[Dict[str, Any]]:
    words = [w for w in text.strip().split() if w]
    if not words:
        return []
    weights = [max(2, len(re.sub(r"[^A-Za-z0-9]", "", w))) for w in words]
    total_w = float(sum(weights))
    cur = offset
    out: List[Dict[str, Any]] = []
    for w, wt in zip(words, weights):
        seg = duration * (wt / total_w)
        out.append({"word": w, "start": round(cur, 4), "end": round(cur + seg, 4)})
        cur += seg
    if out:
        out[-1]["end"] = round(offset + duration, 4)
    return out


# ---------------------------------------------------------------------------
# 1. Gemini TTS (Sadaltager) — GEMINI_API_KEY env degiskeninden okunur
# ---------------------------------------------------------------------------
def _synth_gemini_sentence(text: str, out_wav: Path, api_key: str, voice_name: str, model: str) -> None:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
            },
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
    raw_bytes = base64.b64decode(part["data"])
    tmp_raw = out_wav.with_suffix(".pcm")
    mime = (part.get("mimeType") or "").lower()
    if "pcm" in mime or "l16" in mime:
        with wave.open(str(tmp_raw), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(raw_bytes)
        _run_ffmpeg(["-i", str(tmp_raw), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out_wav)])
        tmp_raw.unlink(missing_ok=True)
    else:
        tmp_raw.write_bytes(raw_bytes)
        _run_ffmpeg(["-i", str(tmp_raw), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out_wav)])
        tmp_raw.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 2. Neural Fallback: edge-tts + Gercek WordBoundary Zamanlamalari
# ---------------------------------------------------------------------------
async def _synth_edge_sentence_async(text: str, out_mp3: Path, voice: str, rate: str) -> List[Dict[str, Any]]:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary="WordBoundary")
    events: List[Dict[str, Any]] = []
    with out_mp3.open("wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                events.append({
                    "word": chunk["text"],
                    "start": round(start_s, 4),
                    "end": round(start_s + dur_s, 4),
                })
    return events


def _synth_edge_all(
    sentences: List[str],
    work_dir: Path,
    voices: List[str],
    rate: str,
) -> Tuple[str, List[Tuple[Path, List[Dict[str, Any]]]]]:
    """Tek ses kilidiyle tum 9 cumleyi ayni edge-tts neural sesle uretir."""
    last_err: Optional[Exception] = None
    for voice in voices:
        try:
            async def runner() -> List[Tuple[Path, List[Dict[str, Any]]]]:
                out_list: List[Tuple[Path, List[Dict[str, Any]]]] = []
                for idx, txt in enumerate(sentences, start=1):
                    mp3_p = work_dir / f"vo_{idx:02d}.mp3"
                    wav_p = work_dir / f"vo_{idx:02d}.wav"
                    ev = await _synth_edge_sentence_async(txt, mp3_p, voice=voice, rate=rate)
                    _run_ffmpeg(["-i", str(mp3_p), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(wav_p)])
                    mp3_p.unlink(missing_ok=True)
                    out_list.append((wav_p, ev))
                return out_list

            res = asyncio.run(runner())
            return voice, res
        except Exception as exc:
            last_err = exc
            print(f"[Audio] edge-tts '{voice}' basarisiz ({exc}), sonraki neural ses deneniyor...")
    raise RuntimeError(f"Tum edge-tts neural sesleri basarisiz oldu: {last_err}")


# ---------------------------------------------------------------------------
# 3. Katman 2: Sicak Japandi Akustik Piyano / Rhodes Muzik Yatagi (Stereo)
# ---------------------------------------------------------------------------
def synthesize_warm_piano_bed(duration_sec: float, sr: int = SR) -> np.ndarray:
    """
    Telifsiz sicak minimalist Japandi Rhodes / akustik piyano akor ilerleyisi:
    Cmaj9 -> Am9 -> Fmaj7 -> G6 (yumusak zarf + stereo chorus + sicak reverb hissi).
    """
    n_samples = int(math.ceil(duration_sec * sr))
    t_total = np.arange(n_samples, dtype=np.float32) / float(sr)
    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    # Akorlar (Hz): Cmaj9, Am9, Fmaj7, G6
    chords = [
        [130.81, 196.00, 246.94, 293.66, 329.63],  # Cmaj9
        [110.00, 164.81, 196.00, 246.94, 261.63],  # Am9
        [87.31,  174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [98.00,  196.00, 246.94, 293.66, 329.63],  # G6
    ]
    bar_sec = 4.0
    n_bars = int(math.ceil(duration_sec / bar_sec))

    for bar in range(n_bars):
        chord = chords[bar % len(chords)]
        start_s = int(bar * bar_sec * sr)
        seg_len = min(int((bar_sec + 1.2) * sr), n_samples - start_s)
        if seg_len <= 0:
            break
        tt = np.arange(seg_len, dtype=np.float32) / float(sr)

        # Yumusak piyano zarfi (nazik atak + sicak uzun sonum)
        env = (1.0 - np.exp(-tt / 0.045)) * np.exp(-tt / 2.65)
        bar_l = np.zeros(seg_len, dtype=np.float32)
        bar_r = np.zeros(seg_len, dtype=np.float32)

        for ni, freq in enumerate(chord):
            # Hafif arpej gecikmesi (insan eli hissi)
            delay = int(ni * 0.055 * sr)
            if delay >= seg_len:
                continue
            dt = tt[: seg_len - delay]
            e_note = env[: seg_len - delay]
            # Rhodes sicak harmonikleri (temel + 2. harmonik + yumusak 3. harmonik)
            tone_l = (
                0.70 * np.sin(2.0 * np.pi * freq * dt)
                + 0.20 * np.sin(2.0 * np.pi * (freq * 2.0) * dt) * np.exp(-dt / 1.1)
                + 0.06 * np.sin(2.0 * np.pi * (freq * 3.0) * dt) * np.exp(-dt / 0.5)
            )
            tone_r = (
                0.70 * np.sin(2.0 * np.pi * (freq * 1.0018) * dt + 0.25)
                + 0.20 * np.sin(2.0 * np.pi * (freq * 2.001) * dt + 0.15) * np.exp(-dt / 1.1)
                + 0.06 * np.sin(2.0 * np.pi * (freq * 3.0) * dt) * np.exp(-dt / 0.5)
            )
            pan = 0.35 + 0.30 * (ni / max(1, len(chord) - 1))
            bar_l[delay:] += tone_l * e_note * (1.0 - pan * 0.45)
            bar_r[delay:] += tone_r * e_note * (0.55 + pan * 0.45)

        left[start_s : start_s + seg_len] += bar_l
        right[start_s : start_s + seg_len] += bar_r

    # Hafif stereo reverb / yankı hissi (iki gecikme hatti)
    for d_ms, gain in [(68, 0.24), (142, 0.15), (235, 0.09)]:
        d_samp = int(d_ms * sr / 1000)
        if d_samp < n_samples:
            left[d_samp:] += right[:-d_samp] * gain
            right[d_samp:] += left[:-d_samp] * gain

    # Yumusak acilis & kapanis fade
    fade_in = min(int(0.8 * sr), n_samples)
    fade_out = min(int(1.4 * sr), n_samples)
    left[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    right[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    left[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    right[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) + 1e-6
    return (stereo / peak) * 0.55


# ---------------------------------------------------------------------------
# 3b. Katman 2b: Karanlik Luks Motorsport Analog Sub-Bass & Minimalist Synth Pulse
# ---------------------------------------------------------------------------
def synthesize_motorsport_synth_bed(duration_sec: float, sr: int = SR) -> np.ndarray:
    """
    TARMAC DIVISION icin telifsiz karanlik luks analog sub-bass + minimalist synth pulse:
    118 BPM (0.508s nabiz) koyu D-minor / F-major / C-major / A-minor pad + sub-bass.
    """
    n_samples = int(math.ceil(duration_sec * sr))
    t = np.arange(n_samples, dtype=np.float32) / float(sr)
    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    # Koyu analog bas & pad akorlari (Dm -> Bb -> F -> A)
    roots = [36.71, 29.14, 43.65, 55.00]  # D1, Bb0/Bb1, F1, A1
    pads = [
        [146.83, 220.00, 261.63, 329.63],  # Dm9
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7
        [130.81, 174.61, 220.00, 261.63],  # F/C
        [110.00, 164.81, 220.00, 261.63],  # Am7
    ]
    bar_sec = 4.0
    beat_sec = 0.5  # 120 BPM net nabiz
    n_bars = int(math.ceil(duration_sec / bar_sec))

    # 8'lik minimalist analog synth pulse zarfi
    pulse_phase = (t % (beat_sec * 0.5)) / (beat_sec * 0.5)
    pulse_env = np.exp(-pulse_phase * 5.2).astype(np.float32)

    for bar in range(n_bars):
        start_s = int(bar * bar_sec * sr)
        end_s = min(n_samples, int((bar + 1) * bar_sec * sr))
        seg = end_s - start_s
        if seg <= 0:
            break
        tt = t[start_s:end_s]
        p_env = pulse_env[start_s:end_s]

        # Derin analog sub-bass (temel + hafif doygun 2. harmonik)
        f_sub = roots[bar % len(roots)]
        sub = (
            0.78 * np.sin(2.0 * np.pi * f_sub * tt)
            + 0.24 * np.sin(2.0 * np.pi * (f_sub * 2.0) * tt)
        ) * (0.55 + 0.45 * p_env)

        # Genis stereo karanlik pad + pulse
        pad_l = np.zeros(seg, dtype=np.float32)
        pad_r = np.zeros(seg, dtype=np.float32)
        for ni, pf in enumerate(pads[bar % len(pads)]):
            detune = 1.003 + ni * 0.0007
            pad_l += 0.22 * np.sin(2.0 * np.pi * pf * tt) * (0.45 + 0.55 * p_env)
            pad_r += 0.22 * np.sin(2.0 * np.pi * (pf * detune) * tt + 0.4) * (0.45 + 0.55 * p_env)

        left[start_s:end_s] += sub * 0.65 + pad_l
        right[start_s:end_s] += sub * 0.65 + pad_r

    # Hafif stereo delay
    d_samp = int(0.185 * sr)
    if d_samp < n_samples:
        left[d_samp:] += right[:-d_samp] * 0.20
        right[d_samp:] += left[:-d_samp] * 0.20

    fade_in = min(int(0.5 * sr), n_samples)
    fade_out = min(int(1.2 * sr), n_samples)
    left[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    right[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    left[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    right[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) + 1e-6
    return (stereo / peak) * 0.58


# ---------------------------------------------------------------------------
# 4. Katman 3: Sahne Gecisi Foley / Soft Air Whoosh + Telemetry Click (Stereo)
# ---------------------------------------------------------------------------
def synthesize_whoosh_sfx(duration_sec: float, transition_times: List[float], sr: int = SR, telemetry_click: bool = False) -> np.ndarray:
    n_samples = int(math.ceil(duration_sec * sr))
    stereo = np.zeros((n_samples, 2), dtype=np.float32)
    rng = np.random.default_rng(42)

    whoosh_len = int(0.30 * sr)
    tt = np.linspace(0.0, 1.0, whoosh_len, dtype=np.float32)
    env = np.maximum(0.0, np.sin(tt * np.pi)) ** 2.2

    for idx, t_mark in enumerate(transition_times):
        center = int(t_mark * sr)
        start = max(0, center - whoosh_len // 2)
        end = min(n_samples, start + whoosh_len)
        seg = end - start
        if seg <= 10:
            continue
        noise = rng.standard_normal(seg).astype(np.float32)
        kernel = np.ones(28, dtype=np.float32) / 28.0
        soft = np.convolve(noise, kernel, mode="same") * env[:seg]
        pan = np.linspace(0.25, 0.75, seg, dtype=np.float32) if idx % 2 == 0 else np.linspace(0.75, 0.25, seg, dtype=np.float32)
        stereo[start:end, 0] += soft * (1.0 - pan) * 0.14
        stereo[start:end, 1] += soft * pan * 0.14

        if telemetry_click:
            c_len = min(int(0.045 * sr), n_samples - center)
            if c_len > 10:
                ct = np.arange(c_len, dtype=np.float32) / float(sr)
                click = np.sin(2.0 * np.pi * 1680.0 * ct) * np.exp(-ct * 75.0) * 0.12
                stereo[center : center + c_len, 0] += click
                stereo[center : center + c_len, 1] += click

    return stereo


# ---------------------------------------------------------------------------
# Ana Hazirlama & Mastering Akisi
# ---------------------------------------------------------------------------
def prepare_campaign_audio(campaign_path: Path) -> Dict[str, Any]:
    cfg = load_voice_config()
    campaign = json.loads(campaign_path.read_text(encoding="utf-8"))
    scenes = campaign.get("scenes") or []
    if len(scenes) != 9:
        raise ValueError(f"Kampanya tam 9 sahne icermeli, bulunan: {len(scenes)}")

    sentences = [str(s["text"]).strip() for s in scenes]
    cid = campaign["campaign_id"]
    wdir = BUILD_DIR / cid
    wdir.mkdir(parents=True, exist_ok=True)
    PUBLIC_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # 1. TEK SES KILIDI ile 9 cumleyi sentezle
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    used_provider = ""
    used_voice = ""
    raw_items: List[Tuple[Path, List[Dict[str, Any]]]] = []

    if gemini_key:
        try:
            voice_name = cfg.get("voice", "Sadaltager")
            model_name = cfg.get("gemini_model", "gemini-2.5-flash-preview-tts")
            tmp_items = []
            for idx, txt in enumerate(sentences, start=1):
                wp = wdir / f"vo_{idx:02d}.wav"
                _synth_gemini_sentence(txt, wp, api_key=gemini_key, voice_name=voice_name, model=model_name)
                tmp_items.append((wp, []))
            raw_items = tmp_items
            used_provider = "gemini-tts"
            used_voice = voice_name
            print(f"[Audio] Tek Ses Kilidi -> provider={used_provider}, voice={used_voice}")
        except Exception as exc:
            print(f"[Audio] Gemini TTS basarisiz ({exc}), tum video edge-tts neural sesle uretilecek...")

    if not raw_items:
        fb = cfg.get("fallback", {})
        voices = fb.get("voices") or ["en-US-AndrewMultilingualNeural", "en-US-BrianNeural"]
        rate = fb.get("rate", "+4%")
        used_voice, raw_items = _synth_edge_all(sentences, wdir, voices=voices, rate=rate)
        used_provider = "edge-tts"
        print(f"[Audio] Tek Ses Kilidi (neural) -> provider={used_provider}, voice={used_voice} (varsayilan hedef: Sadaltager)")

    # 2. Sifir olu hava: her cumlenin bas/son sessizligini kirp + sıkı 0.06s nefes + 9. sahne oncesi 0.45s silence drop
    gap_sec = float(cfg.get("inter_sentence_gap_sec", 0.06))
    cta_drop_sec = float(cfg.get("cta_silence_drop_sec", 0.45))

    trimmed_clips: List[Tuple[np.ndarray, float, List[Dict[str, Any]]]] = []
    for (wp, events) in raw_items:
        arr, _ = _read_wav_float_mono(wp)
        trimmed, lead_cut = _trim_silence(arr, sr=SR)
        trimmed_clips.append((trimmed, lead_cut, events))

    # Sure kontrolu (30 - 45 sn hedefi)
    speech_sum = sum(len(c[0]) / float(SR) for c in trimmed_clips)
    est_total = speech_sum + gap_sec * 7 + cta_drop_sec + 0.55

    min_dur = float(cfg.get("target_duration_sec", {}).get("min", 30.0))
    max_dur = float(cfg.get("target_duration_sec", {}).get("max", 45.0))

    if est_total < min_dur:
        # Cok kisa kalirsa nefes boslugunu nazikce artir (max 0.22s) ve son CTA hold'u uzat
        extra_needed = (min_dur + 0.8) - est_total
        tail_hold = 0.55 + min(1.5, extra_needed * 0.45)
        gap_sec = min(0.24, gap_sec + max(0.0, (extra_needed - (tail_hold - 0.55)) / 7.0))
    else:
        tail_hold = 0.65

    # VO dizilimini ve sahne zaman cizelgesini olustur
    vo_chunks: List[np.ndarray] = []
    timeline_scenes: List[Dict[str, Any]] = []
    transition_times: List[float] = []
    cur_t = 0.0
    cta_drop_window: Tuple[float, float] = (0.0, 0.0)

    for idx, (scene, (clip, lead_cut, raw_ev)) in enumerate(zip(scenes, trimmed_clips)):
        if idx > 0:
            pause = cta_drop_sec if idx == 8 else gap_sec
            if idx == 8:
                cta_drop_window = (cur_t, cur_t + pause)
            vo_chunks.append(np.zeros(int(round(pause * SR)), dtype=np.float32))
            cur_t += pause
            transition_times.append(cur_t)

        clip_dur = len(clip) / float(SR)
        start_t = cur_t
        end_t = cur_t + clip_dur
        if idx == len(scenes) - 1:
            end_t += tail_hold

        # Gercek WordBoundary zamanlamalarini lead_cut'a gore hizala
        words_timed: List[Dict[str, Any]] = []
        if raw_ev:
            for ev in raw_ev:
                ws = max(0.0, ev["start"] - lead_cut)
                we = max(ws + 0.05, ev["end"] - lead_cut)
                if ws < clip_dur:
                    words_timed.append({
                        "word": ev["word"],
                        "start": round(start_t + ws, 4),
                        "end": round(start_t + min(clip_dur, we), 4),
                    })
        if not words_timed:
            words_timed = _proportional_words(scene["text"], clip_dur, offset=start_t)

        timeline_scenes.append({
            "id": scene["id"],
            "kicker": scene["kicker"],
            "headline": scene["headline"],
            "asset": scene["asset"],
            "theme": scene["theme"],
            "motion": scene.get("motion", "zoom_in"),
            "transition": scene.get("transition", "light_leak"),
            "is_cta": bool(scene.get("is_cta", False)),
            "text": scene["text"],
            "start_sec": round(start_t, 4),
            "end_sec": round(end_t, 4),
            "duration_sec": round(end_t - start_t, 4),
            "words": words_timed,
        })

        vo_chunks.append(clip)
        cur_t += clip_dur

    vo_chunks.append(np.zeros(int(round(tail_hold * SR)), dtype=np.float32))
    vo_mono = np.concatenate(vo_chunks)
    total_dur = len(vo_mono) / float(SR)

    # 3. Katman 1 (VO): FFmpeg ile broadcast VO EQ + kompresyon (48 kHz Stereo)
    vo_raw_wav = wdir / "layer1_vo_raw.wav"
    vo_proc_wav = wdir / "layer1_vo_proc.wav"
    _write_wav_stereo_16(np.stack([vo_mono, vo_mono], axis=1), vo_raw_wav, sr=SR)
    _run_ffmpeg([
        "-i", str(vo_raw_wav),
        "-af", "highpass=f=90,equalizer=f=3500:t=q:w=1.2:g=2.5,acompressor=threshold=-18dB:ratio=3:attack=5:release=60",
        "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", str(vo_proc_wav),
    ])

    # 4. Katman 2 (Muzik Yatagi): audio_style secimi (japandi_piano | motorsport_synth) + -16 dB ducking + CTA silence drop
    brand_name = campaign.get("brand", "Vellum Studio")
    audio_style = (campaign.get("audio_style") or "japandi_piano").strip().lower()
    if audio_style == "motorsport_synth":
        music_stereo = synthesize_motorsport_synth_bed(total_dur, sr=SR)
    else:
        music_stereo = synthesize_warm_piano_bed(total_dur, sr=SR)

    # VO zarfina gore yumusak sidechain ducking
    vo_env = np.abs(vo_mono)
    win = int(0.12 * SR)
    vo_smooth = np.convolve(vo_env, np.ones(win, dtype=np.float32) / win, mode="same")
    # -16 dB (~0.158) temel muzik seviyesi, konusma varken daha da nazikce cekilir
    music_gain = np.where(vo_smooth > 0.015, 0.14, 0.24).astype(np.float32)
    # 9. sahne CTA oncesi 0.45s dramatik sessizlik dususu (silence drop)
    if cta_drop_window[1] > cta_drop_window[0]:
        d0 = max(0, int((cta_drop_window[0] - 0.04) * SR))
        d1 = min(len(music_gain), int(cta_drop_window[1] * SR))
        music_gain[d0:d1] = 0.015
    # Yumusak kazanc gecisi
    g_win = int(0.06 * SR)
    music_gain = np.convolve(music_gain, np.ones(g_win, dtype=np.float32) / g_win, mode="same")
    n_min = min(len(music_stereo), len(music_gain))
    music_ducked = music_stereo[:n_min] * music_gain[:n_min, None]
    music_wav = wdir / "layer2_music.wav"
    _write_wav_stereo_16(music_ducked, music_wav, sr=SR)

    # 5. Katman 3 (Foley / Air Whoosh + Motorsport Telemetry Click SFX)
    sfx_stereo = synthesize_whoosh_sfx(
        total_dur, transition_times, sr=SR, telemetry_click=(audio_style == "motorsport_synth")
    )
    sfx_wav = wdir / "layer3_sfx.wav"
    _write_wav_stereo_16(sfx_stereo, sfx_wav, sr=SR)

    # 6. 3 Katmanli Stereo Miks + -14 LUFS Loudnorm -> public/audio/master_mix.mp3
    master_mp3 = PUBLIC_AUDIO_DIR / "master_mix.mp3"
    loudnorm = cfg.get("mastering", {}).get("loudnorm_target", "I=-14:TP=-1.5:LRA=9")
    _run_ffmpeg([
        "-i", str(vo_proc_wav),
        "-i", str(music_wav),
        "-i", str(sfx_wav),
        "-filter_complex",
        f"[0:a][1:a][2:a]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,loudnorm={loudnorm}[aout]",
        "-map", "[aout]",
        "-ac", "2",
        "-ar", str(SR),
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        str(master_mp3),
    ])

    timeline = {
        "campaign_id": cid,
        "brand": brand_name,
        "audio_style": audio_style,
        "title": campaign["title"],
        "promo_code": campaign.get("promo_code", "VELLUM15"),
        "promo_text": campaign.get("promo_text", "15% OFF • CODE: VELLUM15"),
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "total_duration_sec": round(total_dur, 3),
        "total_frames": int(math.ceil(total_dur * 30)),
        "voice_provider": used_provider,
        "voice_name": used_voice,
        "configured_default_voice": cfg.get("voice", "Sadaltager"),
        "single_voice_lock": True,
        "audio_file": "audio/master_mix.mp3",
        "cta_silence_drop_sec": cta_drop_sec,
        "scenes": timeline_scenes,
    }
    timeline_path = PUBLIC_AUDIO_DIR / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"[Audio] 3-Katmanli Stereo Master HAZIR -> {master_mp3.name} "
        f"| {total_dur:.2f} sn | 48kHz Stereo -14 LUFS | ses={used_provider}:{used_voice}"
    )
    return timeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Vellum Studio — Neural TTS & 3-Layer Stereo Mastering")
    parser.add_argument(
        "--campaign",
        default="campaigns/01_where_we_met_map.json",
        help="Kampanya JSON dosya yolu",
    )
    args = parser.parse_args()
    camp_path = Path(args.campaign)
    if not camp_path.is_absolute():
        camp_path = BASE_DIR / camp_path
    prepare_campaign_audio(camp_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
