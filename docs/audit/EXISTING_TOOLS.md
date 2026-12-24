# Existing Tools & Packages Inventory

> **Audit Date:** 2026-12-24  
> **Scope:** CLI binaries, Python packages, global npm packages, and FFmpeg build capabilities verified on host.

---

## 1. System CLI Tools

| Tool | Location / Version | Classification | Notes |
|---|---|---|---|
| `node` | `C:\Program Files\nodejs\node.exe` (`v26.14.0`) | Installed and verified | Meets HyperFrames (`>=22.19`) and OpenMontage requirements |
| `npm` | `C:\Program Files\nodejs\npm.ps1` (`11.21.3`) | Installed and verified | Default Node package manager |
| `npx` | `C:\Program Files\nodejs\npx.ps1` | Installed and verified | Use `npx.cmd` if `.ps1` policy blocks execution |
| `python` | `C:\Users\arief\AppData\Local\Programs\Python\Python314\python.exe` (`3.14.10`) | Installed and verified | Primary Studio runtime |
| `python3` | `C:\Users\arief\AppData\Local\Microsoft\WindowsApps\python3.exe` | Installed but not verified | Windows Store shim; prefer `python` |
| `py` | `C:\Users\arief\AppData\Local\Programs\Python\Launcher\py.exe` | Installed and verified | Python launcher |
| `pip` | `C:\Users\arief\AppData\Local\Programs\Python\Python314\Scripts\pip.exe` (`26.2.2`) | Installed and verified | Python package installer |
| `uv` | `C:\Users\arief\.local\bin\uv.exe` (`0.13.15`) | Installed and verified | Fast Python tool/venv manager (ideal for `uv tool install graphifyy`) |
| `git` | `C:\Program Files\Git\cmd\git.exe` (`2.56.1.windows.1`) | Installed and verified | Version control |
| `ffmpeg` | `C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe` (`9.1`) | Installed and verified | GPLv3 static build (`www.gyan.dev`) |
| `ffprobe` | `C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe` (`9.1`) | Installed and verified | Media stream inspection & QA |
| `ffplay` | `C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffplay.exe` | Installed and verified | Local media preview |
| `code` | `C:\Users\arief\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd` | Installed and verified | Editor CLI |
| `agy` | Resolved to `code.cmd` (note `Get-Command` hit an Access Denied entry before returning) | Installed but not verified | Verify standalone `agy` CLI path if needed |
| `pnpm` | Not on PATH | Available but not installed | Not required for Phase 1 |
| `yarn` | Not on PATH | Available but not installed | Not required for Phase 1 |
| `magick` | Not on PATH | Available but not installed | ImageMagick optional; FFmpeg/Pillow can cover contact sheets |
| `gh` | Not on PATH | Available but not installed | GitHub CLI optional for PR/release automation |
| `graphify` | Not on PATH | Available but not installed | Local CLI available via `uv tool install graphifyy` |
| `gemini-api` | Not on PATH | Available but not installed | Optional shell CLI from `google-gemini/gemini-api-cli` |

---

## 2. Python Packages (`pip list`)

| Package | Version | Classification | Notes |
|---|---|---|---|
| `pydantic` | `2.14.4` | Installed and verified | Core schema & contract engine for Phase 1 |
| `pydantic_core` | `2.50.5` | Installed and verified | Pydantic runtime |
| `fastapi` | `0.168.4` | Installed and verified | Available for future Studio API layer |
| `uvicorn` | `0.58.0` | Installed and verified | ASGI server for future API layer |
| `starlette` | `1.11.2` | Installed and verified | FastAPI dependency |
| `anyio` | `4.16.0` | Installed and verified | Async runtime |
| `click` | `8.5.1` | Installed and verified | CLI helper |
| `cryptography` | `51.0.1` | Installed and verified | Security utilities |
| `h11` | `0.16.0` | Installed and verified | HTTP parser |
| `idna` | `3.22` | Installed and verified | URL handling |
| `opentelemetry-api` | `1.46.2` | Installed and verified | Observability hook |
| `annotated-doc` | `0.0.7` | Installed and verified | FastAPI dep |
| `annotated-types` | `0.8.0` | Installed and verified | Pydantic dep |
| `cffi` / `pycparser` | `2.1.1` / `3.12` | Installed and verified | Native bindings |
| `typing_extensions` / `typing-inspection` | `4.16.0` / `0.4.5` | Installed and verified | Typing support |
| `google-genai` | `3.12.0` | **Installed and verified** | Official Google GenAI SDK (`from google import genai` OK; `GEMINI_API_KEY` masih perlu diisi di `W:\shopee\.env`) |
| `python-dotenv` | `1.2.4` | **Installed and verified** | Safe local `.env` loader (`src/shopee_studio/env.py`) |
| `pytest` | Not installed | Available but not installed | Phase 1 tests use stdlib `unittest` |

