# MCP Catalog — Shopee Affiliate AI Studio

| MCP Server | Status | Tool Count | Transport / Endpoint | Auth | Primary Studio Agent(s) |
|---|---|---|---|---|---|
| `gemini-api_gemini-api-docs` | Installed and verified | 2 (eager) | Plugin MCP | None | All agents (live API docs lookup) |
| `flexclip` | Installed but not verified | 72 schemas | Local `@flexclip/mcp` | Browser login (`editor_status` → `EDITOR_NOT_CONNECTED`) | `video_editor` (optional editable target) |
| `canva_canva` | Installed but not verified | 38 | Remote plugin MCP | OAuth | `creative_director`, `visual_production`, `social_packaging` |
| `elevenlabs_elevenlabs` | **Installed and verified** | 275 | Hosted OAuth (`https://api.elevenlabs.io/v1/mcp`) | OAuth aktif + live `eleven_v4` synthesis terverifikasi (Free tier 10.000 kredit/bulan) | `voice_production` |
| `figma_figma` | Installed but not verified | 60 | Remote plugin MCP | OAuth | `creative_director` (brand design systems) |
| `kling-ai_kling-ai` | **Installed and verified** | 19 | Remote plugin MCP (`https://kling.ai/mcp/plugin`) | Native OAuth terverifikasi (`who_am_i`, `query_membership_and_credits`) + credits | `visual_production` |
| `dreamina_dreamina` | **Installed and verified** | 18 | Remote plugin MCP (`https://www.dreamina.com/mcp`) | OAuth 2.1 terverifikasi (`list_models`: Seedance 2.6, Veo 3.1, Wan 3.0) | `visual_production` |
| `graphify_graphify` | **Installed and verified** | Cloud MCP | Remote plugin MCP | OAuth (`arief-s-workspace-d4dc0a`, indexed) | Architecture / dependency intelligence |
| `openmotion` *(planned)* | Available but not installed | TBD | Streamable HTTP MCP | OAuth 2.1 | `video_editor` (Phase 5) |
| `invideo_invideo` | **Installed and verified** | Plugin MCP | Remote plugin MCP (`https://mcp.invideo.io/mcp`) | OAuth aktif (`current_user` OK; plan `free`, `0.0` generation credits) | `video_editor` / `visual_production` |
| `voicestudio` *(planned)* | Available but not installed | TBD | Local HTTP/WS/CLI/MCP | Local (AGPL-3.0 isolated) | `voice_production` (Phase 3) |
