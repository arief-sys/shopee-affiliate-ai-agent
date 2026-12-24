# Shopee Affiliate AI Studio

Autonomous, resumable, multi-agent content production ecosystem built for **Google Antigravity** to transform authentic product assets (Shopee affiliate URL, photos, raw multi-angle footage, specs, pricing/offers) into persuasive, platform-ready short-form videos for **Shopee Video**, **TikTok**, and **Instagram Reels**.

> **Status:** Phase 1 Foundation Complete (Environment Audit, Documentation Suite, 12-Agent Contracts, Model Router, Provider Abstractions, 16-Stage Resumable State Machine, Local AST Knowledge Graph Builder, Unit Tests).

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

## Quickstart (Windows PowerShell)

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

# 7. Run test suite
$env:PYTHONPATH = "src"; python -m unittest discover -s tests -v
```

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
