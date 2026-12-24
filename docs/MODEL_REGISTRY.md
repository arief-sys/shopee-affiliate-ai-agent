# Model Registry — Human-Readable Mirror of `config/models.json`

Programmatic source of truth: [`config/models.json`](../config/models.json), consumed by `src/shopee_studio/routing/router.py`.

## Task-Profile Routing Table

| Task Profile | Primary Model | Fallback Chain | Context / Cost Notes |
|---|---|---|---|
| `reasoning` | `gemini-4-neon` | `gemini-4-carbon`, `gemini-helium` | Complex planning & strategy (1M context) |
| `marketing_strategy` | `gemini-4-neon` | `gemini-4-carbon`, `gemini-helium` | Audience psychology, angles, positioning |
| `scriptwriting` | `gemini-4-neon` | `gemini-helium`, `gemini-3.5-flash-lite` | Hooks, scene scripts, CTAs |
| `fast_utility` | `gemini-3.5-flash-lite` | `gemini-3.1-flash-lite`, `gemini-helium` | Repetitive formatting & batch metadata |
| `multimodal_analysis` | `gemini-4-neon` | `gemini-helium`, `gemini-4-hydrogen` | Product photo & raw footage angle analysis |
| `tts` | `gemini-3.8-flash-tts` | `gemini-3.8-flash-lite-tts` | Indonesian/English narration, `24 kHz` WAV |
| `transcription` | `gemini-transcribe-1` | `gemini-4-neon` | `v1beta`, word timestamps, 93 languages |
| `image_generation` | `gemini-nano-banana-3` | `gemini-nano-banana-2.1`, `gemini-3.1-flash-lite-image` | Product B-roll/stills, paid tier for NB3 |
| `video_generation` | `gemini-omni-1.2-flash` | *(none on Gemini; fallback to Kling/authentic footage)* | `3s`–`15s`, up to 6 ref images |
| `music_generation` | `lyria-4` | `lyria-3.5`, `lyria-3-clip-preview` | `v1beta`, 48 kHz stereo |
| `quality_decision` | `gemini-decision-2` | `gemini-helium` | `v1beta`, calibrated yes/no/score checks |

## Explicit Alias & Substitution Rules
- `"Gemini Omni 2.1 Flash"` -> **Unsupported public ID** -> routed to `gemini-omni-1.2-flash` (`substituted=True`, logged).
- `"Gemini Neon High"` -> **Antigravity IDE tier alias** (`Gemini 4 Neon (High)`) -> routed to `gemini-4-neon` (`substituted=True`, logged).
- `gemini-2.5-*`, `gemini-2.0-*`, `gemini-1.5-*`, `gemini-4-argon` -> **Deprecated** -> routed to `gemini-helium` (or `gemini-3.8-flash-tts` for TTS) with warning log.
- `lyria-realtime-exp` -> **Retired** -> routed to `lyria-4` with warning log.
