"""Product Intelligence Agent — separates verified facts from unverified assumptions."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.llm.client import GeminiLLMClient
from shopee_studio.models.product import ProductInput, ProductIntelligence, VerifiedFact

_UNVERIFIED_BUZZWORD_PATTERNS: List[tuple[str, str]] = [
    (r"\bbpom\b", "Klaim registrasi BPOM ditemukan di deskripsi; perlu nomor registrasi resmi sebelum dijadikan klaim."),
    (r"\bhalal\b", "Klaim sertifikasi Halal ditemukan; perlu nomor sertifikat MUI/BPJPH terverifikasi."),
    (r"\bsni\b", "Klaim standar SNI ditemukan; perlu konfirmasi dokumen sertifikasi."),
    (r"\bgaransi\b|\bwarranty\b", "Klaim garansi ditemukan; pastikan durasi, syarat, dan pihak penanggung jawab."),
    (r"\bterlaris\b|\bbest\s*seller\b|#\s*1\b|\bnomor\s*1\b", "Klaim 'terlaris / #1' perlu data penjualan resmi Shopee sebelum ditampilkan."),
    (r"\boriginal\b|\basli\b|\bauthentic\b", "Klaim keaslian/original perlu verifikasi status Official Store atau bukti distributor."),
    (r"\b100\s*%", "Klaim absolut '100%' ditemukan; wajib dibatasi dengan bukti spesifikasi terukur."),
    (r"\bterbukti\b|\bproven\b|\bclinical\b|\bklinis\b", "Klaim efektivitas/uji klinis memerlukan referensi uji independen."),
]

_CATEGORY_KEYWORDS: List[tuple[str, List[str]]] = [
    (
        "fashion",
        [
            "rompi", "vest", "hoodie", "mantel", "taslan", "pakaian", "outdoor",
            "baju", "kaos", "kemeja", "jaket", "celana", "tas", "sepatu", "hijab", "dress",
        ],
    ),
    ("drinkware", ["tumbler", "botol", "bottle", "mug", "termos", "cup", "gelas", "insulated"]),
    ("skincare", ["serum", "moisturizer", "sunscreen", "cleanser", "toner", "cream", "skincare", "wajah"]),
    ("electronics", ["charger", "powerbank", "earbuds", "tws", "kabel", "cable", "speaker", "lampu", "usb"]),
    ("home_living", ["vacuum", "rak", "organizer", "handuk", "sprei", "pisau", "panci", "wajan", "dapur"]),
]

_NON_FEATURE_SPEC_KEYS = {
    "stok",
    "merek",
    "asal produk",
    "dikirim dari",
    "produk custom",
    "mystery box",
    "sertifikat halal",
    "no. sertifikasi (halal)",
    "bahan non halal",
    "panjang atasan",
}

_HIGH_PRIORITY_SPEC_KEYS = (
    "bahan utama",
    "isi dakron",
    "furing",
    "kapasitas",
    "material dalam",
    "material",
    "bahan",
    "pilihan ukuran",
    "tipe tutup",
    "dimensi",
    "gaya",
    "acara",
)


def _infer_category(product: ProductInput) -> str:
    haystack = f"{product.product_title} {product.description} {' '.join(product.specifications.values())}".lower()
    best_cat = "general_ecommerce"
    best_score = 0
    for category, keywords in _CATEGORY_KEYWORDS:
        score = sum(
            1 for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", haystack, flags=re.IGNORECASE)
        )
        if score > best_score:
            best_score = score
            best_cat = category
    return best_cat


def _split_sentences(text: str) -> List[str]:
    if not text.strip():
        return []
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


class ProductIntelligenceAgent(BaseAgent):
    """Extracts verified product facts, separates unverified assumptions, and lists limitations."""

    def __init__(self, llm_client: Optional[GeminiLLMClient] = None) -> None:
        self.contract = AgentRegistry().get("product_intelligence")
        self.llm_client = llm_client

    def run(self, payload: ProductInput) -> ProductIntelligence:
        if self.llm_client and self.llm_client.is_available():
            result, _meta = self.llm_client.generate_json(
                task_profile=self.contract.default_task_profile,
                system_prompt=(
                    "You are the Product Intelligence Agent for Shopee Affiliate AI Studio. "
                    "Strictly separate verified facts provided in user input from assumptions. "
                    "NEVER invent testimonials, ratings, discounts, or certifications."
                ),
                user_prompt=payload.model_dump_json(indent=2),
                response_schema=ProductIntelligence,
            )
            return result
        return self._run_deterministic(payload)

    def _run_deterministic(self, payload: ProductInput) -> ProductIntelligence:
        verified_facts: List[VerifiedFact] = []
        assumptions: List[str] = []
        features: List[str] = []
        benefits: List[str] = []
        limitations: List[str] = []

        verified_facts.append(
            VerifiedFact(claim=f"Nama produk: {payload.product_title}", source="product_input.product_title")
        )
        if payload.shopee_url:
            verified_facts.append(
                VerifiedFact(claim=f"URL afiliasi Shopee tersedia: {payload.shopee_url}", source="product_input.shopee_url")
            )
        if payload.price_display:
            verified_facts.append(
                VerifiedFact(claim=f"Harga tercatat: {payload.price_display}", source="product_input.price_display")
            )
        else:
            limitations.append("Harga produk belum disediakan; hindari menyebut nominal harga di naskah.")

        for offer in payload.offers:
            clean_offer = offer.strip()
            if clean_offer:
                verified_facts.append(
                    VerifiedFact(claim=f"Penawaran tercatat: {clean_offer}", source="product_input.offers")
                )

        if payload.specifications:
            prioritized_features: List[tuple[int, str]] = []
            for key, value in payload.specifications.items():
                fact_text = f"{key}: {value}"
                verified_facts.append(
                    VerifiedFact(claim=fact_text, source=f"product_input.specifications.{key}")
                )
                key_low = key.strip().lower()
                if key_low in _NON_FEATURE_SPEC_KEYS:
                    continue
                if key_low in _HIGH_PRIORITY_SPEC_KEYS:
                    rank = _HIGH_PRIORITY_SPEC_KEYS.index(key_low)
                else:
                    rank = len(_HIGH_PRIORITY_SPEC_KEYS)
                prioritized_features.append((rank, fact_text))
                benefits.append(f"Mendukung kebutuhan penggunaan berdasarkan spesifikasi '{key}' ({value}).")
            prioritized_features.sort(key=lambda item: item[0])
            features.extend(text for _, text in prioritized_features)
            if not features:
                for key, value in payload.specifications.items():
                    features.append(f"{key}: {value}")
        else:
            limitations.append("Spesifikasi teknis terstruktur belum tersedia.")

        # Inspect description sentences: flag buzzwords as assumptions rather than verified facts.
        desc_text = payload.description.strip()
        lowered_desc = f"{payload.product_title} {desc_text}".lower()
        halal_explicit_none = (
            payload.specifications.get("Sertifikat Halal", "").strip().lower() in ("belum ada", "tidak ada", "none")
        )
        for pattern, warning in _UNVERIFIED_BUZZWORD_PATTERNS:
            if pattern == r"\bhalal\b" and halal_explicit_none:
                limitations.append("Sertifikat Halal tercatat 'Belum Ada'; jangan klaim bersertifikat Halal.")
                continue
            if re.search(pattern, lowered_desc, flags=re.IGNORECASE):
                assumptions.append(warning)

        for idx, sentence in enumerate(_split_sentences(desc_text), start=1):
            is_risky = any(
                re.search(pat, sentence, flags=re.IGNORECASE)
                for pat, _ in _UNVERIFIED_BUZZWORD_PATTERNS
            )
            if is_risky:
                assumptions.append(
                    f"Kalimat deskripsi perlu verifikasi bukti sebelum dijadikan klaim: \"{sentence}\""
                )
            else:
                verified_facts.append(
                    VerifiedFact(claim=sentence, source=f"product_input.description[{idx}]")
                )
                if sentence not in features:
                    features.append(sentence)

        # Verify local media asset presence truthfully
        if not payload.photo_paths:
            limitations.append("Belum ada foto produk lokal yang diunggah.")
        else:
            missing_photos = [p for p in payload.photo_paths if not Path(p).exists()]
            if missing_photos:
                assumptions.append(
                    f"{len(missing_photos)} path foto produk belum ditemukan secara lokal: {missing_photos}."
                )
            else:
                verified_facts.append(
                    VerifiedFact(
                        claim=f"{len(payload.photo_paths)} file foto produk terverifikasi ada secara lokal.",
                        source="filesystem_check.photo_paths",
                    )
                )

        if not payload.footage_paths:
            limitations.append(
                "Belum ada footage video mentah multi-angle; analisis sudut kamera asli menunggu aset video."
            )
        else:
            missing_vids = [p for p in payload.footage_paths if not Path(p).exists()]
            if missing_vids:
                assumptions.append(
                    f"{len(missing_vids)} path footage video belum ditemukan secara lokal: {missing_vids}."
                )
            else:
                verified_facts.append(
                    VerifiedFact(
                        claim=f"{len(payload.footage_paths)} file footage video mentah terverifikasi ada secara lokal.",
                        source="filesystem_check.footage_paths",
                    )
                )

        if not benefits and features:
            benefits = [f"Nilai guna langsung dari: {f}" for f in features[:3]]

        return ProductIntelligence(
            product_title=payload.product_title,
            category=_infer_category(payload),
            verified_facts=verified_facts,
            assumptions_requiring_confirmation=assumptions,
            features=features,
            benefits=benefits,
            limitations=limitations,
        )
