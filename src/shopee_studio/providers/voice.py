"""Voice provider adapters (Phase 1 contracts + honest health checks)."""

from __future__ import annotations

import os

from shopee_studio.models.common import IntegrationStatus
from shopee_studio.providers.base import ProviderCapability, ProviderHealth, VoiceProvider


class GeminiTTSProvider(VoiceProvider):
    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="gemini_tts",
                display_name="Google AI Studio / Gemini TTS",
                category="voice",
                license="Proprietary API",
                isolated_out_of_process=False,
                commercial_safe=True,
                supported_languages=["id", "en"],
                env_var="GEMINI_API_KEY",
            ),
            IntegrationStatus.REQUIRES_AUTHENTICATION,
        )

    def check_health(self) -> ProviderHealth:
        has_key = bool(os.environ.get("GEMINI_API_KEY"))
        if has_key:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_NOT_VERIFIED,
                ready=False,
                detail="GEMINI_API_KEY is set; install google-genai>=3.8.0 and run Phase 3 synthesis test.",
            )
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.REQUIRES_AUTHENTICATION,
            ready=False,
            detail="GEMINI_API_KEY is not set in environment.",
        )


class ElevenLabsProvider(VoiceProvider):
    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="elevenlabs",
                display_name="ElevenLabs Hosted MCP",
                category="voice",
                license="Proprietary SaaS",
                isolated_out_of_process=False,
                commercial_safe=True,
                requires_spend_approval=True,
                supported_languages=["id", "en"],
                mcp_server="elevenlabs_elevenlabs",
                env_var="ELEVENLABS_API_KEY",
            ),
            IntegrationStatus.INSTALLED_NOT_VERIFIED,
        )

    def check_health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.INSTALLED_NOT_VERIFIED,
            ready=False,
            detail="Antigravity MCP plugin installed (275 schemas); verify OAuth sign-in & credits before Phase 3.",
        )


class VoiceStudioProvider(VoiceProvider):
    """Strict out-of-process adapter for AGPL-3.0 VoiceStudio."""

    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="voicestudio",
                display_name="VoiceStudio (Local AGPL-3.0 Isolated)",
                category="voice",
                license="AGPL-3.0",
                isolated_out_of_process=True,
                commercial_safe=False,
                supported_languages=["id", "en"],
                env_var="VOICESTUDIO_BASE_URL",
            ),
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
        )

    def check_health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            ready=False,
            detail=(
                "Not installed. Must run strictly out-of-process (AGPL-3.0) and verify model weight licenses "
                "(e.g. CC-BY-NC) before commercial use."
            ),
        )
