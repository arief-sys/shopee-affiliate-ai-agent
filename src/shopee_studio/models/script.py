"""Scriptwriting schemas."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class ScriptHook(BaseModel):
    hook_id: str
    text: str
    visual_cue: str
    duration_sec: float = Field(default=2.0, gt=0)


class SceneScript(BaseModel):
    scene_number: int = Field(ge=1)
    beat_label: str
    voiceover_text: str
    on_screen_text: str = ""
    visual_direction: str = ""
    duration_sec: float = Field(gt=0)
    suggested_shot_purpose: str = "product_showcase"


class CTAVariation(BaseModel):
    cta_id: str
    text: str
    platform_fit: str = "all"


class VideoScript(BaseModel):
    version: int = Field(default=1, ge=1)
    language: str = "id"
    hooks: List[ScriptHook] = Field(default_factory=list)
    selected_hook_id: str = ""
    scenes: List[SceneScript] = Field(default_factory=list)
    cta_variations: List[CTAVariation] = Field(default_factory=list)
    full_voiceover_text: str = ""
    estimated_duration_sec: float = Field(default=0.0, ge=0)
