# GEMINI.md — Operating Instructions for Shopee Affiliate AI Studio

These instructions govern all AI agents (Antigravity IDE, Gemini 4 Neon, subagents) operating in `W:\shopee`.

## 1. Honesty & Evidence Rules
- **Never fabricate** installation success, MCP connectivity, rendered MP4 outputs, test passes, product testimonials, ratings, discounts, certifications, or camera angles.
- Use the exact 6-tier integration status taxonomy:
  - `Installed and verified`
  - `Installed but not verified`
  - `Available but not installed`
  - `Requires authentication`
  - `Requires paid API access`
  - `Unsupported or unavailable`
- Cite actual command output or verified files before claiming anything works.

## 2. Model Routing Rules
- Always route model selection through `src/shopee_studio/routing/router.py` and `config/models.json`.
- **Never silently substitute** an unavailable or deprecated model. Every substitution must be logged with `substituted=True` and `substitution_reason`.
- Known resolutions:
  - `"Gemini Omni 2.1 Flash"` -> unsupported public ID -> logs substitution to `gemini-omni-1.2-flash`.
  - `"Gemini Neon High"` -> Antigravity IDE tier `Gemini 4 Neon (High)` -> public API ID `gemini-4-neon`.
- **Never use deprecated models:** `gemini-2.5-*`, `gemini-2.0-*`, `gemini-1.5-*`, `gemini-4-argon`, `lyria-realtime-exp`.

## 3. Configuration & Credential Safety
- **Never overwrite** `C:\Users\arief\.gemini\config\mcp_config.json` (FlexClip MCP is already installed; backup exists at `mcp_config.json.flexclip-backup`).
- **Never print, log, or commit** API keys, OAuth tokens, cookies, or `.env` contents.
- Check environment variable *presence only* (boolean), never values.

## 4. Human Approval Gates
Pause and obtain explicit user approval before:
1. Finalizing marketing claims (`MARKETING_RESEARCH` / `CREATIVE_BRIEF`).
2. Approving the final script (`SCRIPT_APPROVAL`).
3. Approving synthetic AI media that depicts the product (`STORYBOARD_APPROVAL`).
4. Spending money on any paid AI generation provider.
5. Final video export (`FINAL_APPROVAL`).
6. Publishing to Shopee Video, TikTok, or Instagram Reels (never auto-publish).

## 5. Authentic Media & License Hygiene
- Prefer user-supplied product footage and photographs over AI-generated media.
- Label all AI-generated visuals as `synthetic_ai_media`.
- **AGPL-3.0 isolation:** `debpalash/VoiceStudio` and `OpenMontageInc/OpenMontage` must remain strictly out-of-process services/CLI adapters. Never vendor AGPL-3.0 code into `src/shopee_studio/`.
- Check underlying model weight licenses (e.g., CC-BY-NC weights in VoiceStudio) before commercial affiliate use.

## 6. Windows PowerShell 5.1 Rules
- Do NOT use `&&` or `||`; use `;` and check `$LASTEXITCODE`.
- Use `npx.cmd` if PowerShell execution policy blocks `npx.ps1`.
- Regenerate the knowledge graph after structural changes:
  ```powershell
  $env:PYTHONPATH = "src"; python -m shopee_studio graph
  ```

## 7. Graphify Knowledge Graph Usage
- When `graphify_graphify` MCP is signed in and indexed, prefer Graphify queries per `C:\Users\arief\.gemini\config\plugins\graphify\rules\graphify.md`.
- Until OAuth sign-in is completed, use the local AST graph builder (`python -m shopee_studio graph`) and inspect `docs/graph/GRAPH_REPORT.md` & `docs/graph/DEPENDENCY_MAP.json`.
- Always distinguish `EXTRACTED` facts from `INFERRED` relationships.
