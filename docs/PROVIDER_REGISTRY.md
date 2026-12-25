# Provider Registry — Human-Readable Mirror of `config/providers.json`

Programmatic source of truth: [`config/providers.json`](../config/providers.json), consumed by `src/shopee_studio/providers/`.

## Voice Providers

| Provider ID | Adapter Class | License | Commercial Safe? | Isolation | Status |
|---|---|---|---|---|---|
| `gemini_tts` | `GeminiTTSProvider` | Proprietary API | Yes (per Google ToS) | API | Requires authentication (`GEMINI_API_KEY`) |
| `elevenlabs` | `ElevenLabsProvider` | Proprietary SaaS | Yes (per plan) | Hosted OAuth MCP | **Installed and verified** (`eleven_v4` synthesis tested) |
| `voicestudio` | `VoiceStudioProvider` | **AGPL-3.0** (+ weights) | Verify each model weight | **Out-of-process HTTP/CLI** | Available but not installed |

## Video & Motion Engines

| Provider ID | Adapter Class | License | Role | Isolation | Status |
|---|---|---|---|---|---|
| `ffmpeg` | `FFmpegEngine` | GPLv3 binary | Primary cut/mux/audio/QA/export engine | Subprocess | **Installed and verified** (`9.1`) |
| `hyperframes` | `HyperFramesEngine` | Apache-2.0 | Primary HTML/CSS motion & dynamic captions | Node CLI (`0.10.69`) | **Installed and verified** |
| `openmotion` | `OpenMotionEngine` | Apache-2.0 | Optional editable motion studio & templates | MCP / CLI | Available but not installed |
| `openmontage` | `OpenMontageEngine` | **AGPL-3.0** | Optional end-to-end pipeline adapter | **Out-of-process subprocess** | Available but not installed |

## AI Media & Cloud Editor Providers

| Provider ID | Adapter Class | License / Type | Auth | Role | Status |
|---|---|---|---|---|---|
| `gemini_omni` | `GeminiOmniProvider` | Proprietary API | `GEMINI_API_KEY` | Optional B-roll / I2V / transitions (`gemini-omni-1.2-flash`) | Requires paid API access |
| `kling_ai` | `KlingAIProvider` | Proprietary SaaS | Native OAuth MCP | Optional B-roll / motion control (credits required) | **Installed and verified** |
| `flexclip` | `FlexClipProvider` | Proprietary SaaS | Local MCP + browser login | Optional editable cloud video project (`editor_status` → `EDITOR_NOT_CONNECTED`) | Installed but not verified |
| `invideo` | `InVideoProvider` | Proprietary SaaS | Remote MCP OAuth (`invideo_invideo`) | Optional script-to-timeline editor (free plan, `0.0` generation credits) | **Installed and verified** |
| `heygen` | `HeyGenProvider` | Proprietary SaaS | REST v3 / Remote MCP | Optional presenter/avatar clips | Available but not installed |
| `wan` | `WanProvider` | Open weights / DashScope | `DASHSCOPE_API_KEY` | Optional T2V/I2V API adapter | Available but not installed |
| `dreamina` | `DreaminaProvider` | Proprietary SaaS | Official OAuth MCP (`dreamina_dreamina`) | Optional B-roll & T2V/I2V (`Seedance 2.6`, `Veo 3.1`, `Wan 3.0`) | **Installed and verified** |
