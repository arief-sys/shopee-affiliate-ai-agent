# Audio Architecture — Phase 3 (Voice Production & Audio Intelligence)

## 1. Arsitektur `VoiceProvider`

```mermaid
flowchart TD
    VP["VoiceProductionAgent"] --> CFG["config/voices.json (Profiles + Pronunciation Glossary)"]
    VP --> Prov["VoiceProvider ABC"]
    Prov --> GTTS["GeminiTTSProvider (gemini-3.8-flash-tts, v1beta)"]
    Prov --> EL["ElevenLabsProvider (REST / Hosted OAuth MCP)"]
    Prov --> VS["VoiceStudioProvider (AGPL-3.0 Out-of-Process HTTP)"]
    Prov --> OFF["OfflineDraftTTSProvider (Non-Production FFmpeg Placeholder)"]
    VP --> Proc["audio/processor.py (FFmpeg 9.1 / FFprobe)"]
    Proc --> Out1["voiceover.wav (24 kHz mono pcm_s16le)"]
    Proc --> Out2["voiceover_metadata.json (verbatim text + segment spans)"]
    Proc --> Out3["audio_quality_report.json (peak, LUFS, silence QA)"]
```

## 2. Kontrak Provider Suara

| Provider | Model / Endpoint | Auth / Prasyarat | Status Lisensi |
|---|---|---|---|
| `GeminiTTSProvider` | `gemini-3.8-flash-tts` via `v1beta` Interactions API (`speech_metadata`, `speech_config`) | `GEMINI_API_KEY` + `google-genai>=3.8.0` | Komersial (per Google ToS) |
| `ElevenLabsProvider` | REST (`ELEVENLABS_API_KEY`) atau Antigravity OAuth MCP `elevenlabs_elevenlabs` (`creative_generate_speech`, `creative_list_voices`, `creative_design_voice`) | API key / OAuth + credits | Komersial (per paket) |
| `VoiceStudioProvider` | HTTP `VOICESTUDIO_BASE_URL/api/tts` | Service lokal terpisah | **AGPL-3.0** + cek lisensi bobot model (mis. CC-BY-NC); diblokir otomatis bila `allow_non_commercial=False` |
| `OfflineDraftTTSProvider` | FFmpeg `9.1` lokal (`aevalsrc` speech-cadence envelope) | Terverifikasi lokal | **Non-produksi** (`offline_draft_not_for_production`) untuk uji mastering & QA |

## 3. Pipeline Audio FFmpeg 9.1

1. **Pronunciation Hints (hanya untuk input TTS):** Kamus di `config/voices.json` (`Shopee -> Sopi`, `ml -> mililiter`, `cm -> sentimeter`, `304 -> tiga nol empat`, dll.) diterapkan saat sintesis saja. Teks asli di `VideoScript` dan `AudioSegment.text` tetap **utuh verbatim**.
2. **Segmentasi & Jeda:** Setiap `SceneScript` disintesis terpisah lalu digabung dengan jeda natural (`0.25s`) via `anullsrc` + `concat`, menghasilkan timestamp akurat `(start_sec, end_sec)` per adegan.
3. **Mastering Chain (`cleanup_and_master_wav`):** `highpass=f=80` → `acompressor=threshold=-18dB:ratio=3:attack=5:release=50` → `loudnorm=I=-16:TP=-1.5:LRA=11` → `24000 Hz`, mono, `pcm_s16le`.
4. **Automated QA (`analyze_audio_quality`):**
   - `ffprobe` → cek keberadaan stream audio, codec, sample rate, channels, durasi.
   - `volumedetect` → cek `peak_dbfs`; gagal jika `>= -0.5 dBFS` (risiko clipping).
   - `ebur128=framelog=quiet` → ukur loudness terintegrasi (`LUFS`).
   - `silencedetect=noise=-45dB:d=1.5` → gagal jika ada keheningan `>= 1.5s`.

## 4. Gerbang Persetujuan & CLI

`Phase3Pipeline` **menolak berjalan** sebelum `SCRIPT_APPROVAL` berstatus `approved`.

```powershell
$env:PYTHONPATH = "src"; python -m shopee_studio voices
$env:PYTHONPATH = "src"; python -m shopee_studio check-audio path\to\voiceover.wav
$env:PYTHONPATH = "src"; python -m shopee_studio run-phase3 <slug> --profile offline_draft_id --mode offline_draft
```
