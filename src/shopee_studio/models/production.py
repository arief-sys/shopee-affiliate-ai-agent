"""Captions, social packaging, and automated QA report schemas."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, model_validator

from shopee_studio.models.common import PlatformTarget


class CaptionWord(BaseModel):
    word: str
    start_sec: float = Field(ge=0)
    end_sec: float = Field(gt=0)
    highlight: bool = False


class CaptionCue(BaseModel):
    cue_id: int = Field(ge=1)
    text: str
    start_sec: float = Field(ge=0)
    end_sec: float = Field(gt=0)
    words: List[CaptionWord] = Field(default_factory=list)


class OnScreenCaptionTrack(BaseModel):
    language: str = "id"
    mobile_safe_zone: str = "bottom_margin_20pct"
    cues: List[CaptionCue] = Field(default_factory=list)
    ass_path: Optional[str] = None


class SocialPostCopy(BaseModel):
    platform: PlatformTarget
    opening_line: str
    description: str
    benefits: List[str] = Field(default_factory=list)
    cta: str
    hashtags: List[str] = Field(default_factory=list)
    affiliate_disclosure: str
    thumbnail_concept: str = ""


class SocialPackagingBundle(BaseModel):
    posts: List[SocialPostCopy] = Field(default_factory=list)


class VideoQualityMetrics(BaseModel):
    width: int = 0
    height: int = 0
    fps: float = 0.0
    duration_sec: float = 0.0
    video_codec: str = ""
    audio_codec: str = ""
    aspect_ratio: str = ""
    black_frames_detected: bool = False
    corrupt_media: bool = False
    visual_consistency_ok: bool = True


class AudioQualityMetrics(BaseModel):
    audio_present: bool = False
    clipping_detected: bool = False
    excessive_silence: bool = False
    sync_ok: bool = False
    intelligibility_ok: bool = False
    integrated_lufs: Optional[float] = None


class ContentQualityMetrics(BaseModel):
    script_accuracy_ok: bool = False
    product_facts_verified: bool = False
    caption_accuracy_ok: bool = False
    cta_valid: bool = False
    affiliate_disclosure_present: bool = False
    visual_authenticity_ok: bool = False


class QualityReport(BaseModel):
    video: VideoQualityMetrics
    audio: AudioQualityMetrics
    content: ContentQualityMetrics
    critical_failures: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    export_ready: bool = False

    @model_validator(mode="after")
    def enforce_export_gate(self) -> "QualityReport":
        computed_failures: List[str] = []
        if self.video.corrupt_media:
            computed_failures.append("Video media is corrupt.")
        if self.video.black_frames_detected:
            computed_failures.append("Black frames detected.")
        if not self.audio.audio_present:
            computed_failures.append("Audio stream missing.")
        if self.audio.clipping_detected:
            computed_failures.append("Audio clipping detected.")
        if not self.content.product_facts_verified:
            computed_failures.append("Product facts not verified.")
        if not self.content.affiliate_disclosure_present:
            computed_failures.append("Affiliate disclosure missing.")
        if not self.content.visual_authenticity_ok:
            computed_failures.append("Visual authenticity check failed.")

        for msg in computed_failures:
            if msg not in self.critical_failures:
                self.critical_failures.append(msg)

        if self.critical_failures:
            self.export_ready = False
        return self
