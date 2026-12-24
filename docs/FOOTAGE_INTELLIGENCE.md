# Footage Intelligence & Multi-Angle Director — Phase 4

## 1. Peran & Prinsip Kejujuran

`FootageIntelligenceAgent` menganalisis footage mentah asli menggunakan **FFmpeg 9.1 / FFprobe**, mendeteksi batas adegan, membangun contact sheet visual, dan memilih shot ritmik yang selaras dengan narasi naskah — **bukan** sekadar menggabungkan klip mentah secara berurutan.

Aturan anti-fabrikasi:
- Tidak pernah mengarang sudut kamera yang tidak didukung bukti eksplisit.
- Jika klip tidak memiliki label sudut eksplisit di mode offline, diklasifikasikan jujur sebagai `unknown` (`confidence=0.35`, `is_synthetic=False`).
- Semua shot dari footage pengguna diberi label `authentic_user_footage`.

---

## 2. 6 Artefak Kanonis (Bagian 5)

Disimpan di `projects/<slug>/artifacts/footage/`:

1. `FOOTAGE_INVENTORY.JSON` — metadata klip (`width`, `height`, `fps`, `duration_sec`, `has_audio`, skor kualitas & visibilitas).
2. `CAMERA_ANGLES.JSON` — pemetaan segmen ke taksonomi 16 sudut kamera (`front`, `side`, `rear`, `three_quarter`, `top_down`, `low_angle`, `macro`, `extreme_close_up`, `wide_shot`, `medium_shot`, `lifestyle`, `handheld`, `orbit_rotational`, `camera_movement`, `product_movement`, `unknown`).
3. `SCENE_DETECTION.JSON` — batas adegan nyata dari filter FFmpeg `scdet`.
4. `BEST_MOMENTS.JSON` — segmen `>= 0.5s` diurutkan berdasarkan skor kualitas & confidence sudut.
5. `SHOT_SELECTION.JSON` — rencana multi-angle ritmik per adegan naskah lengkap dengan `editing_technique`.
6. `CONTACT_SHEET.JPG` — grid frame representatif dari filter FFmpeg `tile`.

---

## 3. Aturan Durasi Default & Teknik Editing

| Tujuan Shot (`suggested_shot_purpose`) | Rentang Default | Prioritas Sudut | Teknik |
|---|---|---|---|
| `quick_impact` | `0.5 – 1.0s` | `front`, `three_quarter`, `orbit_rotational`, `macro` | `product_reveal` |
| `detail_insert` | `1.0 – 2.0s` | `macro`, `extreme_close_up`, `top_down`, `front` | `detail_insert` |
| `product_showcase` | `2.0 – 3.0s` | `three_quarter`, `orbit_rotational`, `front`, `side`, `rear` | `match_cut` |
| `demonstration` | `3.0 – 5.0s` | `medium_shot`, `lifestyle`, `handheld`, `product_movement` | `continuity_cut` |
| `explanatory` | `5.0 – 7.0s` | `wide_shot`, `medium_shot`, `lifestyle`, `front` | `cut_to_cut` |

---

## 4. Perintah CLI

```powershell
# Inspeksi satu klip video dengan ffprobe + scdet
$env:PYTHONPATH = "src"; python -m shopee_studio inspect-clip path\to\clip_front.mp4

# Jalankan Phase 4 pada proyek yang sudah melewati VOICE_GENERATION
$env:PYTHONPATH = "src"; python -m shopee_studio analyze-footage <slug> --footage clip_front.mp4 clip_macro.mp4 clip_lifestyle.mp4
```
