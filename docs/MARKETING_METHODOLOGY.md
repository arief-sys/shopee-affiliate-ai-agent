# Marketing Methodology — Shopee Affiliate AI Studio

> **Source Playbook:** `coreyhaines31/marketingskills` (MIT License, vendored at `third_party/marketingskills/skills/`, **53 skills terverifikasi**).

---

## 1. Skill Terverifikasi yang Digunakan per Agen

| Agen Studio | Skill `marketingskills` (MIT) | Peran |
|---|---|---|
| `product_intelligence` | `product-marketing`, `customer-research` | Ekstraksi positioning dasar & batasan fakta |
| `marketing_research` | `product-marketing`, `customer-research`, `marketing-psychology`, `marketing-plan`, `competitor-profiling`, `offers`, `pricing`, `cro`, `ab-testing`, `analytics` | Evaluasi audiens, psikologi pembelian, keberatan, & angle kreatif |
| `creative_director` | `ad-creative`, `content-strategy`, `video`, `social`, `marketing-psychology` | Arahan visual vertikal 9:16, pacing, & struktur cerita |
| `scriptwriter` | `copywriting`, `copy-editing`, `ad-creative`, `video`, `offers`, `launch` | Penulisan hook, naskah adegan, voiceover, & CTA |
| `social_packaging` | `social`, `copywriting`, `copy-editing`, `ad-creative` | Adaptasi copy unik per platform |

---

## 2. Kerangka Evaluasi 10 Poin (Setiap Produk)

1. **Target audience** — segmen pembeli yang paling relevan dengan kategori produk.
2. **Customer pain points** — masalah nyata yang dialami sebelum membeli.
3. **Purchase motivations** — alasan rasional & emosional saat mempertimbangkan checkout.
4. **Product benefits** — nilai guna yang diturunkan dari spesifikasi terverifikasi.
5. **Product objections** — keraguan utama (harga, ukuran, kecocokan, bukti klaim).
6. **Unique selling proposition (USP)** — pembeda jujur berbasis fakta produk.
7. **Emotional triggers** — kejelasan, kepercayaan lewat transparansi, rasa ingin tahu, efisiensi.
8. **Competitive differentiation** — fokus transparansi spesifikasi & footage asli dibanding klaim berlebihan.
9. **Appropriate storytelling** — minimal **3 creative angles** berbeda (`problem_solution`, `product_demonstration`, `feature_to_benefit`, + `curiosity_storytelling` bila fakta cukup).
10. **Conversion strategy** — hook relevan → bukti visual asli → jawab keberatan → CTA tautan afiliasi yang transparan.

---

## 3. Aturan Kejujuran & Guardrails Klaim

- **Dilarang keras** mengarang testimoni, rating bintang, jumlah terjual, sertifikasi (`BPOM`, `Halal`, `SNI`), garansi, atau diskon/countdown palsu.
- Setiap kata klaim berisiko di deskripsi input otomatis dipisahkan ke `assumptions_requiring_confirmation` oleh `ProductIntelligenceAgent`.
- `MarketingStrategy.claims_require_human_approval` selalu `True`.
- `Phase2Pipeline` selalu berhenti di **`SCRIPT_APPROVAL`** dan menunggu persetujuan manusia sebelum masuk ke `VOICE_GENERATION`.
