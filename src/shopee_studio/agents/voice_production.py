"""Voice Production Agent — manages voice profiles, TTS narration, mastering, and audio QA."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.audio.processor import (
    analyze_audio_quality,
    apply_pronunciation_hints,
    cleanup_and_master_wav,
    concat_wav_segments,
    probe_wav_info,
)
from shopee_studio.models.audio import AudioQualityReport, AudioSegment, VoiceoverMetadata, VoiceProfile
from shopee_studio.models.script import VideoScript
from shopee_studio.providers.voice import (
    ElevenLabsProvider,
    GeminiTTSProvider,
    OfflineDraftTTSProvider,
    VoiceStudioProvider,
)

DEFAULT_VOICES_CONFIG = Path(__file__).resolve().parents[3] / "config" / "voices.json"


def load_voices_config(config_path: Path | None = None) -> Dict:
    path = Path(config_path) if config_path else DEFAULT_VOICES_CONFIG
    return json.loads(path.read_text(encoding="utf-8"))


def load_voice_profiles(config_path: Path | None = None) -> Dict[str, VoiceProfile]:
    cfg = load_voices_config(config_path)
    return {
        pid: VoiceProfile.model_validate(pdata)
        for pid, pdata in cfg.get("profiles", {}).items()
    }


def get_voice_profile(profile_id: str, config_path: Path | None = None) -> VoiceProfile:
    profiles = load_voice_profiles(config_path)
    if profile_id not in profiles:
        raise KeyError(f"Unknown voice profile '{profile_id}'. Valid: {sorted(profiles.keys())}")
    return profiles[profile_id]


class VoiceProductionInput(BaseModel):
    script: VideoScript
    output_dir: str
    profile_id: str = "id_warm_narrator"
    provider_mode: str = "auto"  # auto | gemini | elevenlabs | voicestudio | offline_draft
    pause_sec: float = Field(default=0.25, ge=0.0, le=2.0)
    allow_non_commercial: bool = False


class VoiceProductionOutput(BaseModel):
    voiceover_wav_path: str
    metadata_path: str
    quality_report_path: str
    metadata: VoiceoverMetadata
    quality_report: AudioQualityReport


class VoiceProductionAgent(BaseAgent):
    """Generates narration WAV master, metadata JSON, and real FFmpeg audio QA report."""

    def __init__(self, voices_config_path: Path | None = None) -> None:
        self.contract = AgentRegistry().get("voice_production")
        self.voices_config_path = voices_config_path or DEFAULT_VOICES_CONFIG
        self.providers = {
            "gemini_tts": GeminiTTSProvider(),
            "elevenlabs": ElevenLabsProvider(),
            "voicestudio": VoiceStudioProvider(),
            "offline_draft": OfflineDraftTTSProvider(),
        }

    def _select_provider_key(self, mode: str, profile: VoiceProfile) -> str:
        norm = mode.lower().strip()
        if norm == "offline_draft":
            return "offline_draft"
        if norm == "gemini":
            return "gemini_tts"
        if norm == "elevenlabs":
            return "elevenlabs"
        if norm == "voicestudio":
            return "voicestudio"
        if norm != "auto":
            raise ValueError(
                f"Invalid provider_mode '{mode}'. Valid: auto, gemini, elevenlabs, voicestudio, offline_draft"
            )
        if profile.provider == "gemini_tts" and self.providers["gemini_tts"].check_health().status.value == "Installed but not verified":
            return "gemini_tts"
        if profile.provider == "elevenlabs" and self.providers["elevenlabs"].check_health().status.value == "Installed but not verified":
            return "elevenlabs"
        if profile.provider == "offline_draft":
            return "offline_draft"
        # Auto mode falls back honestly to offline_draft ONLY if explicitly requested; otherwise return configured provider so caller sees clear auth error.
        return profile.provider

    def run(self, payload: VoiceProductionInput) -> VoiceProductionOutput:
        cfg = load_voices_config(self.voices_config_path)
        profile = get_voice_profile(payload.profile_id, self.voices_config_path)
        glossary = cfg.get("pronunciation_glossary", {}).get(payload.script.language, {})
        sample_rate_hz = int(cfg.get("default_sample_rate_hz", 24000))
        channels = int(cfg.get("default_channels", 1))
        target_lufs = float(cfg.get("default_target_lufs", -16.0))

        provider_key = self._select_provider_key(payload.provider_mode, profile)
        provider = self.providers[provider_key]

        out_dir = Path(payload.output_dir)
        seg_dir = out_dir / "segments"
        seg_dir.mkdir(parents=True, exist_ok=True)

        segment_paths: List[Path] = []
        for idx, scene in enumerate(payload.script.scenes, start=1):
            seg_wav = seg_dir / f"scene_{scene.scene_number:02d}.wav"
            # Apply pronunciation hints ONLY for synthesis; preserve verbatim text in metadata!
            tts_text = apply_pronunciation_hints(scene.voiceover_text, glossary)
            provider.synthesize_to_wav(
                tts_text,
                seg_wav,
                profile,
                allow_non_commercial=payload.allow_non_commercial,
                target_duration_sec=scene.duration_sec,
            )
            segment_paths.append(seg_wav)

        raw_joined = out_dir / "voiceover_raw.wav"
        spans = concat_wav_segments(
            segment_paths,
            raw_joined,
            pause_sec=payload.pause_sec,
            sample_rate_hz=sample_rate_hz,
            channels=channels,
        )

        master_wav = out_dir / "voiceover.wav"
        cleanup_and_master_wav(
            raw_joined,
            master_wav,
            sample_rate_hz=sample_rate_hz,
            channels=channels,
            target_lufs=target_lufs,
        )
        if raw_joined.exists():
            raw_joined.unlink()

        wav_info = probe_wav_info(master_wav)
        qa_report = analyze_audio_quality(master_wav)

        segments_meta = [
            AudioSegment(
                segment_index=idx,
                scene_number=scene.scene_number,
                text=scene.voiceover_text,  # verbatim original script text preserved
                start_sec=span[0],
                end_sec=span[1],
                wav_path=str(seg_path),
            )
            for idx, (scene, seg_path, span) in enumerate(
                zip(payload.script.scenes, segment_paths, spans), start=1
            )
        ]

        model_id = (
            "offline_draft_not_for_production"
            if provider_key == "offline_draft"
            else ("gemini-3.8-flash-tts" if provider_key == "gemini_tts" else provider_key)
        )
        metadata = VoiceoverMetadata(
            version=1,
            provider=provider_key,
            model_id=model_id,
            voice_profile=profile,
            output_wav_path=str(master_wav),
            sample_rate_hz=wav_info["sample_rate_hz"] or sample_rate_hz,
            channels=wav_info["channels"] or channels,
            duration_sec=wav_info["duration_sec"],
            script_version=payload.script.version,
            segments=segments_meta,
        )

        metadata_path = out_dir / "voiceover_metadata.json"
        qa_path = out_dir / "audio_quality_report.json"
        metadata_path.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")
        qa_path.write_text(qa_report.model_dump_json(indent=2), encoding="utf-8")

        return VoiceProductionOutput(
            voiceover_wav_path=str(master_wav),
            metadata_path=str(metadata_path),
            quality_report_path=str(qa_path),
            metadata=metadata,
            quality_report=qa_report,
        )
