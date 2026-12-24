# Master Implementation Plan — Shopee Affiliate AI Studio

> **Version:** 1.0.0 (Phases 1–8 Implemented)  
> **Date:** 2026-12-24  
> **Workspace:** `W:\shopee`

---

## 1. Strategic Objective

Build **Shopee Affiliate AI Studio**, a modular, resumable, multi-agent content production system inside Google Antigravity that converts authentic product inputs (Shopee URL, product photos, raw multi-angle footage, specs, pricing/offers) into verified, persuasive, platform-ready short-form videos for **Shopee Video**, **TikTok**, and **Instagram Reels**.

Core principle: **Authentic product footage first**, synthetic AI media only for supporting B-roll/transitions (explicitly labeled), human approval gates before claims, scripts, synthetic product depictions, paid spend, and publishing.

---

## 2. External Repository Evaluation & Conflict Analysis

| Repository | License | Stack / Runtime | Assigned Role | Isolation / Risk Policy | Status |
|---|---|---|---|---|---|
| `coreyhaines31/marketingskills` | MIT | 53 Markdown `SKILL.md` files | Marketing strategy, copywriting, CRO, positioning, A/B testing | Clean permissive license; vendored in `third_party/marketingskills/` | **Installed and verified** |
| `debpalash/VoiceStudio` | **AGPL-3.0** (weights may be CC-BY-NC) | Python + TS/Electron; HTTP/WS/CLI/MCP | Optional local offline TTS/ASR | **Strict out-of-process HTTP/CLI isolation**; verify model weight license before commercial use | Available but not installed |
| `heygen-com/hyperframes` | Apache-2.0 | Node.js `>=22.19` + FFmpeg | Primary HTML-based video composition, overlays, dynamic captions | Permissive; Node `v26.14.0` + FFmpeg `9.1` already installed | Available but not installed |
| `OpenMontageInc/OpenMontage` | **AGPL-3.0** | Python `>=3.10` + Node.js + Remotion + FFmpeg | Optional reference / end-to-end pipeline adapter | **Strict out-of-process isolation**; do NOT merge code into MIT/proprietary core | Available but not installed |
| `FFmpeg/FFmpeg` | GPLv3 (binary) | Native static binary (`9.1`) | Primary media processing, cutting, encoding, audio QA, contact sheets | Invoked as subprocess (`ffmpeg` / `ffprobe`) | **Installed and verified** |
| `kajisho5/ffmpeg-skill` | MIT | Python `>=3.9` stdlib + FFmpeg `>=6.1` | Deterministic FFmpeg editing skill contract | Permissive; complements local FFmpeg engine | Available but not installed |
| `nexu-io/openmotion` | Apache-2.0 | TS/JS/Python; Streamable HTTP MCP (OAuth 2.1) | Editable motion projects & template studio | Permissive; optional cloud/local motion layer | Available but not installed |
| `iart-ai/motion-skills` | MIT | Agent skill packs | Creative knowledge for kinetic typography, e-commerce motion | Permissive; enhances HyperFrames/OpenMotion output | Available but not installed |
| `Graphify-Labs/graphify` | Apache-2.0 | Python `>=3.10` CLI (`graphifyy`) | Architectural knowledge graph & impact analysis | Local Python AST builder (`shopee_studio graph`) + cloud MCP indexed | **Installed and verified** (cloud MCP + local AST) |

**Conflict avoidance rule:** Do NOT run multiple competing renderers simultaneously for the same task. Default render path is **FFmpeg** (media prep, audio mux, cutting, final H.264/AAC export & QA) + **HyperFrames** (HTML/CSS motion graphics, kinetic captions, overlays). OpenMotion and FlexClip are optional editable-project targets; OpenMontage is isolated as an optional workflow adapter.

---

## 3. 8-Phase Implementation Roadmap

### Phase 1 — Audit, Architecture, Knowledge Graph & Foundation *(Complete)*
- **Deliverables:**
  - Git repo initialized (`main`), `.gitignore`, `.env.example`, `pyproject.toml`.
  - 6 Audit & Plan docs (`ENVIRONMENT_AUDIT.md`, `EXISTING_TOOLS.md`, `SKILLS_INVENTORY.md`, `MCP_INVENTORY.md`, `MODEL_INVENTORY.md`, `IMPLEMENTATION_PLAN.md`).
  - Full project documentation suite (`README.md`, `GEMINI.md`, `AGENTS.md`, `ARCHITECTURE.md`, `SECURITY.md`, `CONTRIBUTING.md`, `docs/*` catalogs & ADRs).
  - Core Python 3.14 + Pydantic v2 foundation (`config/`, `src/shopee_studio/`): schemas, 12-agent contracts, `ModelRouter` with explicit substitution logging, provider abstractions, 16-stage resumable workflow engine, read-only environment auditor, local AST Knowledge Graph builder, CLI.
  - Comprehensive `unittest` suite passing 100%.
- **Exit Criteria:** All tests pass, `shopee_studio graph` generates all 5 artifacts in `docs/graph/` with 0 duplicate stage owners, `shopee_studio audit` verifies local tools cleanly with zero secret leakage.

