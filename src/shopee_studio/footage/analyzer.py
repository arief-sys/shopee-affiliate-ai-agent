"""Real FFmpeg 9.1 / FFprobe footage analyzer, scene detector, and contact sheet builder."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from shopee_studio.models.common import MediaOrigin
from shopee_studio.models.footage import (
    BestMoment,
    CameraAngleRecord,
    CameraAngleType,
    ClipMetadata,
    ContactSheetSpec,
    SceneBoundary,
)

# Explicit operator filename hints only — NEVER invent camera angles without evidence!
_ANGLE_FILENAME_PATTERNS: List[Tuple[str, CameraAngleType]] = [
    (r"(three[_\-\s]?quarter|3[_\-\s]?quarter|3[_\-]4)", CameraAngleType.THREE_QUARTER),
    (r"(extreme[_\-\s]?close[_\-\s]?up|\becu\b)", CameraAngleType.EXTREME_CLOSE_UP),
    (r"(top[_\-\s]?down|topdown|overhead|flatlay)", CameraAngleType.TOP_DOWN),
    (r"(low[_\-\s]?angle|\blow\b)", CameraAngleType.LOW_ANGLE),
    (r"(camera[_\-\s]?move|pan|tilt|dolly)", CameraAngleType.CAMERA_MOVEMENT),
    (r"(product[_\-\s]?move|unbox|pour|slide)", CameraAngleType.PRODUCT_MOVEMENT),
    (r"(orbit|spin|rotat|360)", CameraAngleType.ORBIT_ROTATIONAL),
    (r"(macro|detail|texture)", CameraAngleType.MACRO),
    (r"(front|depan|hero)", CameraAngleType.FRONT),
    (r"(side|samping|profile)", CameraAngleType.SIDE),
    (r"(rear|back|belakang)", CameraAngleType.REAR),
    (r"(wide|establishing|full)", CameraAngleType.WIDE_SHOT),
    (r"(medium|mid)", CameraAngleType.MEDIUM_SHOT),
    (r"(lifestyle|usage|daily|pakai)", CameraAngleType.LIFESTYLE),
    (r"(handheld|pov|tangan)", CameraAngleType.HANDHELD),
]


def _require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def _parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 0.0
    if "/" in rate_str:
        num_s, den_s = rate_str.split("/", 1)
        num, den = float(num_s), float(den_s)
        return round(num / den, 3) if den > 0 else 0.0
    return round(float(rate_str), 3)


def probe_video_clip(clip_path: Path, clip_id: str) -> ClipMetadata:
    """Inspect a real video file with ffprobe + FFmpeg blackdetect."""
    path = Path(clip_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video clip not found: {path}")

    ffprobe = _require_binary("ffprobe")
    ffmpeg = _require_binary("ffmpeg")

    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {proc.stderr.strip()}")

    data = json.loads(proc.stdout or "{}")
    video_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
    audio_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    if not video_streams:
        raise RuntimeError(f"No video stream found in {path}")

    vs = video_streams[0]
    fmt = data.get("format", {})
    width = int(vs.get("width") or 0)
    height = int(vs.get("height") or 0)
    fps = _parse_fps(vs.get("avg_frame_rate") or vs.get("r_frame_rate") or "0/0")
    duration = round(float(vs.get("duration") or fmt.get("duration") or 0.0), 3)

    # Real blackdetect ratio check
    black_dur = 0.0
    p_blk = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(path),
            "-vf",
            "blackdetect=d=0.2:pic_th=0.95",
            "-f",
            "null",
            os.devnull,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )
    for m in re.findall(r"black_duration:(\d+(?:\.\d+)?)", p_blk.stderr or ""):
        black_dur += float(m)
    black_ratio = min(1.0, black_dur / duration) if duration > 0 else 1.0

    # Conservative visual quality score derived strictly from measurable properties
    res_factor = 1.0 if min(width, height) >= 720 else (0.75 if min(width, height) >= 480 else 0.5)
    visual_quality = round(max(0.0, min(1.0, res_factor * (1.0 - 0.8 * black_ratio))), 3)
    # Without multimodal vision API call, visibility score mirrors non-black visual integrity conservatively
    visibility_score = round(max(0.0, min(1.0, 0.85 * (1.0 - black_ratio))), 3)

    return ClipMetadata(
        clip_id=clip_id,
        file_path=str(path),
        origin=MediaOrigin.AUTHENTIC_USER_FOOTAGE,
        duration_sec=duration,
        width=width,
        height=height,
        fps=fps if fps > 0 else 30.0,
        has_audio=bool(audio_streams),
        visual_quality_score=visual_quality,
        product_visibility_score=visibility_score,
    )


def detect_scenes(
    clip_path: Path,
    clip_id: str,
    *,
    duration_sec: Optional[float] = None,
    threshold: float = 10.0,
) -> List[SceneBoundary]:
    """Detect real scene cuts using FFmpeg scdet filter."""
    path = Path(clip_path)
    if duration_sec is None:
        duration_sec = probe_video_clip(path, clip_id).duration_sec

    ffmpeg = _require_binary("ffmpeg")
    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(path),
            "-vf",
            f"scdet=t={threshold}",
            "-f",
            "null",
            os.devnull,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg scdet failed on {path}: {proc.stderr.strip()}")

    raw_cuts = [
        round(float(t), 3)
        for t in re.findall(r"lavfi\.scd\.time:\s*(\d+(?:\.\d+)?)", proc.stderr or "")
    ]
    cuts = sorted({t for t in raw_cuts if 0.05 < t < (duration_sec - 0.05)})
    boundaries = [0.0, *cuts, duration_sec]

    scenes: List[SceneBoundary] = []
    for idx in range(len(boundaries) - 1):
        start_t = round(boundaries[idx], 3)
        end_t = round(boundaries[idx + 1], 3)
        if end_t <= start_t:
            continue
        scenes.append(
            SceneBoundary(
                clip_id=clip_id,
                scene_index=len(scenes) + 1,
                start_sec=start_t,
                end_sec=end_t,
                composition_note=(
                    "Single continuous shot (no cut detected by scdet)"
                    if not cuts
                    else f"Segment {len(scenes) + 1} detected via FFmpeg scdet (t={threshold})"
                ),
            )
        )
    return scenes


def classify_camera_angles(
    clip_meta: ClipMetadata,
    scenes: List[SceneBoundary],
    *,
    explicit_angle_overrides: Optional[Dict[str, CameraAngleType]] = None,
) -> List[CameraAngleRecord]:
    """Classify angles honestly from explicit overrides or filename tokens.

    If no explicit evidence exists, returns CameraAngleType.UNKNOWN rather than inventing an angle.
    """
    filename = Path(clip_meta.file_path).stem.lower()
    angle = CameraAngleType.UNKNOWN
    confidence = 0.35

    if explicit_angle_overrides and clip_meta.clip_id in explicit_angle_overrides:
        angle = explicit_angle_overrides[clip_meta.clip_id]
        confidence = 1.0
    elif explicit_angle_overrides and Path(clip_meta.file_path).name in explicit_angle_overrides:
        angle = explicit_angle_overrides[Path(clip_meta.file_path).name]
        confidence = 1.0
    else:
        for pattern, candidate in _ANGLE_FILENAME_PATTERNS:
            if re.search(pattern, filename, flags=re.IGNORECASE):
                angle = candidate
                confidence = 0.78
                break

    records: List[CameraAngleRecord] = []
    for scene in scenes:
        records.append(
            CameraAngleRecord(
                clip_id=clip_meta.clip_id,
                start_sec=scene.start_sec,
                end_sec=scene.end_sec,
                angle=angle,
                confidence=confidence,
                motion_characteristic="uninspected_offline" if angle == CameraAngleType.UNKNOWN else "labeled_clip",
                subject_position="center_assumed_unverified",
                is_synthetic=False,
            )
        )
    return records


def extract_best_moments(
    clips: List[ClipMetadata],
    angles: List[CameraAngleRecord],
) -> List[BestMoment]:
    """Score usable segments (>=0.5s) from measured quality and angle confidence."""
    clip_map = {c.clip_id: c for c in clips}
    moments: List[BestMoment] = []
    for rec in angles:
        dur = rec.end_sec - rec.start_sec
        if dur < 0.5:
            continue
        meta = clip_map.get(rec.clip_id)
        if not meta:
            continue
        score = round(
            0.45 * meta.visual_quality_score
            + 0.35 * meta.product_visibility_score
            + 0.20 * rec.confidence,
            3,
        )
        moments.append(
            BestMoment(
                clip_id=rec.clip_id,
                start_sec=rec.start_sec,
                end_sec=rec.end_sec,
                angle=rec.angle,
                reason=f"angle={rec.angle.value}, quality={meta.visual_quality_score}, dur={dur:.2f}s",
                score=score,
            )
        )
    moments.sort(key=lambda m: m.score, reverse=True)
    return moments


def build_contact_sheet(
    clips: List[ClipMetadata],
    output_jpg: Path,
    *,
    columns: int = 4,
    rows: int = 4,
    thumb_width: int = 320,
    thumb_height: int = 180,
) -> ContactSheetSpec:
    """Extract representative frames across clips and render a real CONTACT_SHEET.JPG via FFmpeg tile."""
    if not clips:
        raise ValueError("clips must not be empty to build a contact sheet.")

    ffmpeg = _require_binary("ffmpeg")
    dst = Path(output_jpg)
    dst.parent.mkdir(parents=True, exist_ok=True)
    max_frames = max(1, columns * rows)

    per_clip = max(1, max_frames // len(clips))
    timestamps_log: List[float] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        frame_idx = 0
        for clip in clips:
            if frame_idx >= max_frames:
                break
            dur = max(0.1, clip.duration_sec)
            count = min(per_clip, max_frames - frame_idx)
            for i in range(count):
                ts = round(dur * (i + 0.5) / count, 3)
                ts = min(max(0.0, ts), max(0.0, dur - 0.05))
                frame_idx += 1
                frame_path = tmp_dir / f"frame_{frame_idx:03d}.png"
                proc = subprocess.run(
                    [
                        ffmpeg,
                        "-y",
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-ss",
                        f"{ts:.3f}",
                        "-i",
                        clip.file_path,
                        "-frames:v",
                        "1",
                        "-vf",
                        (
                            f"scale={thumb_width}:{thumb_height}:force_original_aspect_ratio=decrease,"
                            f"pad={thumb_width}:{thumb_height}:(ow-iw)/2:(oh-ih)/2:color=black"
                        ),
                        str(frame_path),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                if proc.returncode == 0 and frame_path.is_file():
                    timestamps_log.append(ts)
                else:
                    frame_idx -= 1

        if frame_idx == 0:
            raise RuntimeError("Failed to extract any frames for contact sheet.")

        actual_cols = min(columns, frame_idx)
        actual_rows = math.ceil(frame_idx / actual_cols)

        proc_tile = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-framerate",
                "1",
                "-i",
                str(tmp_dir / "frame_%03d.png"),
                "-vf",
                f"tile={actual_cols}x{actual_rows}",
                "-frames:v",
                "1",
                "-q:v",
                "3",
                str(dst),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if proc_tile.returncode != 0 or not dst.is_file():
            raise RuntimeError(f"FFmpeg tile failed: {proc_tile.stderr.strip()}")

    return ContactSheetSpec(
        output_path=str(dst),
        columns=actual_cols,
        rows=actual_rows,
        frame_timestamps_sec=timestamps_log,
    )
