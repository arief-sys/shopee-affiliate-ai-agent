"""Real FFmpeg 9.1 / FFprobe audio mastering, segmentation, and QA utilities."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from shopee_studio.models.audio import AudioQualityReport


def _require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def apply_pronunciation_hints(text: str, glossary: Dict[str, str]) -> str:
    """Apply whole-word case-insensitive pronunciation substitutions for TTS input only.

    Original script text stored in VideoScript / AudioSegment.text MUST remain verbatim.
    """
    result = text
    for term, replacement in glossary.items():
        pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", flags=re.IGNORECASE)
        result = pattern.sub(replacement, result)
    return result


def probe_wav_info(wav_path: Path) -> Dict[str, Any]:
    path = Path(wav_path)
    if not path.is_file():
        return {
            "audio_present": False,
            "codec_name": None,
            "sample_rate_hz": 0,
            "channels": 0,
            "duration_sec": 0.0,
        }

    ffprobe = _require_binary("ffprobe")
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
        timeout=30,
    )
    if proc.returncode != 0:
        return {
            "audio_present": False,
            "codec_name": None,
            "sample_rate_hz": 0,
            "channels": 0,
            "duration_sec": 0.0,
        }

    data = json.loads(proc.stdout or "{}")
    audio_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    if not audio_streams:
        return {
            "audio_present": False,
            "codec_name": None,
            "sample_rate_hz": 0,
            "channels": 0,
            "duration_sec": 0.0,
        }

    stream = audio_streams[0]
    fmt = data.get("format", {})
    duration_raw = stream.get("duration") or fmt.get("duration") or 0.0
    return {
        "audio_present": True,
        "codec_name": stream.get("codec_name"),
        "sample_rate_hz": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
        "duration_sec": round(float(duration_raw), 3),
    }


def cleanup_and_master_wav(
    input_wav: Path,
    output_wav: Path,
    *,
    sample_rate_hz: int = 24000,
    channels: int = 1,
    target_lufs: float = -16.0,
) -> Path:
    """Clean and normalize narration audio into a 16-bit PCM WAV master."""
    src = Path(input_wav)
    dst = Path(output_wav)
    if not src.is_file():
        raise FileNotFoundError(f"Input audio file not found: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg = _require_binary("ffmpeg")
    af_chain = (
        f"highpass=f=80,"
        f"acompressor=threshold=-18dB:ratio=3:attack=5:release=50,"
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11"
    )
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-af",
            af_chain,
            "-ar",
            str(sample_rate_hz),
            "-ac",
            str(channels),
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg mastering failed: {proc.stderr.strip()}")
    return dst


def concat_wav_segments(
    segment_paths: List[Path],
    output_wav: Path,
    *,
    pause_sec: float = 0.25,
    sample_rate_hz: int = 24000,
    channels: int = 1,
) -> List[Tuple[float, float]]:
    """Concatenate WAV segments with controlled pauses and return exact (start_sec, end_sec) spans."""
    if not segment_paths:
        raise ValueError("segment_paths must not be empty.")

    ffmpeg = _require_binary("ffmpeg")
    dst = Path(output_wav)
    dst.parent.mkdir(parents=True, exist_ok=True)

    durations: List[float] = []
    for p in segment_paths:
        info = probe_wav_info(p)
        if not info["audio_present"] or info["duration_sec"] <= 0:
            raise RuntimeError(f"Segment missing valid audio: {p}")
        durations.append(float(info["duration_sec"]))

    timestamps: List[Tuple[float, float]] = []
    cursor = 0.0
    for idx, dur in enumerate(durations):
        start = round(cursor, 3)
        end = round(cursor + dur, 3)
        timestamps.append((start, end))
        cursor += dur + (pause_sec if idx < len(durations) - 1 else 0.0)

    if len(segment_paths) == 1:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(segment_paths[0]),
                "-ar",
                str(sample_rate_hz),
                "-ac",
                str(channels),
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
            raise RuntimeError(f"FFmpeg resample failed: {proc.stderr.strip()}")
        return timestamps

    channel_layout = "mono" if channels == 1 else "stereo"
    cmd: List[str] = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    filter_parts: List[str] = []
    concat_inputs: List[str] = []
    input_idx = 0

    for idx, seg_path in enumerate(segment_paths):
        cmd.extend(["-i", str(seg_path)])
        label = f"[a{idx}]"
        filter_parts.append(
            f"[{input_idx}:a]aresample={sample_rate_hz},aformat=sample_fmts=s16:channel_layouts={channel_layout}{label}"
        )
        concat_inputs.append(label)
        input_idx += 1

        if idx < len(segment_paths) - 1 and pause_sec > 0:
            cmd.extend(
                [
                    "-f",
                    "lavfi",
                    "-t",
                    f"{pause_sec:.3f}",
                    "-i",
                    f"anullsrc=r={sample_rate_hz}:cl={channel_layout}",
                ]
            )
            plabel = f"[p{idx}]"
            filter_parts.append(
                f"[{input_idx}:a]aformat=sample_fmts=s16:channel_layouts={channel_layout}{plabel}"
            )
            concat_inputs.append(plabel)
            input_idx += 1

    total_n = len(concat_inputs)
    filter_complex = ";".join(filter_parts) + f";{''.join(concat_inputs)}concat=n={total_n}:v=0:a=1[out]"
    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ar",
            str(sample_rate_hz),
            "-ac",
            str(channels),
            "-c:a",
            "pcm_s16le",
            str(dst),
        ]
    )
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg concat failed: {proc.stderr.strip()}")
    return timestamps


def analyze_audio_quality(
    wav_path: Path,
    *,
    clip_threshold_dbfs: float = -0.5,
    max_silence_sec: float = 1.5,
) -> AudioQualityReport:
    """Run real FFmpeg volumedetect, ebur128, and silencedetect QA checks on a WAV file."""
    path = Path(wav_path)
    info = probe_wav_info(path)
    if not info["audio_present"] or info["duration_sec"] <= 0:
        return AudioQualityReport(
            audio_present=False,
            issues=[f"Audio stream missing or invalid: {path}"],
            passed=False,
        )

    ffmpeg = _require_binary("ffmpeg")
    issues: List[str] = []

    # 1. Peak volume / clipping check (volumedetect logs to stderr)
    p_vol = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", os.devnull],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    peak_dbfs: Optional[float] = None
    vol_match = re.search(r"max_volume:\s*([-+]?\d+(?:\.\d+)?)\s*dB", p_vol.stderr or "")
    if vol_match:
        peak_dbfs = float(vol_match.group(1))
    clipping = peak_dbfs is not None and peak_dbfs >= clip_threshold_dbfs
    if clipping:
        issues.append(f"Clipping risk detected: peak {peak_dbfs:.2f} dBFS >= {clip_threshold_dbfs:.2f} dBFS.")

    # 2. Integrated loudness via EBU R128 (summary logs to stderr)
    p_lufs = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            "ebur128=framelog=quiet",
            "-f",
            "null",
            os.devnull,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    integrated_lufs: Optional[float] = None
    lufs_matches = re.findall(r"I:\s*([-+]?\d+(?:\.\d+)?)\s*LUFS", p_lufs.stderr or "")
    if lufs_matches:
        integrated_lufs = float(lufs_matches[-1])

    # 3. Excessive silence detection
    p_sil = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            f"silencedetect=noise=-45dB:d={max_silence_sec}",
            "-f",
            "null",
            os.devnull,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    silence_durations = [
        float(m) for m in re.findall(r"silence_duration:\s*(\d+(?:\.\d+)?)", p_sil.stderr or "")
    ]
    excessive_silence = any(d >= max_silence_sec for d in silence_durations)
    if excessive_silence:
        worst = max(silence_durations)
        issues.append(
            f"Excessive silence detected: {worst:.2f}s >= {max_silence_sec:.2f}s threshold."
        )

    passed = info["audio_present"] and not clipping and not excessive_silence
    return AudioQualityReport(
        audio_present=True,
        peak_dbfs=peak_dbfs,
        integrated_lufs=integrated_lufs,
        clipping_detected=clipping,
        excessive_silence_detected=excessive_silence,
        issues=issues,
        passed=passed,
    )
