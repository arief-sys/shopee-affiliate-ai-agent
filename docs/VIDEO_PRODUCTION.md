# Video & Motion Production — Phase 5

## 1. Peran Non-Kompetitif Mesin Video

| Engine | Lisensi | Status | Peran Utama |
|---|---|---|---|
| **FFmpeg 9.1** | GPLv3 (binary eksternal) | **Installed and verified** | Mesin assembly multi-angle primer, trim/reframe `1080x1920`, mux audio AAC, concat demuxer, & burn-in subtitle `libass` |
| **HyperFrames** | Apache-2.0 | Available but not installed | Scaffold HTML/CSS (`hyperframes/index.html` & `timeline.json`) untuk motion graphics, overlay aman mobile, & render deterministik masa depan |
| **OpenMotion** | Apache-2.0 | Available but not installed | Studio motion editable & template opsional via OAuth 2.1 Streamable HTTP MCP |
| **OpenMontage** | **AGPL-3.0** | Available but not installed | Adapter opsional **terisolasi out-of-process**; tidak pernah di-vendor ke `src/shopee_studio/` |

---

## 2. Standar Output Vertikal Short-Form

- Container: `MP4` (`-movflags +faststart`)
- Video Codec: `H.264` (`libx264`, `yuv420p`)
- Audio Codec: `AAC` (`192 kbps`, `48000 Hz`, stereo)
- Resolusi: `1080x1920` (`9:16`)
- Frame Rate: `30 FPS`

---

## 3. Gerbang Keamanan & Media Sintetis

- `VisualProductionAgent` menolak insert `synthetic_ai_media` tanpa `synthetic_disclosure` yang jelas.
- `Phase5Pipeline.prepare_storyboard` selalu berhenti di **`STORYBOARD_APPROVAL`**.
- `Phase5Pipeline.edit_video` **memblokir** proses editing sebelum `STORYBOARD_APPROVAL` berstatus `approved`.
- Tahap ini selesai di `VIDEO_EDITING` (siap masuk `CAPTION_GENERATION` dan `RENDERING` di Phase 7).

---

## 4. Perintah CLI

```powershell
# Siapkan storyboard (berhenti di STORYBOARD_APPROVAL)
$env:PYTHONPATH = "src"; python -m shopee_studio prepare-storyboard <slug>

# Setujui storyboard
$env:PYTHONPATH = "src"; python -m shopee_studio approve <slug> --stage STORYBOARD_APPROVAL --decision approved

# Render master multi-angle 1080x1920 H.264/AAC MP4
$env:PYTHONPATH = "src"; python -m shopee_studio edit-video <slug>
```
