"""Product intelligence, marketing strategy, and creative brief schemas."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from shopee_studio.models.common import PlatformTarget


class ProductInput(BaseModel):
    project_slug: str
    product_title: str
    shopee_url: Optional[str] = None
    description: str = ""
    specifications: dict[str, str] = Field(default_factory=dict)
    price_display: Optional[str] = None
    offers: List[str] = Field(default_factory=list)
    photo_paths: List[str] = Field(default_factory=list)
    footage_paths: List[str] = Field(default_factory=list)
    reference_video_paths: List[str] = Field(default_factory=list)
    creative_direction: str = ""
    language: str = "id"
    target_platforms: List[PlatformTarget] = Field(
        default_factory=lambda: [
            PlatformTarget.SHOPEE_VIDEO,
            PlatformTarget.TIKTOK,
            PlatformTarget.INSTAGRAM_REELS,
        ]
    )


class VerifiedFact(BaseModel):
    claim: str
    source: str
    verified: bool = True


class ProductIntelligence(BaseModel):
    product_title: str
    category: str = ""
    verified_facts: List[VerifiedFact] = Field(default_factory=list)
    assumptions_requiring_confirmation: List[str] = Field(default_factory=list)
    features: List[str] = Field(default_factory=list)
    benefits: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class AudienceInsight(BaseModel):
    segment: str
    pain_points: List[str] = Field(default_factory=list)
    purchase_motivations: List[str] = Field(default_factory=list)
    objections: List[str] = Field(default_factory=list)


class CreativeAngle(BaseModel):
    angle_id: str
    name: str
    framework: str  # e.g., problem-solution, product-demo, storytelling, comparison
    hook_idea: str
    core_promise: str
    emotional_trigger: str
    proof_source: str


class MarketingStrategy(BaseModel):
    target_audience: List[AudienceInsight] = Field(default_factory=list)
    unique_selling_proposition: str = ""
    competitive_differentiation: List[str] = Field(default_factory=list)
    emotional_triggers: List[str] = Field(default_factory=list)
    conversion_strategy: str = ""
    creative_angles: List[CreativeAngle] = Field(default_factory=list)
    claims_require_human_approval: bool = True


class CreativeBrief(BaseModel):
    selected_angle_id: str
    concept_title: str
    visual_direction: str
    storytelling_structure: str
    pacing_notes: str
    emotional_tone: str
    target_duration_sec: float = Field(default=30.0, gt=0)
    aspect_ratio: str = "9:16"
    target_platforms: List[PlatformTarget] = Field(default_factory=list)
