"""Marketing Research Agent — applies vendored MIT marketingskills playbooks."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.llm.client import GeminiLLMClient
from shopee_studio.models.product import (
    AudienceInsight,
    CreativeAngle,
    MarketingStrategy,
    ProductInput,
    ProductIntelligence,
)
from shopee_studio.skills.marketing import MarketingSkillsLoader


class MarketingResearchInput(BaseModel):
    product_input: ProductInput
    product_intelligence: ProductIntelligence


_CATEGORY_AUDIENCE_MAP = {
    "drinkware": {
        "segment": "Pekerja kantoran, mahasiswa, dan komuter harian",
        "pain_points": [
            "Minuman cepat berubah suhu saat dibawa beraktivitas",
            "Wadah minum kurang praktis atau mudah bocor di tas",
        ],
        "motivations": [
            "Praktis dibawa sepanjang hari",
            "Tampilan rapi untuk meja kerja maupun aktivitas luar ruang",
        ],
        "objections": [
            "Apakah benar nyaman dibawa dan mudah dibersihkan?",
            "Apakah harga sepadan dengan spesifikasi material dan kapasitas?",
        ],
    },
    "skincare": {
        "segment": "Pengguna perawatan kulit harian yang mencari rutinitas sederhana",
        "pain_points": [
            "Bingung memilih produk sesuai informasi kandungan yang jelas",
            "Khawatir klaim berlebihan tanpa bukti pemakaian realistis",
        ],
        "motivations": [
            "Informasi komposisi dan cara pakai yang transparan",
            "Kemasan praktis untuk rutinitas pagi/malam",
        ],
        "objections": [
            "Apakah cocok dengan jenis kulit tertentu?",
            "Apakah nomor registrasi/sertifikasi resmi tersedia?",
        ],
    },
    "electronics": {
        "segment": "Pengguna gadget harian, pelajar, dan pekerja mobile",
        "pain_points": [
            "Aksesori cepat rusak atau tidak cocok dengan perangkat utama",
            "Spesifikasi teknis sering sulit dipahami cepat",
        ],
        "motivations": [
            "Kompatibilitas jelas dan desain ringkas",
            "Demo penggunaan nyata yang langsung terlihat",
        ],
        "objections": [
            "Apakah spesifikasi sesuai kebutuhan perangkat saya?",
            "Bagaimana ketentuan garansi atau layanan purna jual?",
        ],
    },
    "fashion": {
        "segment": "Pengguna harian & aktivitas luar ruang yang mencari pakaian fungsional dan nyaman",
        "pain_points": [
            "Sulit memastikan ketebalan bahan dan perlindungan angin/air hanya dari foto katalog",
            "Khawatir salah memilih ukuran (M–XXL) saat belanja pakaian online",
        ],
        "motivations": [
            "Bahan tahan cuaca dan nyaman dipakai harian tanpa terasa berat",
            "Panduan ukuran jelas serta tampilan rapi sesuai aktivitas outdoor maupun kasual",
        ],
        "objections": [
            "Apakah bahan, isi lapisan, dan furing aslinya sesuai deskripsi?",
            "Ukuran mana yang paling pas dengan berat badan dan tinggi tubuh?",
        ],
    },
}

_DEFAULT_AUDIENCE = {
    "segment": "Pembeli Shopee yang membandingkan nilai guna dan kejujuran info produk",
    "pain_points": [
        "Sulit menilai detail fisik produk hanya dari foto katalog statis",
        "Ragu karena banyak konten terlalu menjual tanpa bukti spesifikasi jelas",
    ],
    "motivations": [
        "Melihat tampilan dan fungsi produk secara jujur sebelum checkout",
        "Kepraktisan dan kecocokan spesifikasi dengan kebutuhan harian",
    ],
    "objections": [
        "Apakah barang aslinya sesuai deskripsi?",
        "Apakah harga dan spesifikasi sebanding?",
    ],
}


class MarketingResearchAgent(BaseAgent):
    """Generates audience insights, positioning, and 3+ fact-grounded creative angles."""

    def __init__(
        self,
        llm_client: Optional[GeminiLLMClient] = None,
        skills_loader: Optional[MarketingSkillsLoader] = None,
    ) -> None:
        self.contract = AgentRegistry().get("marketing_research")
        self.llm_client = llm_client
        self.skills_loader = skills_loader or MarketingSkillsLoader()
        self.loaded_skill_ids: List[str] = []

    def _load_relevant_skill_ids(self) -> List[str]:
        docs = self.skills_loader.select_for_agent(self.contract.agent_id)
        self.loaded_skill_ids = [d.skill_id for d in docs]
        return self.loaded_skill_ids

    def run(self, payload: MarketingResearchInput) -> MarketingStrategy:
        skill_ids = self._load_relevant_skill_ids()
        if self.llm_client and self.llm_client.is_available():
            skill_context = "\n\n".join(
                f"### Skill: {d.skill_id}\n{d.body[:1200]}"
                for d in self.skills_loader.select_for_agent(self.contract.agent_id)[:4]
            )
            result, _meta = self.llm_client.generate_json(
                task_profile=self.contract.default_task_profile,
                system_prompt=(
                    "You are the Marketing Research Agent for Shopee Affiliate AI Studio. "
                    "Use the provided marketingskills frameworks. Ground EVERY creative angle "
                    "in verified_facts ONLY. Never fabricate testimonials, ratings, or discounts. "
                    "Generate at least 3 differentiated creative angles."
                ),
                user_prompt=(
                    f"Loaded skills: {skill_ids}\n\n{skill_context}\n\n"
                    f"Input JSON:\n{payload.model_dump_json(indent=2)}"
                ),
                response_schema=MarketingStrategy,
            )
            result.claims_require_human_approval = True
            return result
        return self._run_deterministic(payload, skill_ids)

    def _run_deterministic(
        self, payload: MarketingResearchInput, skill_ids: List[str]
    ) -> MarketingStrategy:
        intel = payload.product_intelligence
        prod = payload.product_input
        is_en = prod.language.lower().startswith("en")

        aud_template = _CATEGORY_AUDIENCE_MAP.get(intel.category, _DEFAULT_AUDIENCE)
        audience = AudienceInsight(
            segment=aud_template["segment"],
            pain_points=list(aud_template["pain_points"]),
            purchase_motivations=list(aud_template["motivations"]),
            objections=list(aud_template["objections"]),
        )
        if intel.assumptions_requiring_confirmation:
            audience.objections.append(
                "Terdapat klaim deskripsi yang masih perlu verifikasi bukti sebelum dipromosikan."
            )

        primary_fact = (
            intel.features[0]
            if intel.features
            else (
                intel.verified_facts[0].claim
                if intel.verified_facts
                else prod.product_title
            )
        )
        secondary_fact = (
            intel.features[1]
            if len(intel.features) > 1
            else primary_fact
        )
        price_fact = (
            f"price_display ({prod.price_display})"
            if prod.price_display
            else "verified specifications only"
        )

        if is_en:
            usp = f"{prod.product_title} highlighted strictly through verified details: {primary_fact}."
            angles = [
                CreativeAngle(
                    angle_id="problem_solution",
                    name="Problem-Solution Demo",
                    framework="problem-solution",
                    hook_idea=f"Tired of dealing with {audience.pain_points[0].lower()}? Look closely at this setup.",
                    core_promise=f"Practical everyday utility backed by: {primary_fact}",
                    emotional_trigger="relief_and_clarity",
                    proof_source=f"verified_facts: {primary_fact}",
                ),
                CreativeAngle(
                    angle_id="product_demonstration",
                    name="Multi-Angle Authentic Inspection",
                    framework="product-demo",
                    hook_idea=f"Let's inspect {prod.product_title} up close from real angles — no hype, just details.",
                    core_promise=f"Visual proof of physical build and listed specs ({secondary_fact}).",
                    emotional_trigger="trust_through_transparency",
                    proof_source=f"verified_facts: {secondary_fact}",
                ),
                CreativeAngle(
                    angle_id="feature_to_benefit",
                    name="Feature-to-Benefit Breakdown",
                    framework="feature-to-benefit",
                    hook_idea=f"3 verified reasons people check out {prod.product_title} before deciding.",
                    core_promise=f"Clear translation of specs into everyday convenience ({price_fact}).",
                    emotional_trigger="smart_buying_confidence",
                    proof_source=f"verified_facts: {primary_fact}; {price_fact}",
                ),
            ]
            if len(intel.verified_facts) >= 3:
                angles.append(
                    CreativeAngle(
                        angle_id="curiosity_storytelling",
                        name="Curiosity-Driven Everyday Check",
                        framework="storytelling",
                        hook_idea=f"Wait — does {prod.product_title} actually match its spec sheet?",
                        core_promise="Honest side-by-side walkthrough of what is stated vs what you see.",
                        emotional_trigger="curiosity",
                        proof_source=f"verified_facts count={len(intel.verified_facts)}",
                    )
                )
            conversion_strategy = (
                "Lead with authentic visual detail, answer the top objection with verified facts, "
                "and close with a clear non-pressured affiliate link CTA."
            )
        else:
            usp = f"{prod.product_title} diposisikan secara jujur berdasarkan fakta terverifikasi: {primary_fact}."
            angles = [
                CreativeAngle(
                    angle_id="problem_solution",
                    name="Problem–Solution Praktis",
                    framework="problem-solution",
                    hook_idea=f"Sering bingung karena {audience.pain_points[0].lower()}? Cek detail produk ini dulu.",
                    core_promise=f"Menjawab kebutuhan harian berdasarkan spesifikasi nyata: {primary_fact}",
                    emotional_trigger="kelegaan_dan_kejelasan",
                    proof_source=f"verified_facts: {primary_fact}",
                ),
                CreativeAngle(
                    angle_id="product_demonstration",
                    name="Inspeksi Multi-Angle Jujur",
                    framework="product-demo",
                    hook_idea=f"Kita lihat {prod.product_title} langsung dari dekat tanpa lebay — fokus ke detail asli.",
                    core_promise=f"Transparansi tampilan dan detail spesifikasi ({secondary_fact}).",
                    emotional_trigger="kepercayaan_melalui_transparansi",
                    proof_source=f"verified_facts: {secondary_fact}",
                ),
                CreativeAngle(
                    angle_id="feature_to_benefit",
                    name="Fitur ke Manfaat Harian",
                    framework="feature-to-benefit",
                    hook_idea=f"Hal yang perlu kamu tahu dari spesifikasi {prod.product_title} sebelum checkout.",
                    core_promise=f"Menjelaskan nilai guna langsung secara objektif ({price_fact}).",
                    emotional_trigger="percaya_diri_saat_memilih",
                    proof_source=f"verified_facts: {primary_fact}; {price_fact}",
                ),
            ]
            if len(intel.verified_facts) >= 3:
                angles.append(
                    CreativeAngle(
                        angle_id="curiosity_storytelling",
                        name="Cek Fakta Spesifikasi",
                        framework="storytelling",
                        hook_idea=f"Sebenarnya {prod.product_title} cocok buat siapa? Ini rangkuman faktanya.",
                        core_promise="Panduan singkat membandingkan kebutuhan pribadi dengan fakta produk.",
                        emotional_trigger="rasa_ingin_tahu",
                        proof_source=f"verified_facts count={len(intel.verified_facts)}",
                    )
                )
            conversion_strategy = (
                "Mulai dengan hook relevan, tampilkan bukti visual asli, jawab keberatan utama "
                "menggunakan spesifikasi terverifikasi, lalu tutup dengan CTA tautan afiliasi yang transparan."
            )

        diff = [
            "Mengutamakan footage dan foto asli produk, bukan klaim testimoni fiktif",
            "Memisahkan fakta spesifikasi terverifikasi dari asumsi yang perlu dikonfirmasi",
        ]
        if skill_ids:
            diff.append(f"Metodologi merujuk marketingskills (MIT): {', '.join(skill_ids[:5])}")

        return MarketingStrategy(
            target_audience=[audience],
            unique_selling_proposition=usp,
            competitive_differentiation=diff,
            emotional_triggers=[a.emotional_trigger for a in angles],
            conversion_strategy=conversion_strategy,
            creative_angles=angles,
            claims_require_human_approval=True,
        )