### Phase 2 — Product Intelligence, Marketing Research, Creative Director & Scriptwriter *(Complete)*
- **Prerequisites:** `GEMINI_API_KEY` configured; `pip install -U google-genai`; install selected skills from `coreyhaines31/marketingskills`.
- **Deliverables:** URL/spec ingestion, image analysis separating verified facts vs assumptions, 3+ differentiated marketing angles, creative brief generator, hook/scene/CTA script generator, script approval checkpoint UI/CLI.
- **Exit Criteria:** Given a real Shopee product + photos, produces validated `product_intelligence.json`, `marketing_strategy.json`, `creative_brief.json`, and `video_script.json` with zero fabricated claims.

### Phase 3 — Voice Production & Audio Intelligence *(Complete — ElevenLabs `eleven_v4` MCP Verified)*
- **Prerequisites:** `GEMINI_API_KEY` (for `gemini-3.8-flash-tts`), optional ElevenLabs OAuth sign-in, optional isolated VoiceStudio service.
- **Deliverables:** Live `GeminiTTSProvider`, `ElevenLabsProvider`, optional `VoiceStudioProvider` adapter; Indonesian & English voice profiles; `voiceover.wav`, `voiceover_metadata.json`, `audio_quality_report.json` with clipping/silence/loudness checks.
- **Exit Criteria:** Generates verified 24 kHz/48 kHz WAV narration synced to approved script segments.

### Phase 4 — Footage Intelligence & Multi-Angle Director *(Complete)*
- **Prerequisites:** `kajisho5/ffmpeg-skill` evaluation/install; `GEMINI_API_KEY` or local frame heuristics.
- **Deliverables:** Scene boundary detection, FFmpeg contact sheet builder, 16-angle camera taxonomy classifier, intelligent shot selector honoring narration rhythm (0.5–1s impact, 1–2s detail, 2–3s showcase, 3–5s demo, 5–7s explainer), output of `FOOTAGE_INVENTORY.JSON`, `CAMERA_ANGLES.JSON`, `SCENE_DETECTION.JSON`, `BEST_MOMENTS.JSON`, `SHOT_SELECTION.JSON`, `CONTACT_SHEET.JPG`.
- **Exit Criteria:** Multi-angle raw clips are indexed and mapped to script beats without fabricating non-existent angles.

### Phase 5 — Video & Motion Production Engine *(Complete — FFmpeg 9.1 + HD Photo Slideshow + HyperFrames Scaffold)*
- **Prerequisites:** Install `heygen-com/hyperframes` (Node `>=22.19`) and `iart-ai/motion-skills`; optional `nexu-io/openmotion` skill/MCP; optional isolated `OpenMontage`.
- **Deliverables:** FFmpeg cut/assembly/loudness pipeline, HyperFrames HTML composition templates (1080x1920 vertical, 30 FPS), motion graphics overlays, transitions, match cuts, storyboard approval gate.
- **Exit Criteria:** Renders a real, verified 1080x1920 H.264/AAC MP4 from real product footage + narration.

### Phase 6 — Optional AI Media Providers & FlexClip Verification *(Complete — Dreamina & Kling AI MCP Verified; FlexClip `EDITOR_NOT_CONNECTED`)*
- **Verified status:**
  - `dreamina_dreamina` MCP: **Installed and verified** (`list_models` confirmed Seedance 2.6, Veo 3.1, Wan 3.0).
  - `kling-ai_kling-ai` MCP: **Installed and verified** (`who_am_i` & `query_membership_and_credits` succeeded; paid credits apply).
  - `elevenlabs_elevenlabs` MCP: **Installed and verified** (`creative_list_voices`, `account_get_usage`, and live `eleven_v4` synthesis verified).
  - `flexclip` MCP: **Installed but not verified** (live `editor_status` returned `EDITOR_NOT_CONNECTED`; waiting on user browser tab/login).
  - `invideo`, `heygen`, `wan`: Available but not installed; `gemini_omni`: Requires paid API access.
- **Deliverables:** `MediaProviderOrchestrator` with fallback logging, mandatory spend-approval & `STORYBOARD_APPROVAL` gates, `synthetic_ai_media` labeling, `generation_metadata.json` persistence, and `providers` / `plan-broll` CLI commands.

### Phase 7 — Caption Intelligence, Social Packaging & Automated QA *(Complete)*
- **Prerequisites:** `gemini-transcribe-1` (or local fallback) + FFmpeg `libass` / HyperFrames caption renderer.
- **Deliverables:** Word-level dynamic on-screen captions in mobile-safe zones, platform-distinct copy for Shopee Video / TikTok / Instagram Reels (with affiliate disclosure), full automated video/audio/content QA gate enforcing `export_ready=False` on any critical failure.
- **Exit Criteria:** Complete production package generated, verified by automated QA, ready for human final approval.

### Phase 8 — Optimization, E2E Demonstration & GitHub Portfolio *(Complete)*
- **Deliverables:** Real E2E production run on `mng-rompi` (`EXPORT_READY`, `auto_published: false`) including live ElevenLabs `eleven_v4` narration and HD `1080x1920` photo-to-motion slideshow, GitHub Actions CI workflow (`.github/workflows/ci.yml`), synced docs & local AST knowledge graph.
