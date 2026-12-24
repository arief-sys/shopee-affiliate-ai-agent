# Environment Audit — Shopee Affiliate AI Studio

> **Audit Date:** 2026-12-24  
> **Workspace:** `W:\shopee`  
> **Audit Method:** Non-destructive, read-only local CLI, directory, and Antigravity plugin/MCP inspection.  
> **Credential Safety:** Environment variable *names* only were inspected. No secret values or raw `mcp_config.json` tokens were read or recorded.

## Classification Taxonomy

All components across Phase 1 audit documents use one of six exact statuses:

1. **Installed and verified**
2. **Installed but not verified**
3. **Available but not installed**
4. **Requires authentication**
5. **Requires paid API access**
6. **Unsupported or unavailable**

---

## 1. Workspace & Repository State

| Item | Observed Value | Status |
|---|---|---|
| Workspace Path | `W:\shopee` | Installed and verified |
| Initial Contents | Empty directory prior to Phase 1 scaffolding | Installed and verified |
| Git Repository (pre-Phase 1) | `NO_GIT_REPO` (initialized to `main` during Phase 1 Step 1) | Installed and verified |

---

## 2. Operating System & Shell

| Component | Observed Value | Notes |
|---|---|---|
| OS | Windows 11 (`Windows-11-10.0.26300-SP0`, `Microsoft Windows NT 10.0.26300.0`, `AMD64`) | Target local workstation |
| Shell | Windows PowerShell `5.1.26100.10248` | Does NOT support `&&` / `||` chaining; use `;` and check `$LASTEXITCODE` |
| PowerShell ExecutionPolicy | `RemoteSigned` | Local scripts run; remote scripts require signing. Note `npx.cmd` fallback if strict policy blocks `npx.ps1`. |

---

## 3. Hardware & Storage

| Resource | Observed Value | Notes |
|---|---|---|
| Logical CPU Cores | `18` | Reported by Python `os.cpu_count()` |
| Drive `C:\` | `214.8 GB` total / `120.9 GB` free | System drive |
| Drive `W:\` | `214.7 GB` total / `194.7 GB` free | Workspace drive |
| NVIDIA GPU (`nvidia-smi`) | Not found (`CommandNotFoundException`) | No verified CUDA GPU CLI detected; WMI/CIM queries (`Get-CimInstance`) are blocked inside the sandbox |
| RAM / GPU Vendor Details | Not readable inside sandbox | Re-verify outside sandbox before deploying local GPU models (e.g., VoiceStudio / local Wan weights) |

---

## 4. Runtimes & Media Engine

| Runtime / Engine | Observed Version / Path | Status |
|---|---|---|
| Node.js | `v26.14.0` (`C:\Program Files\nodejs\node.exe`) | Installed and verified |
| npm | `11.21.3` (`C:\Program Files\nodejs\npm.ps1`) | Installed and verified |
| npx | Present (`C:\Program Files\nodejs\npx.ps1`; use `npx.cmd` if `.ps1` blocked) | Installed and verified |
| Python | `3.14.10` (`C:\Users\arief\AppData\Local\Programs\Python\Python314\python.exe`) | Installed and verified |
| pip | `26.2.2` (`C:\Users\arief\AppData\Local\Programs\Python\Python314\Scripts\pip.exe`) | Installed and verified |
| uv | `0.13.15` (`C:\Users\arief\.local\bin\uv.exe`) | Installed and verified |
| Git | `2.56.1.windows.1` (`C:\Program Files\Git\cmd\git.exe`) | Installed and verified |
| FFmpeg | `9.1-essentials_build-www.gyan.dev` (`C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe`) | Installed and verified |
| FFprobe | `9.1-essentials_build-www.gyan.dev` (`C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe`) | Installed and verified |
| FFplay | Present (`C:\Tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffplay.exe`) | Installed and verified |

---

## 5. Environment Variable Presence Check (Names Only)

Checked session environment variable names matching `API|KEY|TOKEN|SECRET|GEMINI|GOOGLE|ELEVEN|KLING|FLEXCLIP|OPENAI|ANTHROPIC|HF_|HUGGING|HEYGEN|INVIDEO|DREAMINA|WAN|SHOPEE|GRAPHIFY|MCP`:

| Environment Variable | Present in Shell Session? | Status |
|---|---|---|
| `GEMINI_API_KEY` | No | Requires paid API access (or free-tier key for `gemini-helium`) |
| `ELEVENLABS_API_KEY` | No | Optional (plugin uses OAuth MCP) |
| `HEYGEN_API_KEY` | No | Requires paid API access |
| `DASHSCOPE_API_KEY` | No | Requires paid API access |
| `OPENAI_API_KEY` | No | Not set |
| `KLING_*` | No | Plugin uses OAuth MCP |

Only internal Antigravity / Chrome DevTools variables were present: `ANTIGRAVITY_AGENTAPI_EXE`, `ANTIGRAVITY_CSRF_TOKEN`, `CHROME_DEVTOOLS_MCP_JS`, `CHROME_DEVTOOLS_MCP_NO_CONFIG_DISCOVERY`, `CHROME_DEVTOOLS_MCP_NO_UPDATE_CHECKS`, `CHROME_DEVTOOLS_MCP_NO_USAGE_STATISTICS`.

---

## 6. Windows & Antigravity Operational Notes

1. **PowerShell 5.1 syntax:** Never chain commands with `&&` or `||`. Use `;` and check `$LASTEXITCODE`.
2. **`npx.ps1` vs `npx.cmd`:** `npx.ps1` is resolved by default under `RemoteSigned`. If execution policy is tightened, invoke `npx.cmd`.
3. **Antigravity sandbox:** `C:\Users\arief\.gemini\config\mcp_config.json` is permission-denied for direct reading inside the sandbox; do NOT modify or overwrite it blindly.
4. **Hardware acceleration:** FFmpeg reports compiled encoders for `libx264`, `h264_amf`, `h264_nvenc`, and `h264_qsv`, but runtime hardware encoder availability requires a real GPU driver probe outside the sandbox. Default to software `libx264` + `aac` until hardware encoding is verified.
5. **Pre-existing FlexClip MCP:** Already installed (`mcp_config.json.flexclip-backup`, 72 tool schemas in `C:\Users\arief\.gemini\antigravity\mcp\flexclip`, `flexclip-video` skill). Do NOT blindly re-run `npx -y @flexclip/mcp@latest install`.
