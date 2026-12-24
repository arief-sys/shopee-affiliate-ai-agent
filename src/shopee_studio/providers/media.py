"""Optional AI media and cloud editor provider adapters + registry loader."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

from shopee_studio.models.common import IntegrationStatus
from shopee_studio.providers.base import BaseProvider, MediaGenerationProvider, ProviderCapability, ProviderHealth
from shopee_studio.providers.video import FFmpegEngine, HyperFramesEngine, OpenMontageEngine, OpenMotionEngine
from shopee_studio.providers.voice import ElevenLabsProvider, GeminiTTSProvider, VoiceStudioProvider

DEFAULT_PROVIDERS_CONFIG = Path(__file__).resolve().parents[3] / "config" / "providers.json"


class _DeclarativeMediaProvider(MediaGenerationProvider):
    def __init__(
        self,
        provider_id: str,
        display_name: str,
        license_name: str,
        declared_status: IntegrationStatus,
        detail: str,
        *,
        isolated_out_of_process: bool = False,
        commercial_safe: bool = True,
        requires_spend_approval: bool = True,
        mcp_server: str | None = None,
        env_var: str | None = None,
    ) -> None:
        super().__init__(
            ProviderCapability(
                provider_id=provider_id,
                display_name=display_name,
                category="media_generation",
                license=license_name,
                isolated_out_of_process=isolated_out_of_process,
                commercial_safe=commercial_safe,
                requires_spend_approval=requires_spend_approval,
                mcp_server=mcp_server,
                env_var=env_var,
            ),
            declared_status,
        )
        self._detail = detail

    def check_health(self) -> ProviderHealth:
        if self.capability.env_var and os.environ.get(self.capability.env_var):
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_NOT_VERIFIED,
                ready=False,
                detail=f"{self.capability.env_var} present; live test pending in Phase 6.",
            )
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=self.declared_status,
            ready=False,
            detail=self._detail,
        )


class GeminiOmniProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "gemini_omni",
            "Gemini Omni 1.2 Flash",
            "Proprietary API",
            IntegrationStatus.REQUIRES_PAID_API,
            "Requires GEMINI_API_KEY (paid tier) and google-genai>=3.8.0.",
            env_var="GEMINI_API_KEY",
        )


class KlingAIProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "kling_ai",
            "Kling AI",
            "Proprietary SaaS",
            IntegrationStatus.REQUIRES_AUTHENTICATION,
            "Plugin installed (19 tools); waiting on Antigravity OAuth sign-in + credits.",
            mcp_server="kling-ai_kling-ai",
        )


class FlexClipProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "flexclip",
            "FlexClip MCP",
            "Proprietary SaaS",
            IntegrationStatus.INSTALLED_NOT_VERIFIED,
            "Pre-installed MCP (72 schemas); verify browser login via editor_status in Phase 6.",
            isolated_out_of_process=True,
            requires_spend_approval=False,
            mcp_server="flexclip",
        )


class InVideoProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "invideo",
            "InVideo MCP",
            "Proprietary SaaS",
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            "Optional remote MCP (https://mcp.invideo.io/mcp) requiring OAuth & paid plan.",
            mcp_server="invideo",
        )


class HeyGenProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "heygen",
            "HeyGen",
            "Proprietary SaaS",
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            "Optional REST v3 / remote MCP integration for avatar clips.",
            env_var="HEYGEN_API_KEY",
        )


class WanProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "wan",
            "Alibaba Wan (DashScope)",
            "Proprietary API / Open Weights",
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            "Optional DashScope REST adapter requiring DASHSCOPE_API_KEY.",
            env_var="DASHSCOPE_API_KEY",
        )


class DreaminaProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "dreamina",
            "Dreamina (ByteDance / CapCut)",
            "Proprietary SaaS",
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            "Low-priority optional third-party bridge; no official Antigravity MCP verified.",
            isolated_out_of_process=True,
            commercial_safe=False,
            env_var="DREAMINA_API_TOKEN",
        )


class ProviderRegistry:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = Path(config_path) if config_path else DEFAULT_PROVIDERS_CONFIG
        self.config: Dict[str, Any] = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.providers: Dict[str, BaseProvider] = {
            p.capability.provider_id: p
            for p in [
                GeminiTTSProvider(),
                ElevenLabsProvider(),
                VoiceStudioProvider(),
                FFmpegEngine(),
                HyperFramesEngine(),
                OpenMotionEngine(),
                OpenMontageEngine(),
                GeminiOmniProvider(),
                KlingAIProvider(),
                FlexClipProvider(),
                InVideoProvider(),
                HeyGenProvider(),
                WanProvider(),
                DreaminaProvider(),
            ]
        }

    def list_providers(self) -> List[BaseProvider]:
        return list(self.providers.values())

    def get(self, provider_id: str) -> BaseProvider:
        if provider_id not in self.providers:
            raise KeyError(f"Unknown provider_id: {provider_id}")
        return self.providers[provider_id]

    def check_all_health(self) -> List[ProviderHealth]:
        return [p.check_health() for p in self.providers.values()]
