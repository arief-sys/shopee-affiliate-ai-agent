# Skills Inventory — Shopee Affiliate AI Studio

> **Audit Date:** 2026-12-24  
> **Sources Inspected:** `C:\Users\arief\.gemini\config\plugins\`, `C:\Users\arief\.gemini\config\skills\`, and Antigravity builtin skills registry.

---

## 1. Installed Antigravity Plugins (12 Plugins, 69 Plugin Skills)

| Plugin | Skill Count | Skills | Rules | Status |
|---|---|---|---|---|
| `canva` | 15 | `canva-agent-guide`, `canva-autofill`, `canva-brand-check`, `canva-bulk-create`, `canva-cli`, `canva-create-flyer`, `canva-design-feedback`, `canva-edit-design`, `canva-implement-feedback`, `canva-instagram-post`, `canva-product-ad`, `canva-resize-for-social-media`, `canva-social-media-campaign`, `canva-template-autofill-setup`, `canva-thumbnail-maker` | — | Installed but not verified |
| `chrome-devtools-plugin` | 7 | `a11y-debugging`, `chrome-devtools`, `cookie-debugging`, `debug-optimize-lcp`, `inspect-in-devtools`, `memory-leak-debugging`, `troubleshooting` | — | Installed but not verified |
| `elevenlabs` | 1 | `elevenlabs` | — | Requires authentication (OAuth refresh token `invalid_grant`; reconnect di Plugins Manager) |
| `figma` | 18 | `figma-3d-transforms`, `figma-code-connect`, `figma-code-workflows`, `figma-create-new-file`, `figma-design-to-code`, `figma-generate-design`, `figma-generate-diagram`, `figma-generate-library`, `figma-generative-plugins`, `figma-implement-motion`, `figma-shaders`, `figma-spec`, `figma-swiftui`, `figma-use`, `figma-use-figjam`, `figma-use-motion`, `figma-use-slides`, `figma-weave-workflows` | — | Installed but not verified |
| `gcalendar` | 1 | `gcalendar` | — | Requires authentication (`google` OAuth not connected) |
| `gdocs` | 1 | `gdocs` | — | Installed and verified (connected: `arief.study@gmail.com`) |
| `gdrive` | 1 | `gdrive` | — | Installed and verified (connected: `arief.study@gmail.com`) |
| `gemini-api` | 6 | `gemini-api-cli`, `gemini-api-dev`, `gemini-embeddings-rag`, `gemini-live-api-dev`, `gemini-omni-flash-api`, `genie-4-live-world` | — | Installed and verified (docs MCP active; live API key not set) |
| `google-antigravity-sdk` | 1 | `google-antigravity-sdk` | — | Installed but not verified |
| `graphify` | 0 | *(none)* | `graphify.md` | Installed and verified (`arief-sys/shopee-affiliate-ai-agent` ter-index: `288` nodes, `769` edges, `15` communities) |
| `kling-ai` | 3 | `kling-ai`, `kling-ai-generate-image`, `kling-ai-generate-video` | — | Installed and verified (`who_am_i` sukses, `mcpVersion 1.3.6`; kredit berbayar berlaku) |
| `superpowers` | 15 | `brainstorming`, `diagnosing-superpowers`, `dispatching-parallel-agents`, `executing-plans`, `finishing-a-development-branch`, `receiving-code-review`, `requesting-code-review`, `subagent-driven-development`, `systematic-debugging`, `test-driven-development`, `using-git-worktrees`, `using-superpowers`, `verification-before-completion`, `writing-plans`, `writing-skills` | — | Installed and verified |

---

## 2. Installed Custom User Skills (`C:\Users\arief\.gemini\config\skills\`)

| Skill | Origin / Evidence | Status | Notes |
|---|---|---|---|
| `flexclip-video` | `C:\Users\arief\.gemini\config\skills\flexclip-video\SKILL.md` (`<!-- @flexclip/mcp sha256=716559f4... -->`) | Installed but not verified | Requires live `editor_status` sign-in verification in browser |

---

## 3. Builtin Antigravity Skills (14)

`agy-customizations`, `antigravity-guide`, `automation`, `conversations`, `generative_ui`, `mcp-app-development`, `migrate-agent-settings`, `migrate-workflows`, `plugin`, `run-workflow`, `swarm_monitor`, `swarm_pane`, `theme`, `ui-plugin-navigation`.

All builtin skills are part of the Antigravity runtime (**Installed and verified**).

---

## 4. External Target Skill Repositories (Not Yet Installed)

| Repository | License | Description | Planned Integration | Status |
|---|---|---|---|---|
| `coreyhaines31/marketingskills` | MIT | 53 agent marketing skills (`product-marketing`, `customer-research`, `copywriting`, `copy-editing`, `ad-creative`, `marketing-psychology`, `cro`, `ab-testing`, `analytics`, `offers`, `pricing`, `social`, `video`, `launch`, dll.) | Phase 2 — Vendored di `third_party/marketingskills/skills/` (`.git` nested dihapus, `LICENSE` MIT dipertahankan) | **Installed and verified** |
| `kajisho5/ffmpeg-skill` | MIT | Local FFmpeg tool contract (Python 3.9+ stdlib + FFmpeg 6.1+) for cutting, captioning, reframing, loudness normalization | Phase 4 / 5 — Footage Intelligence & Video Editor | Available but not installed |
| `iart-ai/motion-skills` | MIT | Kinetic typography, explainer, data-viz, and motion design skill packs (`npx skills add iart-ai/motion-skills`) | Phase 5 — Video Editor & Caption Agent | Available but not installed |
| `nexu-io/openmotion` (`openmotion` skill) | Apache-2.0 | Editable motion project & template skill (`npx skills add nexu-io/openmotion --skill openmotion`) | Phase 5 — Video Editor Agent | Available but not installed |
| `heygen-com/hyperframes` | Apache-2.0 | HTML-to-MP4 programmable motion skill (`npx skills add heygen-com/hyperframes`) | Phase 5 — Video Editor Agent | Available but not installed |
