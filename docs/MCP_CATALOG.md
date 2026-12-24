# MCP Catalog — Shopee Affiliate AI Studio

| MCP Server | Status | Tool Count | Transport / Endpoint | Auth | Primary Studio Agent(s) |
|---|---|---|---|---|---|
| `gemini-api_gemini-api-docs` | Installed and verified | 2 (eager) | Plugin MCP | None | All agents (live API docs lookup) |
| `flexclip` | Installed but not verified / Requires auth | 72 schemas | Local `@flexclip/mcp` | Browser login (`editor_status`) | `video_editor` (optional editable target) |
| `canva_canva` | Installed but not verified | 38 | Remote plugin MCP | OAuth | `creative_director`, `visual_production`, `social_packaging` |
| `elevenlabs_elevenlabs` | Requires authentication | 275 | Hosted OAuth (`https://api.elevenlabs.io/v1/mcp`) | OAuth reconnect diperlukan (`invalid_grant`) | `voice_production` |
| `figma_figma` | Installed but not verified | 60 | Remote plugin MCP | OAuth | `creative_director` (brand design systems) |
| `kling-ai_kling-ai` | Installed and verified | 19 | Remote plugin MCP (`https://kling.ai/mcp/plugin`) | Native OAuth terverifikasi (`mcpVersion 1.3.6`) + credits | `visual_production` |
| `graphify_graphify` | Installed and verified (unindexed) | Cloud MCP | Remote plugin MCP | OAuth (`arief-s-workspace-d4dc0a`, `needs_github`) | Architecture / dependency intelligence |
| `openmotion` *(planned)* | Available but not installed | TBD | Streamable HTTP MCP | OAuth 2.1 | `video_editor` (Phase 5) |
| `invideo` *(planned)* | Available but not installed | TBD | Remote MCP (`https://mcp.invideo.io/mcp`) | OAuth + paid plan | `video_editor` / `visual_production` (Phase 6) |
| `voicestudio` *(planned)* | Available but not installed | TBD | Local HTTP/WS/CLI/MCP | Local (AGPL-3.0 isolated) | `voice_production` (Phase 3) |
