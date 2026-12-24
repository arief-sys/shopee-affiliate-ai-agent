"""Optional AI media and cloud editor provider adapters + registry loader."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from shopee_studio.models.common import IntegrationStatus, MediaOrigin
from shopee_studio.providers.base import BaseProvider, MediaGenerationProvider, ProviderCapability, ProviderHealth
from shopee_studio.providers.video import FFmpegEngine, HyperFramesEngine, OpenMontageEngine, OpenMotionEngine
from shopee_studio.providers.voice import ElevenLabsProvider, GeminiTTSProvider, VoiceStudioProvider

DEFAULT_PROVIDERS_CONFIG = Path(__file__).resolve().parents[3] / "config" / "providers.json"
DEFAULT_MEDIA_FALLBACK_CHAIN: List[str] = [
    "dreamina",
    "kling_ai",
    "gemini_omni",
    "flexclip",
    "wan",
    "heygen",
    "invideo",
]
_DEFAULT_SYNTHETIC_DISCLOSURE = (
    "Visual pendukung ini dihasilkan secara sintetis oleh AI (synthetic_ai_media) "
    "dan tidak menggantikan bukti fisik produk asli."
)
_MCP_TOOL_HINTS: Dict[str, Dict[str, str]] = {
    "dreamina": {"image": "generate_image", "video": "generate_video"},
    "kling_ai": {"image": "text_to_image", "video": "text_to_video"},
    "flexclip": {"image": "generate_image", "video": "generate_video"},
}
_DEFAULT_MODEL_IDS: Dict[str, Dict[str, str]] = {
    "dreamina": {"image": "seedream_default", "video": "seedance_2.6"},
    "kling_ai": {"image": "kling_image_default", "video": "kling_video_default"},
    "gemini_omni": {"image": "gemini-4-image", "video": "gemini-omni-1.2-flash"},
    "flexclip": {"image": "flexclip_mcp", "video": "flexclip_mcp"},
    "wan": {"image": "wan_dashscope", "video": "wan_dashscope"},
    "heygen": {"image": "heygen_avatar", "video": "heygen_avatar"},
    "invideo": {"image": "invideo_mcp", "video": "invideo_mcp"},
}


class MediaGenerationRequest(BaseModel):
    project_slug: str
    prompt: str
    modality: Literal["image", "video"] = "video"
    aspect_ratio: str = "9:16"
    duration_sec: float = Field(default=5.0, gt=0)
    preferred_provider: Optional[str] = None
    reference_image_path: Optional[str] = None
    spend_approved: bool = False
    storyboard_approved: bool = False
    depicts_product: bool = False


class MediaGenerationRecord(BaseModel):
    provider_id: str
    model_id: str
    status: Literal["planned_mcp", "blocked_approval", "unavailable", "completed"]
    media_origin: MediaOrigin = MediaOrigin.SYNTHETIC_AI_MEDIA
    synthetic_disclosure: str = _DEFAULT_SYNTHETIC_DISCLOSURE
    fallback_chain_tried: List[str] = Field(default_factory=list)
    fallback_reason: Optional[str] = None
    mcp_server: Optional[str] = None
    mcp_tool_hint: Optional[str] = None
    spend_approved: bool = False
    output_path: Optional[str] = None
    external_task_id: Optional[str] = None
    created_at_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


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
        if self.declared_status == IntegrationStatus.INSTALLED_AND_VERIFIED:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=self.declared_status,
                ready=True,
                detail=self._detail,
            )
        if self.capability.env_var and os.environ.get(self.capability.env_var):
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_NOT_VERIFIED,
                ready=False,
                detail=f"{self.capability.env_var} present; live test pending.",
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
            IntegrationStatus.INSTALLED_AND_VERIFIED,
            "Verified OAuth MCP (kling-ai_kling-ai); credits required for paid generation.",
            mcp_server="kling-ai_kling-ai",
        )


class FlexClipProvider(_DeclarativeMediaProvider):
    def __init__(self) -> None:
        super().__init__(
            "flexclip",
            "FlexClip MCP",
            "Proprietary SaaS",
            IntegrationStatus.INSTALLED_NOT_VERIFIED,
            "Pre-installed MCP (72 schemas); live editor_status returned EDITOR_NOT_CONNECTED (awaiting browser tab/login).",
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
            IntegrationStatus.INSTALLED_AND_VERIFIED,
            "Verified official OAuth MCP (dreamina_dreamina); list_models confirmed Seedance 2.6, Veo 3.1, Wan 3.0.",
            isolated_out_of_process=False,
            commercial_safe=True,
            mcp_server="dreamina_dreamina",
        )


class MediaProviderOrchestrator:
    """Selects a ready AI media provider with fallback logging and human approval enforcement."""

    def __init__(
        self,
        registry: ProviderRegistry | None = None,
        fallback_chain: List[str] | None = None,
    ) -> None:
        self.registry = registry or ProviderRegistry()
        self.fallback_chain = list(fallback_chain or DEFAULT_MEDIA_FALLBACK_CHAIN)

    def _ordered_candidates(self, preferred_provider: Optional[str]) -> List[str]:
        ordered: List[str] = []
        if preferred_provider:
            ordered.append(preferred_provider)
        for pid in self.fallback_chain:
            if pid not in ordered:
                ordered.append(pid)
        return ordered

    def _persist_record(self, output_dir: Path, record: MediaGenerationRecord) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        meta_path = output_dir / "generation_metadata.json"
        existing: List[Dict[str, Any]] = []
        if meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    existing = loaded
                elif isinstance(loaded, dict):
                    existing = [loaded]
            except json.JSONDecodeError:
                existing = []
        existing.append(record.model_dump(mode="json"))
        meta_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")

    def plan_generation(
        self,
        request: MediaGenerationRequest,
        output_dir: Optional[Path] = None,
    ) -> MediaGenerationRecord:
        candidates = self._ordered_candidates(request.preferred_provider)
        tried: List[str] = []
        reasons: List[str] = []
        chosen: Optional[BaseProvider] = None

        for pid in candidates:
            tried.append(pid)
            try:
                provider = self.registry.get(pid)
            except KeyError:
                reasons.append(f"{pid}: unknown provider_id")
                continue
            health = provider.check_health()
            if health.ready:
                chosen = provider
                break
            reasons.append(f"{pid}: {health.detail}")

        fallback_reason = "; ".join(reasons) if reasons else None

        if chosen is None:
            record = MediaGenerationRecord(
                provider_id="none",
                model_id="unavailable",
                status="unavailable",
                media_origin=MediaOrigin.SYNTHETIC_AI_MEDIA,
                synthetic_disclosure=_DEFAULT_SYNTHETIC_DISCLOSURE,
                fallback_chain_tried=tried,
                fallback_reason=fallback_reason or "No ready AI media provider available.",
                spend_approved=request.spend_approved,
            )
        else:
            pid = chosen.capability.provider_id
            model_id = _DEFAULT_MODEL_IDS.get(pid, {}).get(request.modality, pid)
            tool_hint = _MCP_TOOL_HINTS.get(pid, {}).get(request.modality)

            if chosen.capability.requires_spend_approval and not request.spend_approved:
                block_msg = (
                    f"Spend approval required before invoking paid provider '{pid}'. "
                    "Re-run with spend_approved=True after operator confirmation."
                )
                record = MediaGenerationRecord(
                    provider_id=pid,
                    model_id=model_id,
                    status="blocked_approval",
                    media_origin=MediaOrigin.SYNTHETIC_AI_MEDIA,
                    synthetic_disclosure=_DEFAULT_SYNTHETIC_DISCLOSURE,
                    fallback_chain_tried=tried,
                    fallback_reason=(f"{fallback_reason}; {block_msg}" if fallback_reason else block_msg),
                    mcp_server=chosen.capability.mcp_server,
                    mcp_tool_hint=tool_hint,
                    spend_approved=False,
                )
            elif request.depicts_product and not request.storyboard_approved:
                block_msg = (
                    "STORYBOARD_APPROVAL required before generating synthetic_ai_media "
                    "that depicts the product."
                )
                record = MediaGenerationRecord(
                    provider_id=pid,
                    model_id=model_id,
                    status="blocked_approval",
                    media_origin=MediaOrigin.SYNTHETIC_AI_MEDIA,
                    synthetic_disclosure=_DEFAULT_SYNTHETIC_DISCLOSURE,
                    fallback_chain_tried=tried,
                    fallback_reason=(f"{fallback_reason}; {block_msg}" if fallback_reason else block_msg),
                    mcp_server=chosen.capability.mcp_server,
                    mcp_tool_hint=tool_hint,
                    spend_approved=request.spend_approved,
                )
            else:
                record = MediaGenerationRecord(
                    provider_id=pid,
                    model_id=model_id,
                    status="planned_mcp",
                    media_origin=MediaOrigin.SYNTHETIC_AI_MEDIA,
                    synthetic_disclosure=_DEFAULT_SYNTHETIC_DISCLOSURE,
                    fallback_chain_tried=tried,
                    fallback_reason=fallback_reason,
                    mcp_server=chosen.capability.mcp_server,
                    mcp_tool_hint=tool_hint,
                    spend_approved=request.spend_approved,
                )

        if output_dir is not None:
            self._persist_record(Path(output_dir), record)
        return record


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
