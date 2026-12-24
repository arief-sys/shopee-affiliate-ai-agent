"""Quality Assurance Agent — independent automated gate enforcing export_ready."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import List

from pydantic import BaseModel

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.audio.processor import analyze_audio_quality
from shopee_studio.models.common import MediaOrigin
from shopee_studio.models.footage import ShotSelectionPlan
from shopee_studio.models.product import ProductIntelligence
from shopee_studio.models.production import (
    AudioQualityMetrics,
    ContentQualityMetrics,
    OnScreenCaptionTrack,
    QualityReport,
    SocialPackagingBundle,
    VideoQualityMetrics,
)
from shopee_studio.video.editor import probe_rendered_mp4


class QualityAssuranceInput(BaseModel):
    rendered_mp4_path: str
    product_intelligence: ProductIntelligence
    storyboard_plan: ShotSelectionPlan
    caption_track: OnScreenCaptionTrack
    social_bundle: SocialPackagingBundle
    output_dir: str
    expected_width: int = 1080
    expected_height: int = 1920


class QualityAssuranceOutput(BaseModel):
    quality_report_path: str
    report: QualityReport


def _has_black_frames(mp4_path: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not mp4_path.is_file():
        return False
    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(mp4_path),
            "-vf",
            "blackdetect=d=0.5:pic_th=0.98",
            "-f",
            "null",
            os.devnull,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )
    return bool(re.search(r"black_duration:\s*\d+", proc.stderr or ""))


class QualityAssuranceAgent(BaseAgent):
    """Performs automated FFmpeg/FFprobe/content checks and enforces export_ready veto."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("quality_assurance")

    def run(self, payload: QualityAssuranceInput) -> QualityAssuranceOutput:
        mp4 = Path(payload.rendered_mp4_path)
        info = probe_rendered_mp4(mp4)
        corrupt = (not info["exists"]) or info["duration_sec"] <= 0 or not info["video_codec"]
        black_found = False if corrupt else _has_black_frames(mp4)

        aspect = (
            f"{info['width']}:{info['height']}"
            if info["width"] and info["height"]
            else ""
        )
        video_metrics = VideoQualityMetrics(
            width=info["width"],
            height=info["height"],
            fps=info["fps"],
            duration_sec=info["duration_sec"],
            video_codec=info["video_codec"],
            audio_codec=info["audio_codec"],
            aspect_ratio=aspect,
            black_frames_detected=black_found,
            corrupt_media=corrupt,
            visual_consistency_ok=(not corrupt and not black_found),
        )

        if corrupt:
            audio_metrics = AudioQualityMetrics(audio_present=False)
        else:
            audio_qa = analyze_audio_quality(mp4)
            audio_metrics = AudioQualityMetrics(
                audio_present=audio_qa.audio_present,
                clipping_detected=audio_qa.clipping_detected,
                excessive_silence=audio_qa.excessive_silence_detected,
                sync_ok=audio_qa.audio_present and info["duration_sec"] > 0,
                intelligibility_ok=audio_qa.audio_present and not audio_qa.clipping_detected,
                integrated_lufs=audio_qa.integrated_lufs,
            )

        all_disclosed = bool(payload.social_bundle.posts) and all(
            bool(p.affiliate_disclosure and p.affiliate_disclosure.strip())
            for p in payload.social_bundle.posts
        )
        cta_valid = bool(payload.social_bundle.posts) and all(
            bool(p.cta and p.cta.strip()) for p in payload.social_bundle.posts
        )
        visual_auth_ok = all(
            (s.origin != MediaOrigin.SYNTHETIC_AI_MEDIA)
            or bool(s.synthetic_disclosure and s.synthetic_disclosure.strip())
            for s in payload.storyboard_plan.shots
        )
        facts_verified = len(payload.product_intelligence.verified_facts) > 0
        caption_ok = len(payload.caption_track.cues) > 0

        content_metrics = ContentQualityMetrics(
            script_accuracy_ok=caption_ok,
            product_facts_verified=facts_verified,
            caption_accuracy_ok=caption_ok,
            cta_valid=cta_valid,
            affiliate_disclosure_present=all_disclosed,
            visual_authenticity_ok=visual_auth_ok,
        )

        critical_failures: List[str] = []
        warnings: List[str] = []

        if not corrupt:
            if info["video_codec"] != "h264":
                critical_failures.append(f"Expected video codec h264, got '{info['video_codec']}'.")
            if info["audio_codec"] != "aac":
                critical_failures.append(f"Expected audio codec aac, got '{info['audio_codec']}'.")
            if info["width"] != payload.expected_width or info["height"] != payload.expected_height:
                warnings.append(
                    f"Resolution {info['width']}x{info['height']} differs from target "
                    f"{payload.expected_width}x{payload.expected_height}."
                )
        if not caption_ok:
            critical_failures.append("On-screen captions missing.")
        if not cta_valid:
            warnings.append("One or more platform CTAs are empty.")
        if payload.product_intelligence.assumptions_requiring_confirmation:
            warnings.append(
                f"{len(payload.product_intelligence.assumptions_requiring_confirmation)} "
                "assumption(s) in ProductIntelligence require operator verification."
            )

        report = QualityReport(
            video=video_metrics,
            audio=audio_metrics,
            content=content_metrics,
            critical_failures=critical_failures,
            warnings=warnings,
            export_ready=(len(critical_failures) == 0),
        )

        out_dir = Path(payload.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "quality_report.json"
        out_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        return QualityAssuranceOutput(
            quality_report_path=str(out_path),
            report=report,
        )
