# Shopee Affiliate AI Studio

Autonomous, resumable, multi-agent content production ecosystem built for **Google Antigravity** to transform authentic product assets (Shopee affiliate URL, photos, raw multi-angle footage, specs, pricing/offers) into persuasive, platform-ready short-form videos for **Shopee Video**, **TikTok**, and **Instagram Reels**.

> **Status:** Phases 1–8 Complete (Foundation, MarketingSkills MIT 53-skill pack, Voice Production + ElevenLabs `eleven_v4` verified, Multi-Angle Footage Director, FFmpeg 9.1 Vertical Editor & HD Photo-to-Motion Slideshow Engine, Phase 6 AI Media Orchestration, Captions/Social/QA Gate, CI Workflow, and real E2E product run `mng-rompi` reaching `EXPORT_READY` with `auto_published: false`).

---

## Core Philosophy

```text
ONE PRODUCT INPUT -> INTELLIGENT RESEARCH -> MARKETING STRATEGY -> SCRIPT ->
VOICE -> MULTI-ANGLE FOOTAGE -> VISUAL PRODUCTION -> EDITING -> CAPTIONS ->
QUALITY CONTROL -> HUMAN APPROVAL -> EXPORT READY (1080x1920 H.264/AAC MP4)
```

- **Authentic footage first:** User-supplied product footage and photos are prioritized over synthetic generation.
- **No fabricated claims:** Zero invented testimonials, ratings, discounts, certifications, or unverified camera angles.
- **Human-in-the-loop safety:** Explicit approval gates before marketing claims, final scripts, synthetic product depictions, paid API spend, final export, and publishing.
- **Explicit model routing:** No silent substitutions. Every unavailable or aliased model is logged explicitly.
- **License hygiene:** AGPL-3.0 tools (`VoiceStudio`, `OpenMontage`) are strictly isolated out-of-process.

---

## Quickstart — Web Studio (`http://localhost:3100`)

```powershell
# Launch with one command (or double-click start_studio.bat)
.\start_studio.ps1

# Or start directly via CLI
$env:PYTHONPATH = "src"; python -m shopee_studio serve --host 127.0.0.1 --port 3100
```

