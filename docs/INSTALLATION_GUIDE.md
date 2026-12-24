# Installation Guide — Windows 11 / PowerShell 5.1

## 1. Prerequisites Already Verified on This Machine
- **Windows 11** (`AMD64`), PowerShell `5.1` (`RemoteSigned`)
- **Python `3.14.10`** with `pydantic 2.14.4`, `uv 0.13.15`
- **Node.js `v26.14.0`**, `npm 11.21.3`, `npx`
- **Git `2.56.1.windows.1`**
- **FFmpeg `9.1`** + `ffprobe` + `ffplay` (`C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\`)

## 2. Running Phase 1 Foundation (No Extra Installs Needed)
```powershell
cd W:\shopee
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python -m shopee_studio audit
python -m shopee_studio graph
```
Or install in editable mode into a virtual environment if preferred:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
shopee-studio audit
```

## 3. Manual Authentication Steps Before Phases 2–6

1. **Google Gemini API (Phase 2/3/4):**
   - Copy `.env.example` to `.env` (or set `$env:GEMINI_API_KEY` in your user environment).
   - Install SDK when entering Phase 2: `pip install -U google-genai` (`>=3.8.0`).
2. **Antigravity Plugin OAuth Sign-In:**
   - Open **Plugins Manager / Customizations -> Installed -> MCP Servers** and sign in to:
     - `graphify` (`graphify_graphify` MCP — optional cloud/workspace indexing)
     - `kling-ai` (`kling-ai_kling-ai` MCP — optional AI video/image B-roll, paid credits)
   - Verify `elevenlabs` OAuth connection before Phase 3 voice testing.
3. **FlexClip MCP Verification (Already Installed — Do NOT Overwrite):**
   - FlexClip MCP is ALREADY installed (`C:\Users\arief\.gemini\config\skills\flexclip-video`, `mcp_config.json.flexclip-backup`, 72 tool schemas).
   - Do **NOT** re-run `npx -y @flexclip/mcp@latest install` blindly.
   - To verify live connection in Phase 6, run the `editor_status` MCP tool in Antigravity and sign in via the FlexClip browser tab if `logged_in` is `false`.
   - *Note:* If PowerShell ever blocks `npx.ps1`, use `npx.cmd`.

## 4. Planned Optional Installations (Do Not Install Until Needed)
- **Phase 2 (`marketingskills`, MIT):** Clone or add relevant skills from `https://github.com/coreyhaines31/marketingskills.git`.
- **Phase 3 (`VoiceStudio`, AGPL-3.0):** Deploy out-of-process only; verify model weight commercial license first.
- **Phase 5 (`HyperFrames`, Apache-2.0):** `npx hyperframes init` (Node `>=22.19` + FFmpeg ready).
- **Phase 5 (`motion-skills`, MIT):** `npx skills add iart-ai/motion-skills`
- **Phase 5 (`openmotion`, Apache-2.0):** `npx skills add nexu-io/openmotion --skill openmotion`
- **Phase 5 (`ffmpeg-skill`, MIT):** `https://github.com/kajisho5/ffmpeg-skill.git`
- **Optional Local Graphify CLI (Apache-2.0):** `uv tool install graphifyy`
