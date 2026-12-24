"""Audio and voice production schemas."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class VoiceProfile(BaseModel):
    profile_id: str
    provider: str
    voice_name: str
    language: str = "id"
    style_instructions: str = ""
    speaking_rate: float = Field(default=1.0, gt=0.25, le=3.0)


class AudioSegment(BaseModel):
    segment_index: int = Field(ge=1)
    scene_number: int = Field(ge=1)
    text: str
    start_sec: float = Field(ge=0)
    end_sec: float = Field(gt=0)
    wav_path: Optional[str] = None


class VoiceoverMetadata(BaseModel):
    version: int = Field(default=1, ge=1)
    provider: str
    model_id: str
    voice_profile: VoiceProfile
    output_wav_path: str = "voiceover.wav"
    sample_rate_hz: int = 24000
    channels: int = 1
    duration_sec: float = Field(ge=0)
    script_version: int = Field(default=1, ge=1)
    segments: List[AudioSegment] = Field(default_factory=list)


class AudioQualityReport(BaseModel):
    audio_present: bool
    peak_dbfs: Optional[float] = None
    integrated_lufs: Optional[float] = None
    clipping_detected: bool = False
    excessive_silence_detected: bool = False
    issues: List[str] = Field(default_factory=list)
    passed: bool = False
