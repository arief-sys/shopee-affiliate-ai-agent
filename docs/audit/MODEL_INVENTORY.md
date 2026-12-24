# Model Inventory — Shopee Affiliate AI Studio

> **Audit Date:** 2026-12-24  
> **Evidence Sources:** Antigravity `gemini-api` plugin (`gemini-api-dev`, `gemini-omni-flash-api`, `gemini-api-cli` skills), `gemini-api_gemini-api-docs` MCP search, and `antigravity-guide` skill.

---

## 1. Resolution of User-Supplied Candidate Models

| User Candidate | Classification | Finding | Approved Routing Behavior |
|---|---|---|---|
| `"Gemini Omni 2.1 Flash"` | **Unsupported or unavailable** | Not a valid public Gemini API model identifier in current docs. Official GA Gemini Omni video model is **`gemini-omni-1.2-flash`** (released Nov 5, 2026; `gemini-omni-1.1-flash` auto-routes to `gemini-omni-1.2-flash` effective Dec 3, 2026). | **Never silently substitute.** `ModelRouter` resolves to `gemini-omni-1.2-flash`, sets `substituted=true`, and logs the exact reason. |
| `"Gemini Neon High"` | **Installed and verified** (IDE tier) / Mapped for API | Valid Antigravity IDE reasoning setting (`Gemini 4 Neon (High)`), NOT a literal public REST model ID string. Public Gemini API equivalent is **`gemini-4-neon`** (1M context, paid tier, paired with high thinking level). | Use `Gemini 4 Neon (High)` inside Antigravity agent turns; use `gemini-4-neon` for public Gemini API calls (`gemini-helium` fallback on free tier). Log the mapping explicitly. |

---

## 2. Verified Public Gemini API Models

> **Access Status:** Docs and skills are **Installed and verified**. Runtime API execution **Requires paid API access** (for paid-tier models) and `GEMINI_API_KEY` + `google-genai >= 3.8.0` (**Available but not installed**).

| Model ID | Modality / Specialty | Key Specs & API Notes | Classification |
|---|---|---|---|
| `gemini-4-carbon` | Frontier reasoning, complex strategy, coding | 1M tokens; strongest reasoning | Requires paid API access |
| `gemini-4-neon` | Reasoning & fast end-to-end tasks | 1M tokens; primary Studio strategist/director | Requires paid API access |
| `gemini-helium` | Fast general-purpose & agentic default | 1M tokens; token-efficient free-tier fallback | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-4-hydrogen` | Previous fast general-purpose | Prefer `gemini-helium` for new workloads | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-3.5-flash-lite` | High-throughput utility & batch tasks | 1M tokens; lowest-cost 3.5 | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-3.1-flash-lite` | Ultra-lightweight high-frequency tasks | Cost-efficient | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-3.8-flash-tts` | Expressive TTS, Voice Design/Replication | `24 kHz` WAV default; multi-speaker; Indonesian & English | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-3.8-flash-lite-tts` | Fast, low-cost TTS | High-volume voice drafts | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-transcribe-1` | Speech-to-text (`v1beta`) | 93 languages (incl. Indonesian/English), word timestamps up to 8h, diarization ≤15m | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-nano-banana-3` | Default high-precision image gen/edit | Paid tier only; `1K`–`8K`, alpha transparency, layers, `svg_layering` | Requires paid API access |
| `gemini-nano-banana-2.1` | Efficient image gen/edit | Up to `4K`, conversational edits | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-3-pro-image` | High-quality image gen/edit | `65k`/`32k` tokens | Requires paid API access |
| `gemini-3.1-flash-lite-image` | Fast draft image gen/edit | `65k`/`32k` tokens | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-omni-1.2-flash` | Video gen/edit, I2V, transitions, extensions | `3s`–`15s` (`3s`–`10s` transitions/extensions up to `30s`), up to 6 ref images | Requires paid API access |
| `lyria-4` | Music generation & editing (`v1beta`) | Paid tier only (`$0.10`/song), 48 kHz stereo MP3/WAV, ~45s–5 min | Requires paid API access |
| `lyria-3.5` | Image-to-music (`v1beta`) | Up to ~3 min (`$0.08`/song), 44.1 kHz stereo | Requires paid API access |
| `lyria-3-clip-preview` | 30s music loops/clips (`v1beta`) | `$0.04`/song, 44.1 kHz stereo | Requires paid API access |
| `gemini-decision-2` | Calibrated yes/no, choice, rubric QA (`v1beta`) | `262k` in / `0` out (`$0.10`/1M input tokens), multimodal | Requires paid API access |
| `gemini-embedding-2` | Multimodal embeddings | Text, image, video, audio, docs | Requires authentication (`GEMINI_API_KEY`) |
| `gemini-embedding-001` | Text embeddings | Text-only | Requires authentication (`GEMINI_API_KEY`) |

---

## 3. Deprecated / Prohibited Models (MUST NEVER USE)

| Pattern / ID | Status | Replacement |
|---|---|---|
| `gemini-2.5-*` (incl. `gemini-2.5-flash`, `gemini-2.5-pro`, `gemini-2.5-*-tts`) | Deprecated / Unsupported | `gemini-helium` / `gemini-3.8-flash-tts` |
| `gemini-2.0-*` | Deprecated / Unsupported | `gemini-helium` |
| `gemini-1.5-*` | Deprecated / Unsupported | `gemini-helium` |
| `gemini-4-argon` | Deprecated / Unsupported | `gemini-4-neon` or `gemini-helium` |
| `lyria-realtime-exp` | Shut down (Dec 15, 2026) | `lyria-4` |

`ModelRouter` explicitly flags any request for a deprecated model, rejects silent reuse, substitutes the documented replacement, and appends an entry to the substitution log.