Then open **http://localhost:3100** in your browser to:
- Upload product photos, raw footage, descriptions, specs, and Shopee links (or ingest existing folders from `W:\shopee\products\`).
- Monitor the 16-stage state machine and approve `SCRIPT_APPROVAL`, `STORYBOARD_APPROVAL`, and `FINAL_APPROVAL`.
- Run/resume `MasterOrchestratorAgent` (`Run E2E`) and render HD `1080x1920` photo-to-motion slideshows.
- Preview & download final MP4s, `voiceover.wav`, `captions.ass`, contact sheets, QA scorecards, and platform-specific captions.
- Inspect all 12 agents, 14 providers, `ModelRouter` substitutions, and local AST knowledge graph health.

---

## Quickstart — CLI (Windows PowerShell)

```powershell
# 1. Run environment audit (safe, read-only; never prints secret values)
$env:PYTHONPATH = "src"; python -m shopee_studio audit

# 2. Generate local architectural knowledge graph
$env:PYTHONPATH = "src"; python -m shopee_studio graph

# 3. Inspect all 12 registered agents and their stage ownership
$env:PYTHONPATH = "src"; python -m shopee_studio agents

# 4. Test model routing (logs explicit substitution for candidate aliases)
$env:PYTHONPATH = "src"; python -m shopee_studio route video_generation --preferred "Gemini Omni 2.1 Flash"

# 5. Initialize a new production project state machine
$env:PYTHONPATH = "src"; python -m shopee_studio init-project demo-tumbler --title "Insulated Tumbler 500ml" --url "https://shopee.co.id/..."

# 6. Check project workflow status
$env:PYTHONPATH = "src"; python -m shopee_studio status demo-tumbler

# 7. Inspect all 14 providers (live status & capabilities)
$env:PYTHONPATH = "src"; python -m shopee_studio providers

# 8. Ingest a local product folder & run Phase 2 -> Phase 7 end-to-end
$env:PYTHONPATH = "src"; python -m shopee_studio ingest-folder W:\shopee\products\my-item --run-phase2
$env:PYTHONPATH = "src"; python -m shopee_studio approve my-item --stage SCRIPT_APPROVAL --decision approved
$env:PYTHONPATH = "src"; python -m shopee_studio run-phase3 my-item --profile id_warm_narrator --mode auto
$env:PYTHONPATH = "src"; python -m shopee_studio analyze-footage my-item
$env:PYTHONPATH = "src"; python -m shopee_studio prepare-storyboard my-item
$env:PYTHONPATH = "src"; python -m shopee_studio approve my-item --stage STORYBOARD_APPROVAL --decision approved
$env:PYTHONPATH = "src"; python -m shopee_studio run-phase7 my-item
$env:PYTHONPATH = "src"; python -m shopee_studio approve my-item --stage FINAL_APPROVAL --decision approved
$env:PYTHONPATH = "src"; python -m shopee_studio finalize-export my-item

# 9. Render HD vertical photo-to-motion slideshow from authentic product photos
$env:PYTHONPATH = "src"; python -m shopee_studio render-slideshow my-item --width 1080 --height 1920 --fps 30

# 10. Plan optional synthetic B-roll with fallback & approval gates
$env:PYTHONPATH = "src"; python -m shopee_studio plan-broll my-item --prompt "Misty outdoor trail B-roll" --provider invideo --spend-approved

# 11. Run resumable MasterOrchestratorAgent end-to-end (pauses at every human approval gate)
$env:PYTHONPATH = "src"; python -m shopee_studio run-e2e my-item --folder W:\shopee\products\my-item --with-slideshow

# 12. Run full test suite
$env:PYTHONPATH = "src"; python -m unittest discover -s tests -v
```

---

## Verified E2E Production Showcase (`mng-rompi`)

Local product assets (`products/` and `projects/*/artifacts/` are strictly gitignored) completed the full 16-stage workflow to `EXPORT_READY` (`auto_published: false`):

- **Input:** `MnG Rompi Taslan Waterproof Tebal Hoodie` — 15 authentic `800x800` product photos, 1 Shopee MP4 (`358x640`, `54.0s`), `deskripsi.txt`.
- **Voiceover (live verified):** ElevenLabs OAuth MCP (`eleven_v4`, *Tom*), mastered to `40.72s`, `24 kHz` mono PCM WAV, `-1.5 dBFS` peak, `-16.4 LUFS`, `passed: true`.
- **HD Photo-to-Motion Slideshow:** `1080x1920`, `30.0 FPS`, `H.264`/`AAC`, `40.733s`, `7,555,868` bytes, `15` uncropped photos over dimmed blurred vertical background, `22` burned-in mobile-safe ASS cues, QA `export_ready: true` (`0` critical failures, `0` warnings).
- **Multi-Angle Video Assembly:** `1080x1920`, `30.0 FPS`, `H.264`/`AAC`, `30.0s`, `11,280,493` bytes, `12` diversified scene spans, QA `export_ready: true`.

---

## Documentation Map

### Phase 1 Audit & Planning
- [ENVIRONMENT_AUDIT.md](docs/audit/ENVIRONMENT_AUDIT.md) — OS, hardware, runtimes, env var presence (names only)
- [EXISTING_TOOLS.md](docs/audit/EXISTING_TOOLS.md) — CLI binaries, Python/npm packages, FFmpeg 9.1 capabilities, external repos
- [SKILLS_INVENTORY.md](docs/audit/SKILLS_INVENTORY.md) — Installed plugin, custom, builtin, and planned skills
- [MCP_INVENTORY.md](docs/audit/MCP_INVENTORY.md) — Discovered MCP servers, FlexClip preservation audit, OAuth states
- [MODEL_INVENTORY.md](docs/audit/MODEL_INVENTORY.md) — Verified Gemini API models, candidate resolution, deprecation list
- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) — Master 8-phase roadmap & repository conflict analysis

### Core Architecture & Governance
- [GEMINI.md](GEMINI.md) — Antigravity / Gemini operating rules
- [AGENTS.md](AGENTS.md) — 12 specialized agent contracts
- [ARCHITECTURE.md](ARCHITECTURE.md) — Architecture & 7 Mermaid diagrams
- [SECURITY.md](SECURITY.md) — Credential hygiene, approval gates, license compliance
- [CONTRIBUTING.md](CONTRIBUTING.md) — Development & verification conventions

### Catalogs & Guides
- [TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md) — Architecture Decision Records (ADR-001 to ADR-007)
- [SKILLS_CATALOG.md](docs/SKILLS_CATALOG.md) — Agent-to-skill mapping
- [MCP_CATALOG.md](docs/MCP_CATALOG.md) — MCP topology & transport catalog
- [MODEL_REGISTRY.md](docs/MODEL_REGISTRY.md) — Centralized routing rules (`config/models.json`)
- [PROVIDER_REGISTRY.md](docs/PROVIDER_REGISTRY.md) — Voice, Video/Motion & AI Media providers (`config/providers.json`)
- [WORKFLOW_DOCUMENTATION.md](docs/WORKFLOW_DOCUMENTATION.md) — 16-stage resumable state machine
- [INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md) — Windows setup & manual auth checklist

### Generated Knowledge Graph (`docs/graph/`)
- `GRAPH_REPORT.md` — Extracted vs inferred summary & structural health checks
- `ARCHITECTURE_MAP.mmd` — Module & layer dependency diagram
- `DEPENDENCY_MAP.json` — Queryable JSON graph
- `AGENT_RELATIONSHIPS.mmd` — Agent-to-stage handoff graph
- `MCP_RELATIONSHIPS.mmd` — Agent-to-MCP/provider topology
