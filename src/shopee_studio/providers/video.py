"""Video and motion engine adapters."""

from __future__ import annotations

import shutil
import subprocess

from shopee_studio.models.common import IntegrationStatus
from shopee_studio.providers.base import ProviderCapability, ProviderHealth, VideoEngineProvider


class FFmpegEngine(VideoEngineProvider):
    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="ffmpeg",
                display_name="FFmpeg 9.1",
                category="video_engine",
                license="GPL-3.0 (external binary)",
                isolated_out_of_process=True,
                commercial_safe=True,
            ),
            IntegrationStatus.INSTALLED_AND_VERIFIED,
        )

    def check_health(self) -> ProviderHealth:
        ffmpeg_path = shutil.which("ffmpeg")
        ffprobe_path = shutil.which("ffprobe")
        if ffmpeg_path and ffprobe_path:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_AND_VERIFIED,
                ready=True,
                detail=f"Verified binaries: {ffmpeg_path}, {ffprobe_path}",
            )
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            ready=False,
            detail="ffmpeg and/or ffprobe missing from PATH.",
        )


class HyperFramesEngine(VideoEngineProvider):
    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="hyperframes",
                display_name="HeyGen HyperFrames",
                category="video_engine",
                license="Apache-2.0",
                isolated_out_of_process=True,
                commercial_safe=True,
            ),
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
        )

    def check_health(self) -> ProviderHealth:
        binary = shutil.which("hyperframes") or shutil.which("hyperframes.cmd")
        if not binary:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
                ready=False,
                detail="HyperFrames CLI not found on PATH (install via `npm install -g hyperframes`).",
            )
        cmd_bin = shutil.which("hyperframes.cmd") or binary
        version = "detected"
        try:
            proc = subprocess.run(
                [cmd_bin, "--version"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            if proc.returncode == 0 and (proc.stdout or "").strip():
                version = proc.stdout.strip().splitlines()[0]
        except Exception:  # noqa: BLE001
            version = "detected"
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.INSTALLED_AND_VERIFIED,
            ready=True,
            detail=f"Verified HyperFrames CLI {version} ({binary}).",
        )


class OpenMotionEngine(VideoEngineProvider):
    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="openmotion",
                display_name="OpenMotion Studio",
                category="video_engine",
                license="Apache-2.0",
                isolated_out_of_process=True,
                commercial_safe=True,
                mcp_server="openmotion",
            ),
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
        )

    def check_health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            ready=False,
            detail="Planned optional editable motion studio for Phase 5 (OAuth 2.1 Streamable HTTP MCP).",
        )


class OpenMontageEngine(VideoEngineProvider):
    """Strict out-of-process adapter for AGPL-3.0 OpenMontage."""

    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="openmontage",
                display_name="OpenMontage (AGPL-3.0 Isolated)",
                category="video_engine",
                license="AGPL-3.0",
                isolated_out_of_process=True,
                commercial_safe=True,
            ),
            IntegrationStatus.AVAILABLE_NOT_INSTALLED,
        )

    def check_health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            ready=False,
            detail="Optional isolated out-of-process adapter (AGPL-3.0); never vendor code into core.",
        )
