"""Creative Director Agent — translates MarketingStrategy into a production CreativeBrief."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.llm.client import GeminiLLMClient
from shopee_studio.models.product import CreativeBrief, MarketingStrategy, ProductInput


class CreativeDirectorInput(BaseModel):
    product_input: ProductInput
    marketing_strategy: MarketingStrategy
    selected_angle_id: Optional[str] = None
    target_duration_sec: float = 30.0


class CreativeDirectorAgent(BaseAgent):
    """Defines visual direction, storytelling structure, pacing, and emotional tone."""

    def __init__(self, llm_client: Optional[GeminiLLMClient] = None) -> None:
        self.contract = AgentRegistry().get("creative_director")
        self.llm_client = llm_client

    def run(self, payload: CreativeDirectorInput) -> CreativeBrief:
        if not payload.marketing_strategy.creative_angles:
            raise ValueError("MarketingStrategy has no creative_angles to build a CreativeBrief.")

        selected = None
        if payload.selected_angle_id:
            for angle in payload.marketing_strategy.creative_angles:
                if angle.angle_id == payload.selected_angle_id:
                    selected = angle
                    break
            if selected is None:
                valid_ids = [a.angle_id for a in payload.marketing_strategy.creative_angles]
                raise ValueError(
                    f"selected_angle_id '{payload.selected_angle_id}' not found. Valid: {valid_ids}"
                )
        else:
            selected = payload.marketing_strategy.creative_angles[0]

        if self.llm_client and self.llm_client.is_available():
            result, _meta = self.llm_client.generate_json(
                task_profile=self.contract.default_task_profile,
                system_prompt=(
                    "You are the Creative Director Agent for Shopee Affiliate AI Studio. "
                    "Build a 9:16 vertical short-form CreativeBrief prioritizing authentic user footage "
                    "and clear narration pacing."
                ),
                user_prompt=(
                    f"Selected angle: {selected.model_dump_json()}\n"
                    f"Input: {payload.model_dump_json(indent=2)}"
                ),
                response_schema=CreativeBrief,
            )
            return result

        extra_direction = (
            f" Catatan operator: {payload.product_input.creative_direction}."
            if payload.product_input.creative_direction.strip()
            else ""
        )
        return CreativeBrief(
            selected_angle_id=selected.angle_id,
            concept_title=f"{selected.name} — {payload.product_input.product_title}",
            visual_direction=(
                "Utamakan footage dan foto asli produk dalam rasio vertikal 9:16 (1080x1920), "
                "pencahayaan natural, dan teks besar di area aman layar ponsel (hindari 20% bawah)."
                f"{extra_direction}"
            ),
            storytelling_structure=(
                "Hook (0-2.5d) -> Relate/Konteks (2.5-7d) -> Product Reveal Multi-Angle (7-12d) "
                "-> Demo & Detail Spesifikasi (12-20d) -> Ringkasan Nilai Guna (20-25.5d) -> CTA Jujur (25.5-30d)"
            ),
            pacing_notes=(
                "Default ritme potongan: 0.5-1.0s dampak visual, 1.0-2.0s insert detail, "
                "2.0-3.0s showcase produk, 3.0-5.0s demo fungsi. Ikuti makna narasi."
            ),
            emotional_tone=selected.emotional_trigger.replace("_", " "),
            target_duration_sec=payload.target_duration_sec,
            aspect_ratio="9:16",
            target_platforms=list(payload.product_input.target_platforms),
        )
