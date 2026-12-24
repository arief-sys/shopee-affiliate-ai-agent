"""Scriptwriter Agent — generates hooks, scene-by-scene scripts, voiceovers, and CTAs."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.llm.client import GeminiLLMClient
from shopee_studio.models.product import (
    CreativeBrief,
    MarketingStrategy,
    ProductInput,
    ProductIntelligence,
)
from shopee_studio.models.script import CTAVariation, SceneScript, ScriptHook, VideoScript


class ScriptwriterInput(BaseModel):
    product_input: ProductInput
    product_intelligence: ProductIntelligence
    marketing_strategy: MarketingStrategy
    creative_brief: CreativeBrief
    version: int = 1


class ScriptwriterAgent(BaseAgent):
    """Creates structured short-form video scripts grounded strictly in verified product facts."""

    def __init__(self, llm_client: Optional[GeminiLLMClient] = None) -> None:
        self.contract = AgentRegistry().get("scriptwriter")
        self.llm_client = llm_client

    def run(self, payload: ScriptwriterInput) -> VideoScript:
        if self.llm_client and self.llm_client.is_available():
            result, _meta = self.llm_client.generate_json(
                task_profile=self.contract.default_task_profile,
                system_prompt=(
                    "You are the Scriptwriter Agent for Shopee Affiliate AI Studio. "
                    "Write natural short-form video scripts in the requested language ('id' or 'en'). "
                    "Provide at least 3 hooks, 5-6 scenes, and 3 platform-fit CTAs. "
                    "NEVER invent testimonials, ratings, discounts, countdowns, or unverified certifications."
                ),
                user_prompt=payload.model_dump_json(indent=2),
                response_schema=VideoScript,
            )
            result.version = payload.version
            if not result.full_voiceover_text:
                result.full_voiceover_text = " ".join(s.voiceover_text for s in result.scenes)
            result.estimated_duration_sec = round(sum(s.duration_sec for s in result.scenes), 2)
            return result
        return self._run_deterministic(payload)

    def _run_deterministic(self, payload: ScriptwriterInput) -> VideoScript:
        prod = payload.product_input
        intel = payload.product_intelligence
        strategy = payload.marketing_strategy
        brief = payload.creative_brief
        is_en = prod.language.lower().startswith("en")

        angle = next(
            (a for a in strategy.creative_angles if a.angle_id == brief.selected_angle_id),
            strategy.creative_angles[0],
        )
        feat_1 = (intel.features[0] if intel.features else prod.product_title).rstrip(".")
        feat_2 = (intel.features[1] if len(intel.features) > 1 else feat_1).rstrip(".")
        offer_line_id = (
            f" Penawaran tercatat saat ini: {prod.offers[0].rstrip('.')}." if prod.offers else ""
        )
        offer_line_en = (
            f" Currently listed offer: {prod.offers[0].rstrip('.')}." if prod.offers else ""
        )
        price_line_id = (
            f" Harga tercatat saat ini {prod.price_display}." if prod.price_display else ""
        )
        price_line_en = (
            f" Listed price is {prod.price_display}." if prod.price_display else ""
        )

        if is_en:
            hooks: List[ScriptHook] = [
                ScriptHook(
                    hook_id="hook_primary",
                    text=angle.hook_idea,
                    visual_cue="Quick hero reveal (front/three-quarter angle) with crisp text overlay",
                    duration_sec=2.5,
                ),
                ScriptHook(
                    hook_id="hook_detail",
                    text=f"Close look at {prod.product_title} — here is what the spec sheet actually says.",
                    visual_cue="Macro/extreme close-up detail insert",
                    duration_sec=2.5,
                ),
                ScriptHook(
                    hook_id="hook_check",
                    text=f"Before clicking checkout on {prod.product_title}, check these verified details.",
                    visual_cue="Handheld unboxing or rotation shot",
                    duration_sec=2.5,
                ),
            ]
            scenes: List[SceneScript] = [
                SceneScript(
                    scene_number=1,
                    beat_label="Hook",
                    voiceover_text=hooks[0].text,
                    on_screen_text=prod.product_title,
                    visual_direction="Quick visual impact cut using authentic front/3/4 shot.",
                    duration_sec=2.5,
                    suggested_shot_purpose="quick_impact",
                ),
                SceneScript(
                    scene_number=2,
                    beat_label="Problem / Context",
                    voiceover_text=strategy.target_audience[0].pain_points[0]
                    if strategy.target_audience and strategy.target_audience[0].pain_points
                    else f"Choosing the right {intel.category} product starts with clear facts.",
                    on_screen_text="Real daily need",
                    visual_direction="Lifestyle or handheld usage context shot.",
                    duration_sec=4.5,
                    suggested_shot_purpose="demonstration",
                ),
                SceneScript(
                    scene_number=3,
                    beat_label="Product Reveal",
                    voiceover_text=f"Meet {prod.product_title}. Let's inspect it strictly from verified details.",
                    on_screen_text="Honest look",
                    visual_direction="Orbit/rotational or three-quarter product showcase.",
                    duration_sec=5.0,
                    suggested_shot_purpose="product_showcase",
                ),
                SceneScript(
                    scene_number=4,
                    beat_label="Key Feature Demo",
                    voiceover_text=f"Key detail number one: {feat_1}.",
                    on_screen_text=feat_1[:42],
                    visual_direction="Close-up / macro detail insert synchronized with narration.",
                    duration_sec=6.5,
                    suggested_shot_purpose="detail_insert",
                ),
                SceneScript(
                    scene_number=5,
                    beat_label="Supporting Proof",
                    voiceover_text=f"Plus, {feat_2}.{price_line_en}{offer_line_en}",
                    on_screen_text=prod.price_display or "Verified specs",
                    visual_direction="Medium demo showing product handling and construction.",
                    duration_sec=6.5,
                    suggested_shot_purpose="demonstration",
                ),
                SceneScript(
                    scene_number=6,
                    beat_label="CTA",
                    voiceover_text=(
                        f"If these specs fit what you need, check the full listing via my affiliate link below."
                    ),
                    on_screen_text="Check affiliate link below",
                    visual_direction="Clean final hero frame leaving bottom 20% clear for captions.",
                    duration_sec=5.0,
                    suggested_shot_purpose="product_showcase",
                ),
            ]
            ctas = [
                CTAVariation(
                    cta_id="cta_shopee",
                    text="Check the product card / yellow basket to review current stock and specs (affiliate link).",
                    platform_fit="shopee_video",
                ),
                CTAVariation(
                    cta_id="cta_tiktok",
                    text="Open the product link in the video to double-check options that fit your needs (affiliate).",
                    platform_fit="tiktok",
                ),
                CTAVariation(
                    cta_id="cta_reels",
                    text="Save this breakdown and check the affiliate link in bio for current listing details.",
                    platform_fit="instagram_reels",
                ),
            ]
        else:
            hooks = [
                ScriptHook(
                    hook_id="hook_primary",
                    text=angle.hook_idea,
                    visual_cue="Shot depan/tiga-perempat dengan gerakan cepat dan teks hook singkat",
                    duration_sec=2.5,
                ),
                ScriptHook(
                    hook_id="hook_detail",
                    text=f"Cek langsung {prod.product_title} dari dekat — fokus ke detail yang benar-benar ada.",
                    visual_cue="Close-up / macro detail fisik produk asli",
                    duration_sec=2.5,
                ),
                ScriptHook(
                    hook_id="hook_check",
                    text=f"Sebelum checkout {prod.product_title}, pastikan dulu spesifikasi pentingnya cocok.",
                    visual_cue="Shot handheld atau orbit menampilkan bentuk produk",
                    duration_sec=2.5,
                ),
            ]
            scenes = [
                SceneScript(
                    scene_number=1,
                    beat_label="Hook",
                    voiceover_text=hooks[0].text,
                    on_screen_text=prod.product_title,
                    visual_direction="Potongan cepat dampak visual memakai footage asli tampak depan/tiga-perempat.",
                    duration_sec=2.5,
                    suggested_shot_purpose="quick_impact",
                ),
                SceneScript(
                    scene_number=2,
                    beat_label="Masalah / Konteks",
                    voiceover_text=(
                        f"{strategy.target_audience[0].pain_points[0]}."
                        if strategy.target_audience and strategy.target_audience[0].pain_points
                        else "Memilih produk harian paling aman kalau melihat fakta spesifikasinya langsung."
                    ),
                    on_screen_text="Masalah harian",
                    visual_direction="Shot lifestyle atau handheld relevan dengan situasi penggunaan.",
                    duration_sec=4.5,
                    suggested_shot_purpose="demonstration",
                ),
                SceneScript(
                    scene_number=3,
                    beat_label="Reveal Produk",
                    voiceover_text=f"Ini {prod.product_title}. Kita bedah sesuai data yang terverifikasi saja.",
                    on_screen_text="Tampilan asli",
                    visual_direction="Shot showcase multi-angle / rotasi pelan menampilkan bentuk asli.",
                    duration_sec=5.0,
                    suggested_shot_purpose="product_showcase",
                ),
                SceneScript(
                    scene_number=4,
                    beat_label="Demo Detail Utama",
                    voiceover_text=f"Poin utama pertama: {feat_1}.",
                    on_screen_text=feat_1[:42],
                    visual_direction="Insert macro / extreme close-up tepat saat narasi menyebut spesifikasi.",
                    duration_sec=6.5,
                    suggested_shot_purpose="detail_insert",
                ),
                SceneScript(
                    scene_number=5,
                    beat_label="Bukti Pendukung",
                    voiceover_text=f"Selain itu, {feat_2}.{price_line_id}{offer_line_id}",
                    on_screen_text=prod.price_display or "Spesifikasi terverifikasi",
                    visual_direction="Demo medium shot menampilkan cara pegang atau fungsi dasar produk.",
                    duration_sec=6.5,
                    suggested_shot_purpose="demonstration",
                ),
                SceneScript(
                    scene_number=6,
                    beat_label="CTA",
                    voiceover_text=(
                        "Kalau spesifikasinya sesuai kebutuhanmu, cek detail terbaru lewat tautan afiliasi di bawah ya."
                    ),
                    on_screen_text="Cek link afiliasi di bawah",
                    visual_direction="Hero shot rapi; sisakan area 20% bawah untuk caption aman mobile.",
                    duration_sec=5.0,
                    suggested_shot_purpose="product_showcase",
                ),
            ]
            ctas = [
                CTAVariation(
                    cta_id="cta_shopee",
                    text="Cek keranjang oranye / kartu produk untuk lihat stok dan detail terbaru (link afiliasi).",
                    platform_fit="shopee_video",
                ),
                CTAVariation(
                    cta_id="cta_tiktok",
                    text="Buka tautan produk di video buat cek varian yang paling cocok (tautan afiliasi).",
                    platform_fit="tiktok",
                ),
                CTAVariation(
                    cta_id="cta_reels",
                    text="Simpan video ini kalau butuh referensi, lalu cek link afiliasi di bio untuk detail lengkap.",
                    platform_fit="instagram_reels",
                ),
            ]

        full_vo = " ".join(s.voiceover_text for s in scenes)
        est_duration = round(sum(s.duration_sec for s in scenes), 2)

        return VideoScript(
            version=payload.version,
            language=prod.language,
            hooks=hooks,
            selected_hook_id=hooks[0].hook_id,
            scenes=scenes,
            cta_variations=ctas,
            full_voiceover_text=full_vo,
            estimated_duration_sec=est_duration,
        )
