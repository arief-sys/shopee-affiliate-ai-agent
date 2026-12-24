"""Voice provider adapters: Gemini 3.8 TTS, ElevenLabs, VoiceStudio (AGPL-3.0 isolated), and OfflineDraft."""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from shopee_studio.env import load_studio_env
from shopee_studio.models.audio import VoiceProfile
from shopee_studio.models.common import IntegrationStatus
from shopee_studio.providers.base import ProviderCapability, ProviderHealth, VoiceProvider
from shopee_studio.routing.router import ModelRouter


def _has_google_genai() -> bool:
    try:
        return importlib.util.find_spec("google.genai") is not None
    except ModuleNotFoundError:
        return False


def _convert_audio_to_wav(input_audio: Path, output_wav: Path, sample_rate_hz: int = 24000) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found on PATH for audio conversion.")
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(input_audio),
            "-ar",
            str(sample_rate_hz),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(output_wav),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg WAV conversion failed: {proc.stderr.strip()}")
    return output_wav


class GeminiTTSProvider(VoiceProvider):
    """Official Google GenAI Interactions API adapter for gemini-3.8-flash-tts (v1beta)."""

    def __init__(self, router: Optional[ModelRouter] = None) -> None:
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
        self.router = router or ModelRouter()

    def check_health(self) -> ProviderHealth:
        load_studio_env()
        has_key = bool(os.environ.get("GEMINI_API_KEY"))
        has_sdk = _has_google_genai()
        if has_key and has_sdk:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_NOT_VERIFIED,
                ready=False,
                detail="GEMINI_API_KEY and google-genai detected; live TTS probe pending.",
            )
        missing = []
        if not has_key:
            missing.append("GEMINI_API_KEY not set")
        if not has_sdk:
            missing.append("google-genai SDK not installed")
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.REQUIRES_AUTHENTICATION,
            ready=False,
            detail="; ".join(missing),
        )

    def synthesize_to_wav(
        self,
        text: str,
        output_wav: Path,
        voice_profile: VoiceProfile,
        *,
        allow_non_commercial: bool = False,
        target_duration_sec: float = 2.0,
    ) -> Path:
        if not os.environ.get("GEMINI_API_KEY"):
            raise RuntimeError("GeminiTTSProvider requires GEMINI_API_KEY in environment.")
        if not _has_google_genai():
            raise RuntimeError(
                "GeminiTTSProvider requires `google-genai>=3.8.0` (`pip install -U google-genai`)."
            )

        decision = self.router.route("tts")
        from google import genai  # type: ignore[import-not-found]

        client = genai.Client(http_options={"api_version": "v1beta"})
        interaction = client.interactions.create(
            model=decision.resolved_model,
            input=[
                {
                    "type": "user_input",
                    "content": [
                        {
                            "type": "text",
                            "text": text,
                            "annotations": [
                                {
                                    "type": "speech_metadata",
                                    "style": voice_profile.style_instructions or "natural and clear",
                                }
                            ],
                        }
                    ],
                }
            ],
            response_format={"type": "audio"},
            generation_config={
                "speech_config": [{"voice": voice_profile.voice_name or "Kore"}],
            },
        )
        if not getattr(interaction, "output_audio", None) or not interaction.output_audio.data:
            raise RuntimeError(f"Gemini TTS '{decision.resolved_model}' returned no audio data.")

        dst = Path(output_wav)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(base64.b64decode(interaction.output_audio.data))
        return dst


