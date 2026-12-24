# AGENTS.md — 12 Specialized Agent Contracts

Every agent in **Shopee Affiliate AI Studio** has a single, well-defined responsibility, explicit input/output schemas, non-overlapping workflow stage ownership, and defined approval gates. Programmatic definitions live in `src/shopee_studio/agents/registry.py`.

---

## Orchestration & Ownership Matrix

| # | Agent ID | Role | Owned Workflow Stages | Output Schema(s) | Human Gate? |
|---|---|---|---|---|---|
| 1 | `master_orchestrator` | Coordinates delegation, checkpoints, retries, fallbacks, approvals | `INPUT_RECEIVED`, `EXPORT_READY` | `WorkflowState`, `CheckpointRecord` | Final handoff |
| 2 | `product_intelligence` | Analyzes product photos/specs; separates verified facts vs assumptions | `PRODUCT_ANALYSIS` | `ProductIntelligence` | No (verified downstream) |
| 3 | `marketing_research` | Audience research, pain points, objections, 3+ creative angles | `MARKETING_RESEARCH` | `MarketingStrategy` | Claims review |
| 4 | `creative_director` | Visual direction, storytelling structure, pacing, emotional tone | `CREATIVE_BRIEF` | `CreativeBrief` | Brief sign-off |
| 5 | `scriptwriter` | Hooks, scene-by-scene script, voiceover, demo steps, CTA variations | `SCRIPT_GENERATION`, `SCRIPT_APPROVAL` | `VideoScript` | **Yes (`SCRIPT_APPROVAL`)** |
| 6 | `voice_production` | Voice profile selection, narration TTS, audio quality checks | `VOICE_GENERATION` | `VoiceoverMetadata`, `AudioQualityReport` | No (auto QA) |
| 7 | `footage_intelligence` | Scene detection, 16-angle taxonomy, contact sheet, shot selection | `FOOTAGE_ANALYSIS` | `FootageInventory`, `CameraAngleRecord[]`, `SceneBoundary[]`, `BestMoment[]`, `ShotSelectionPlan`, `ContactSheetSpec` | No |
| 8 | `visual_production` | Authentic asset curation, optional AI B-roll, synthetic tagging | `VISUAL_PRODUCTION`, `STORYBOARD_APPROVAL` | `ShotSelectionPlan` (with `MediaOrigin` tags) | **Yes (`STORYBOARD_APPROVAL`)** |
| 9 | `video_editor` | Multi-angle assembly, motion graphics, overlays, narration sync, render | `VIDEO_EDITING`, `RENDERING` | Rendered `MP4` path + edit manifest | No |
| 10 | `caption` | Transcription, word-level dynamic captions, mobile-safe placement | `CAPTION_GENERATION` | `OnScreenCaptionTrack` | No |
| 11 | `social_packaging` | Platform-distinct captions, hashtags, CTAs, disclosures, thumbnails | *(parallel/post-caption bundle before QA)* | `SocialPackagingBundle` | Review in final gate |
| 12 | `quality_assurance` | Automated video/audio/content checks, authenticity & disclosure audit | `QUALITY_CONTROL`, `FINAL_APPROVAL` | `QualityReport` | **Yes (`FINAL_APPROVAL`)** |

---

## Non-Duplication & Handoff Principles

1. **Single stage owner:** Every stage in `WorkflowStage` maps to exactly one agent (enforced by automated tests and `docs/graph/GRAPH_REPORT.md`).
2. **Product facts immutability:** `product_intelligence` outputs `VerifiedFact` items vs explicit assumptions; downstream agents (`marketing_research`, `scriptwriter`, `social_packaging`) MUST NOT promote assumptions into factual claims.
3. **Multi-angle truthfulness:** `footage_intelligence` only indexes camera angles physically present in uploaded footage. If `visual_production` proposes an AI-generated angle, it MUST be labeled `synthetic_ai_media` and approved at `STORYBOARD_APPROVAL`.
4. **Independent QA veto:** `quality_assurance` sets `export_ready = False` whenever any critical check fails (resolution, codec, black frames, corrupt media, audio clipping/silence, unverified claims, missing affiliate disclosure).
5. **No auto-publishing:** `master_orchestrator` stops at `EXPORT_READY` and delivers the verified production package to the human operator.
