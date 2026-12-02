# Vellum Studio Video Engine (Remotion 4 + 3-Layer Stereo Mastering + GitHub Actions)

**Vellum Studio** için TikTok, Instagram Reels, YouTube Shorts ve Pinterest Video Pin formatında (`1080×1920`, `30 fps`, H.264 + 48 kHz Stereo AAC `-14 LUFS`) ajans kalitesinde dikey reklam videoları üreten açık kaynaklı render motoru.

## Mimari (4 Sütun)
1. **Fotogerçekçi Galeri Varlıkları (`public/assets/`):** 10 adet Vellum Studio yaşam alanı & çerçeve mockup'ı + yerel `Cormorant Garamond` ve `Montserrat` fontları.
2. **Neural Ses + 1:1 WordBoundary + 3 Katmanlı Stereo Master (`scripts/prepare_audio.py`):**
   - Varsayılan ses: `voice-config.json` → Google Gemini TTS **`Sadaltager`** (`GEMINI_API_KEY` ortam değişkeni / GitHub Secret tanımlıysa).
   - Yedek: Tek ses kilitli **`edge-tts`** neural ses (`en-US-AndrewMultilingualNeural` / `en-US-BrianNeural`, gerçek milisaniye `WordBoundary` senkronu).
   - 3 Katmanlı Stereo Miks (`48 kHz Stereo`, `-14 LUFS`): VO EQ/Kompresyon + Telifsiz Japandi Akustik Piyano/Rhodes (`Cmaj9–Am9–Fmaj7–G6`, `-16 dB` ducking + 9. sahne CTA öncesi `0.45 sn` silence drop) + sahne geçişi low-pass air whoosh foley.
3. **Remotion 4 Sinematik Motor (`src/`):**
   - 9:16 güvenli alan uyumlu: Başlık kartı `Y: 300–430 px`, görsel sahne `Y: 450–1060 px`, taban çizgisi kilitli parlayan karaoke serif altyazı `Y: 1100–1240 px`.
   - Sub-pixel Ken Burns/dolly hareketi, whip-pan / light-leak geçişleri, ince `%3` film gren dokusu ve sıcak Japandi vinyet.
4. **GitHub Actions Bulut Render (`.github/workflows/render-video.yml`):**
   - GitHub **Actions** sekmesinden kampanya seçip tek tıkla bulutta render alın ve `video_1080x1920.mp4` dosyasını Artifact olarak indirin.

## Yerel Çalıştırma
```bash
pip install -r requirements.txt
npm install

# 1. Seslendirme & 3 katmanli stereo mastering
python scripts/prepare_audio.py --campaign campaigns/01_where_we_met_map.json

# 2. 1080x1920 MP4 render
npm run render
```

> **Güvenlik Notu:** Hiçbir API anahtarı koda yazılmaz. Gemini TTS `Sadaltager` için GitHub Repo → **Settings → Secrets and variables → Actions** altına `GEMINI_API_KEY` eklemeniz yeterlidir.
