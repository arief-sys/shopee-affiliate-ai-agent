"""Abstract base contracts for Voice, Video Engine, and AI Media providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field

from shopee_studio.models.audio import VoiceProfile
from shopee_studio.models.common import IntegrationStatus


class ProviderCapability(BaseModel):
    provider_id: str
    display_name: str
    category: str  # voice | video_engine | media_generation
    license: str
    isolated_out_of_process: bool = False
    commercial_safe: bool = True
    requires_spend_approval: bool = False
    supported_languages: List[str] = Field(default_factory=list)
    mcp_server: Optional[str] = None
    env_var: Optional[str] = None


class ProviderHealth(BaseModel):
    provider_id: str
    status: IntegrationStatus
    ready: bool
    detail: str


class BaseProvider(ABC):
    def __init__(self, capability: ProviderCapability, declared_status: IntegrationStatus) -> None:
        self.capability = capability
        self.declared_status = declared_status

    @abstractmethod
    def check_health(self) -> ProviderHealth:
        """Return honest runtime readiness without claiming unverified connectivity."""


class VoiceProvider(BaseProvider, ABC):
    """VoiceProvider abstraction: GeminiTTS, ElevenLabs, VoiceStudio, OfflineDraft."""

    def synthesize(self, text: str, output_wav: str, language: str = "id") -> str:
        profile = VoiceProfile(
            profile_id=f"default_{language}",
            provider=self.capability.provider_id,
            voice_name="Kore" if self.capability.provider_id == "gemini_tts" else "default",
            language=language,
        )
        return str(self.synthesize_to_wav(text, Path(output_wav), profile))

    def synthesize_to_wav(
        self,
        text: str,
        output_wav: Path,
        voice_profile: VoiceProfile,
        *,
        allow_non_commercial: bool = False,
        target_duration_sec: float = 2.0,
    ) -> Path:
        raise NotImplementedError(
            f"{self.capability.provider_id} synthesis is not configured."
        )


class VideoEngineProvider(BaseProvider, ABC):
    """Video engine abstraction: FFmpeg, HyperFrames, OpenMotion, OpenMontage."""

    def render(self, project_dir: str, output_mp4: str) -> str:
        raise NotImplementedError(
            f"{self.capability.provider_id} rendering is scheduled for Phase 5."
        )


class MediaGenerationProvider(BaseProvider, ABC):
    """Optional AI media / cloud editor provider abstraction."""

    def generate(self, prompt: str, output_path: str, reference_images: List[str] | None = None) -> str:
        raise NotImplementedError(
            f"{self.capability.provider_id} generation is scheduled for Phase 6."
        )