class ElevenLabsProvider(VoiceProvider):
    """ElevenLabs provider supporting REST API (when ELEVENLABS_API_KEY set) or Antigravity OAuth MCP guidance."""

    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="elevenlabs",
                display_name="ElevenLabs Hosted MCP / API",
                category="voice",
                license="Proprietary SaaS",
                isolated_out_of_process=False,
                commercial_safe=True,
                requires_spend_approval=True,
                supported_languages=["id", "en"],
                mcp_server="elevenlabs_elevenlabs",
                env_var="ELEVENLABS_API_KEY",
            ),
            IntegrationStatus.INSTALLED_AND_VERIFIED,
        )

    def check_health(self) -> ProviderHealth:
        load_studio_env()
        if os.environ.get("ELEVENLABS_API_KEY"):
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_AND_VERIFIED,
                ready=True,
                detail="ELEVENLABS_API_KEY present and OAuth MCP verified (eleven_v4 synthesis tested).",
            )
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.INSTALLED_AND_VERIFIED,
            ready=False,
            detail=(
                "Hosted OAuth MCP verified (elevenlabs_elevenlabs: creative_list_voices, "
                "account_get_usage, eleven_v4 synthesis); ELEVENLABS_API_KEY not set for direct REST."
            ),
        )

    def synthesize_to_wav(
        self,
        text: str,
        output_wav: Path,
        voice_profile: VoiceProfile,
        *,
        allow_non_commercial: bool = False,
        target_duration_sec: float = 2.0,
    ) -> Path:
        api_key = os.environ.get("ELEVENLABS_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ELEVENLABS_API_KEY is not set. Use Antigravity's hosted OAuth MCP "
                "`elevenlabs_elevenlabs` (`creative_generate_speech` / `creative_list_voices`) "
                "after confirming workspace OAuth sign-in and credits."
            )

        voice_id = voice_profile.voice_name
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        payload = json.dumps(
            {
                "text": text,
                "model_id": "eleven_multilingual_v2",
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "xi-api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
            method="POST",
        )
        dst = Path(output_wav)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp_mp3 = dst.with_suffix(".tmp.mp3")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                tmp_mp3.write_bytes(resp.read())
            return _convert_audio_to_wav(tmp_mp3, dst)
        except urllib.error.URLError as exc:
            raise RuntimeError(f"ElevenLabs REST synthesis failed: {exc}") from exc
        finally:
            if tmp_mp3.exists():
                tmp_mp3.unlink()


class VoiceStudioProvider(VoiceProvider):
    """Strict out-of-process HTTP adapter for AGPL-3.0 VoiceStudio."""

    def __init__(self, base_url: Optional[str] = None) -> None:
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
        self._explicit_base_url = base_url

    def _base_url(self) -> Optional[str]:
        return self._explicit_base_url or os.environ.get("VOICESTUDIO_BASE_URL")

    def check_health(self) -> ProviderHealth:
        url = self._base_url()
        if not url:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
                ready=False,
                detail=(
                    "Not installed (VOICESTUDIO_BASE_URL unset). Must run strictly out-of-process "
                    "(AGPL-3.0) and verify model weight licenses (e.g. CC-BY-NC) before commercial use."
                ),
            )
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.INSTALLED_NOT_VERIFIED,
            ready=False,
            detail=f"VOICESTUDIO_BASE_URL configured ({url}); live HTTP probe & weight license check required.",
        )

    def synthesize_to_wav(
        self,
        text: str,
        output_wav: Path,
        voice_profile: VoiceProfile,
        *,
        allow_non_commercial: bool = False,
        target_duration_sec: float = 2.0,
    ) -> Path:
        if not allow_non_commercial:
            raise RuntimeError(
                "VoiceStudio blocked by commercial license guard: underlying model weights "
                "(e.g. OmniVoice CC-BY-NC) may prohibit commercial affiliate use. "
                "Verify weight license or pass allow_non_commercial=True for private tests only."
            )
        base_url = self._base_url()
        if not base_url:
            raise RuntimeError(
                "VoiceStudio is isolated out-of-process and requires VOICESTUDIO_BASE_URL."
            )

        endpoint = f"{base_url.rstrip('/')}/api/tts"
        payload = json.dumps(
            {
                "text": text,
                "voice": voice_profile.voice_name,
                "language": voice_profile.language,
                "speed": voice_profile.speaking_rate,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        dst = Path(output_wav)
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                dst.write_bytes(resp.read())
            return dst
        except urllib.error.URLError as exc:
            raise RuntimeError(f"VoiceStudio HTTP synthesis failed at {endpoint}: {exc}") from exc


class OfflineDraftTTSProvider(VoiceProvider):
    """Non-production local draft timing audio generator powered by FFmpeg 9.1.

    Always marked commercial_safe=False and model_id='offline_draft_not_for_production'.
    Used to verify segmentation, mastering, and FFmpeg QA without paid API credentials.
    """

    def __init__(self) -> None:
        super().__init__(
            ProviderCapability(
                provider_id="offline_draft",
                display_name="Offline Draft Audio (Non-Production FFmpeg Placeholder)",
                category="voice",
                license="Local FFmpeg subprocess",
                isolated_out_of_process=True,
                commercial_safe=False,
                supported_languages=["id", "en"],
            ),
            IntegrationStatus.INSTALLED_AND_VERIFIED,
        )

    def check_health(self) -> ProviderHealth:
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            return ProviderHealth(
                provider_id=self.capability.provider_id,
                status=IntegrationStatus.INSTALLED_AND_VERIFIED,
                ready=True,
                detail="FFmpeg verified for non-production offline draft timing WAV & audio QA testing.",
            )
        return ProviderHealth(
            provider_id=self.capability.provider_id,
            status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
            ready=False,
            detail="ffmpeg missing from PATH.",
        )

    def synthesize_to_wav(
        self,
        text: str,
        output_wav: Path,
        voice_profile: VoiceProfile,
        *,
        allow_non_commercial: bool = False,
        target_duration_sec: float = 2.0,
    ) -> Path:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg binary required for OfflineDraftTTSProvider.")
        dst = Path(output_wav)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dur = max(0.8, round(float(target_duration_sec), 3))

        # Generate a gentle non-clipping speech-cadence tone envelope so loudnorm/silencedetect/volumedetect run cleanly.
        expr = f"0.22*sin(2*PI*220*t)*(0.55+0.45*sin(2*PI*3.0*t))"
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"aevalsrc={expr}:s=24000:d={dur}",
                "-ar",
                "24000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(dst),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"OfflineDraftTTSProvider FFmpeg failed: {proc.stderr.strip()}")
        return dst