---

## 3. Global npm Packages (`npm list -g --depth=0`)

| Package | Version | Classification | Notes |
|---|---|---|---|
| `@google/gemini-cli` | `0.74.1` | Installed and verified | Note: `gemini-api-cli` skill marks `@google/gemini-cli` as distinct from stateless `gemini-api` |
| `@experiential-labs/exp-code` | `0.1.15` | Installed and verified | Existing global tool; unrelated to Shopee Studio |

---

## 4. FFmpeg 9.1 Verified Build Capabilities

**Encoders verified via `ffmpeg -encoders`:**
- `libx264` (CPU H.264 — **default export encoder**)
- `libx264rgb`
- `h264_amf` (compiled in; runtime hardware probe required before use)
- `h264_nvenc` (compiled in; `nvidia-smi` missing, do not assume available)
- `h264_qsv` (compiled in; runtime hardware probe required before use)
- `aac` (default export audio encoder)
- `aac_mf` (MediaFoundation AAC)
- `libmp3lame` (MP3)

**Notable configure flags verified:** `--enable-gpl --enable-version3 --enable-static --enable-libass --enable-libfreetype --enable-libharfbuzz --enable-libfribidi --enable-libvidstab --enable-libvmaf --enable-libzimg --enable-libwebp --enable-libx264 --enable-libx265 --enable-libvpx --enable-libaom --enable-libopus --enable-librubberband --enable-fontconfig`.

This confirms FFmpeg 9.1 can handle H.264/AAC 1080x1920 encoding, ASS/SRT burned-in captions (`libass` + `libharfbuzz` + `libfreetype`), stabilization (`libvidstab`), quality scoring (`libvmaf`), and tempo/pitch-preserving audio stretching (`librubberband`).

---

## 5. Evaluated External Repositories (Not Yet Installed)

| Repository | License | Stack / Runtime | Classification | Planned Phase |
|---|---|---|---|---|
| `coreyhaines31/marketingskills` | MIT | Markdown `SKILL.md` library (53 skills) | **Installed and verified** | Phase 2 (`third_party/marketingskills/`) |
| `debpalash/VoiceStudio` | **AGPL-3.0** (model weights may be CC-BY-NC) | Python + TypeScript/Electron; HTTP/WS/CLI/MCP; GPU recommended for heavy workloads | Installed but not verified (offline) | Phase 3 (isolated out-of-process) |
| `heygen-com/hyperframes` | Apache-2.0 | Node.js `>=22.19` + FFmpeg; HTML-to-MP4 (`hyperframes 0.10.69` global CLI) | **Installed and verified** | Phase 5 (primary HTML/motion renderer) |
| `OpenMontageInc/OpenMontage` | **AGPL-3.0** | Python `>=3.10` + Node.js + Remotion + FFmpeg | Available but not installed | Phase 5 (isolated out-of-process optional adapter) |
| `kajisho5/ffmpeg-skill` | MIT | Python `>=3.9` stdlib + FFmpeg `>=6.1` | **Installed and verified** | Phase 4 / 5 (`third_party/ffmpeg-skill/`) |
| `nexu-io/openmotion` | Apache-2.0 | TS/JS/Python; Streamable HTTP MCP (OAuth 2.1) | Available but not installed | Phase 5 |
| `iart-ai/motion-skills` | MIT | Agent skills (`third_party/motion-skills/`) | **Installed and verified** | Phase 5 |
| `Graphify-Labs/graphify` | Apache-2.0 | Python `>=3.10` CLI (`uv tool install graphifyy`) | **Installed and verified** (cloud MCP + local AST) | Phase 1–8 |
