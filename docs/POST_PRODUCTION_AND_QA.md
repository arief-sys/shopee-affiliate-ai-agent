# Post-Production, Captions, Social Packaging & QA — Phase 7

## 1. Dua Sistem Caption Terpisah

### A. On-Screen Captions (`CaptionAgent`)
- Disusun dari timestamp segmen asli `voiceover_metadata.json` (`AudioSegment.start_sec` → `end_sec`) dengan pembagian word-level (`CaptionWord`).
- Menyoroti kata kunci produk/aksi penting dengan warna emas (`{\c&H00D7FF&}...{\r}`).
- Disimpan sebagai `captions.ass` (`PlayRes: 1080x1920`, `MarginV: 420` untuk zona aman layar ponsel) dan `on_screen_captions.json`.
- Di-burn-in langsung ke `final_video_1080x1920.mp4` menggunakan filter FFmpeg `libass`.

### B. Social Post Captions (`SocialPackagingAgent`)
- Menghasilkan **3 copy yang berbeda secara nyata** untuk `shopee_video`, `tiktok`, dan `instagram_reels`.
- Setiap copy wajib mencantumkan `affiliate_disclosure`, `cta`, `hashtags`, dan `thumbnail_concept`.

---

## 2. Automated Quality Assurance (`QualityAssuranceAgent`)

- Inspeksi video nyata via `ffprobe` & `blackdetect` (`h264`, `aac`, resolusi, durasi, frame hitam, file korup).
- Inspeksi audio nyata langsung pada MP4 hasil render (`volumedetect`, `ebur128`, `silencedetect`).
- Validasi konten (fakta terverifikasi, caption ada, CTA valid, affiliate disclosure di semua platform, keaslian/label media sintetis).
- **Hard export veto:** bila ada satu pun `critical_failures`, `export_ready` otomatis menjadi `False` dan tidak boleh maju ke `FINAL_APPROVAL` maupun `EXPORT_READY`.

---

## 3. Handoff Produksi (`FINAL_APPROVAL → EXPORT_READY`)

- `Phase7Pipeline.run_post_production` berhenti di `FINAL_APPROVAL` menunggu persetujuan manusia.
- `Phase7Pipeline.finalize_export` hanya berjalan setelah `FINAL_APPROVAL` disetujui, menulis `exports/production_package_manifest.json`, dan **tidak pernah melakukan auto-publish**.
