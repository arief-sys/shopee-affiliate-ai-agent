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
| `elevenlabs_elevenlabs` | `275` (lazy) | Hosted OAuth MCP (`https://api.elevenlabs.io/v1/mcp`) | **Installed and verified** | OAuth terhubung; `creative_list_voices`, `account_get_usage`, dan live sintesis `eleven_v4` terverifikasi (Free tier: `655 / 10.000` kredit terpakai) |
| `figma_figma` | `60` (lazy) | OAuth (plugin) | Installed but not verified | Useful for brand design systems & motion templates |
| `kling-ai_kling-ai` | `19` (lazy) | Native Antigravity OAuth (`https://kling.ai/mcp/plugin`) | **Installed and verified** | Probe live `who_am_i` (`mcpVersion 1.3.6`) & `query_membership_and_credits` berhasil (`66.0` kredit tersedia, tipe `NORMAL`) |
| `dreamina_dreamina` | `18` (lazy) | Official OAuth 2.1 MCP (`https://www.dreamina.com/mcp`) | **Installed and verified** | Probe live `list_models` berhasil (`status: ok`); tersedia Seedance 2.6, Veo 3.1, Wan 3.0, dll. |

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
- **Live probe result (Phase 6):** `editor_status` reached the MCP server and returned `EDITOR_NOT_CONNECTED` (editor opened in default browser but did not connect yet). Classified honestly as **Installed but not verified** until browser tab/permission prompt or dedicated browser window connects.

---

## 4. Candidate External MCPs (Not Yet Installed)

| Provider / Project | Endpoint / Transport | Auth | Classification | Role |
|---|---|---|---|---|
| `nexu-io/openmotion` | Streamable HTTP MCP | OAuth 2.1 | Available but not installed | Editable motion graphics & template workflows (Phase 5) |
| `invideo` | Official Remote MCP (`https://mcp.invideo.io/mcp`) / plugin `antigravity-plugins-partners/plugin/invideo` | OAuth aktif | **Installed and verified** | Probe `current_user` sukses (plan `free`, `credits_remaining: 0.0`, `generation_included: false`; timeline editing tersedia) |
| `HeyGen` | REST API v3 + Remote MCP servers (third-party bridges) | API key / OAuth + paid credits | Available but not installed | Optional avatar / presenter videos (Phase 6) |
| `debpalash/VoiceStudio` | Local HTTP / WebSocket / CLI / MCP | Local (AGPL-3.0) | Available but not installed | Optional offline TTS/ASR, isolated out-of-process (Phase 3) |
| `Dreamina` (ByteDance / CapCut) | Official remote MCP (`https://www.dreamina.com/mcp`) | OAuth 2.1 + credits | **Installed and verified** | Optional T2V/I2V B-roll (`Seedance 2.6`, `Veo 3.1`, `Wan 3.0`) |
| `Alibaba Wan` | DashScope REST API (no official Antigravity MCP verified) | `DASHSCOPE_API_KEY` + paid billing | Available but not installed | Optional T2V/I2V API adapter (Phase 6) |
