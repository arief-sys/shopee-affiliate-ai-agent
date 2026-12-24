# Technical Decisions (ADRs) — Shopee Affiliate AI Studio

## ADR-001: Python 3.14 + Pydantic v2 Core Foundation
- **Context:** Host has `Python 3.14.10`, `pydantic 2.14.4`, `fastapi 0.168.4`, `uvicorn 0.58.0`, and `uv 0.13.15` pre-installed.
- **Decision:** Build core orchestration, schemas, routing, provider contracts, state machine, CLI, and AST knowledge graph builder in Python + Pydantic v2 with zero extra pip installs required for Phase 1.
- **Consequences:** Immediate verification via stdlib `unittest`; clean upgrade path to FastAPI REST server and `google-genai >= 3.8.0` in Phases 2–3.

## ADR-002: Strict Out-of-Process Isolation for AGPL-3.0 Tools
- **Context:** `debpalash/VoiceStudio` and `OpenMontageInc/OpenMontage` are licensed under **AGPL-3.0** (and some VoiceStudio weights carry **CC-BY-NC** restrictions).
- **Decision:** Never vendor or import AGPL-3.0 source code into `src/shopee_studio/`. Interact strictly via isolated HTTP/CLI/subprocess adapters with `isolated_out_of_process = True` enforced in `config/providers.json`.
- **Consequences:** Preserves future commercial licensing flexibility while still allowing optional integration.

## ADR-003: Single Primary Rendering Stack (FFmpeg + HyperFrames)
- **Context:** Multiple video ecosystems were requested (FFmpeg, HyperFrames, OpenMontage, OpenMotion, FlexClip). Running competing pipelines blindly creates drift and maintenance overhead.
- **Decision:** Standardize on **FFmpeg 9.1** (cutting, audio muxing, loudness, contact sheets, final H.264/AAC export, QA) + **HyperFrames** (Apache-2.0 HTML/CSS motion graphics, dynamic captions, overlays). Treat **OpenMotion** and **FlexClip** as optional editable-project targets, and **OpenMontage** as an isolated optional adapter.
- **Consequences:** Deterministic, reproducible 1080x1920 MP4 output with clear responsibility boundaries.

## ADR-004: Authentic-Footage-First Policy & Synthetic Media Tagging
- **Context:** Affiliate marketing requires trust and truthful product representation.
- **Decision:** Prioritize user-supplied product footage/photos. Tag every AI-generated clip/image with `MediaOrigin.SYNTHETIC_AI_MEDIA` and require explicit human approval at `STORYBOARD_APPROVAL`.
- **Consequences:** Prevents misleading product claims and supports platform disclosure compliance.

## ADR-005: Centralized Model Router With Mandatory Substitution Logging
- **Context:** User requested `"Gemini Omni 2.1 Flash"` (unsupported public API ID) and `"Gemini Neon High"` (IDE tier alias), and deprecated models (`gemini-2.5-*`, `gemini-2.0-*`, `gemini-1.5-*`, `lyria-realtime-exp`) must never be used.
- **Decision:** Route all model selections through `ModelRouter` backed by `config/models.json`. Whenever a requested model is deprecated, unsupported, or mapped from an IDE alias, log an explicit `RoutingDecision` with `substituted=True` and `substitution_reason`.
- **Consequences:** Eliminates silent model drift and makes billing/quality changes fully auditable.

## ADR-006: Resumable 16-Stage Checkpointed State Machine
- **Context:** Video production pipelines are slow and may involve paid generation or human review pauses.
- **Decision:** Persist workflow state, versioned artifacts, approvals, and checkpoints under `projects/<slug>/state/` and `projects/<slug>/checkpoints/`. Support skipping already-approved stages unless forced.
- **Consequences:** Zero wasted re-generation; safe pausing and resuming across sessions.

## ADR-007: Preserve Pre-Existing FlexClip MCP Installation
- **Context:** Audit detected `flexclip-video` skill, `mcp_config.json.flexclip-backup`, and 72 discovered tool schemas under `C:\Users\arief\.gemini\antigravity\mcp\flexclip`.
- **Decision:** Do NOT re-run `npx -y @flexclip/mcp@latest install` blindly or overwrite `mcp_config.json`. Preserve existing config and verify live connection via `editor_status` during Phase 6 after user browser login.
- **Consequences:** Zero risk of clobbering unrelated Antigravity MCP server entries.
