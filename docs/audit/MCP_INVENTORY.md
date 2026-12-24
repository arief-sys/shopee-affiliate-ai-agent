# MCP Inventory — Shopee Affiliate AI Studio

> **Audit Date:** 2026-12-24  
> **Sources Inspected:** `C:\Users\arief\.gemini\antigravity\mcp\`, `list_plugin_accounts`, and Antigravity session MCP declarations.  
> **Security Note:** `C:\Users\arief\.gemini\config\mcp_config.json` returned `PermissionError` inside the sandbox and was NOT read or modified. No tokens or credentials were exposed.

---

## 1. Discovered Local MCP Server Directories (6)

| MCP Directory | Tool Schema Files | Auth Model | Classification | Notes |
|---|---|---|---|---|
| `gemini-api_gemini-api-docs` | `2` (eager: `gemini_search_docs`, `gemini_get_doc`) | None (docs server) | Installed and verified | Actively queried during Phase 1 audit |
| `flexclip` | `72` (lazy tools exposed in session) | Browser session login (`editor_status`) | Installed but not verified / Requires authentication | **Pre-existing installation detected.** Do NOT overwrite `mcp_config.json` |
| `canva_canva` | `38` (lazy) | OAuth (plugin) | Installed but not verified | Useful for thumbnails, product ads, carousels |
| `elevenlabs_elevenlabs` | `275` (lazy) | Hosted OAuth MCP (`https://api.elevenlabs.io/v1/mcp`) | **Installed and verified** | OAuth terhubung; `creative_list_voices` (ID: *Lia*, *Dian*, *Tom*) & `account_get_usage` terverifikasi (Free tier 10.000 kredit/bulan; uji generasi sempat busy, `0` kredit terpakai) |
| `figma_figma` | `60` (lazy) | OAuth (plugin) | Installed but not verified | Useful for brand design systems & motion templates |
| `kling-ai_kling-ai` | `19` (lazy) | Native Antigravity OAuth (`https://kling.ai/mcp/plugin`) | **Installed and verified** | Probe live `who_am_i` berhasil (`mcpVersion 1.3.6`); model video/image/motion tersedia (kredit berbayar berlaku saat generate) |

---

## 2. Plugin MCP Servers Waiting on Sign-In

Reported directly by `list_plugin_accounts`:

| MCP Server | Plugin | State | Action Required |
|---|---|---|---|
| `graphify_graphify` | `graphify` | **Installed and verified (indexed)** | Workspace `arief-s-workspace-d4dc0a` (Free, owner). Repo `arief-sys/shopee-affiliate-ai-agent` (`a59c205a-bbc2-4def-b39e-9a89ff333730`) ter-index pada commit `af27f9b`: `288` nodes, `769` edges, `15` communities (`ready: true`). |
| `kling-ai_kling-ai` | `kling-ai` | **Installed and verified** | Probe live `who_am_i` sukses (`mcpVersion 1.3.6`); konfirmasi saldo kredit sebelum generate. |

---

## 3. FlexClip MCP Installation Audit (Part 9)

The requested command `npx -y @flexclip/mcp@latest install` was **NOT re-executed** during Phase 1 because read-only inspection proved FlexClip MCP is **already installed and discovered** in Antigravity:

- Skill installed: `C:\Users\arief\.gemini\config\skills\flexclip-video\SKILL.md` (`<!-- @flexclip/mcp sha256=716559f415c6c6788f4d78c0130f909d2fbc440be10599b4b6c8d4091a384501 -->`)
- Backup config exists: `C:\Users\arief\.gemini\config\mcp_config.json.flexclip-backup`
- Active MCP config exists: `C:\Users\arief\.gemini\config\mcp_config.json` (preserved untouched)
- Discovered schemas: `C:\Users\arief\.gemini\antigravity\mcp\flexclip\` (`72` JSON schema files, including `editor_status.json`)
- PowerShell note: `npx.ps1` works under current `RemoteSigned` policy; `npx.cmd` is available as fallback if execution policy is restricted.
- **Verification still pending:** Live `editor_status` call & browser sign-in check in Phase 6 (do NOT claim connected or logged in until verified).

---

## 4. Candidate External MCPs (Not Yet Installed)

| Provider / Project | Endpoint / Transport | Auth | Classification | Role |
|---|---|---|---|---|
| `nexu-io/openmotion` | Streamable HTTP MCP | OAuth 2.1 | Available but not installed | Editable motion graphics & template workflows (Phase 5) |
| `InVideo` | Official Remote MCP (`https://mcp.invideo.io/mcp`) / Marketplace plugin `antigravity-plugins-partners/plugin/invideo` | OAuth + paid plan | Available but not installed | Optional timeline video editing & script-to-video (Phase 6) |
| `HeyGen` | REST API v3 + Remote MCP servers (third-party bridges) | API key / OAuth + paid credits | Available but not installed | Optional avatar / presenter videos (Phase 6) |
| `debpalash/VoiceStudio` | Local HTTP / WebSocket / CLI / MCP | Local (AGPL-3.0) | Available but not installed | Optional offline TTS/ASR, isolated out-of-process (Phase 3) |
| `Dreamina` (ByteDance / CapCut) | Third-party/unofficial CLI & MCP bridges | Account / paid credits | Available but not installed | Lower-priority optional video/image generator (Phase 6) |
| `Alibaba Wan` | DashScope REST API (no official Antigravity MCP verified) | `DASHSCOPE_API_KEY` + paid billing | Available but not installed | Optional T2V/I2V API adapter (Phase 6) |
