"""Multi-angle FFmpeg 9.1 video editor & MP4 verification probe."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from shopee_studio.models.footage import FootageInventory, ShotSelectionPlan


class EditManifest(BaseModel):
    engine: str = "ffmpeg_9.1"
    output_mp4_path: str
    width: int
    height: int
    fps: float
    video_codec: str
    audio_codec: str
    duration_sec: float
    size_bytes: int
    shots_rendered: int
    hyperframes_index_html: Optional[str] = None
    subtitle_burned: bool = False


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


def _escape_ass_path(ass_path: Path) -> str:
    """Escape a Windows or POSIX file path for FFmpeg libass filter."""
    posix = ass_path.resolve().as_posix()
    return posix.replace(":", r"\:").replace("'", r"\'")


def probe_rendered_mp4(mp4_path: Path) -> Dict[str, Any]:
    """Verify a real MP4 output file with ffprobe."""
    path = Path(mp4_path)
    if not path.is_file():
        return {
            "exists": False,
            "width": 0,
            "height": 0,
            "fps": 0.0,
            "video_codec": "",
            "audio_codec": "",
            "duration_sec": 0.0,
            "size_bytes": 0,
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
        timeout=60,
    )
    if proc.returncode != 0:
        return {
            "exists": True,
            "width": 0,
            "height": 0,
            "fps": 0.0,
            "video_codec": "",
            "audio_codec": "",
            "duration_sec": 0.0,
            "size_bytes": path.stat().st_size,
        }

    data = json.loads(proc.stdout or "{}")
    v_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    fmt = data.get("format", {})
    vs = v_streams[0] if v_streams else {}
    aus = a_streams[0] if a_streams else {}
    dur = float(fmt.get("duration") or vs.get("duration") or 0.0)
    return {
        "exists": True,
        "width": int(vs.get("width") or 0),
        "height": int(vs.get("height") or 0),
        "fps": _parse_fps(vs.get("avg_frame_rate") or vs.get("r_frame_rate") or "0/0"),
        "video_codec": str(vs.get("codec_name") or ""),
        "audio_codec": str(aus.get("codec_name") or ""),
        "duration_sec": round(dur, 3),
        "size_bytes": path.stat().st_size,
    }


def assemble_multi_angle_mp4(
    shot_plan: ShotSelectionPlan,
    inventory: FootageInventory,
    voiceover_wav: Path,
    output_mp4: Path,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    preset: str = "veryfast",
    subtitle_ass_path: Optional[Path] = None,
    hyperframes_index_html: Optional[str] = None,
) -> EditManifest:
    """Assemble multi-angle shots + synchronized narration into a vertical H.264/AAC MP4."""
    if not shot_plan.shots:
        raise ValueError("ShotSelectionPlan has no shots to assemble.")
    vo_path = Path(voiceover_wav)
    if not vo_path.is_file():
        raise FileNotFoundError(f"Voiceover WAV not found: {vo_path}")

    ffmpeg = _require_binary("ffmpeg")
    clip_map = {c.clip_id: c for c in inventory.clips}
    dst = Path(output_mp4)
    dst.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        seg_files: List[Path] = []

        for shot in shot_plan.shots:
            clip = clip_map.get(shot.clip_id)
            if clip is None:
                raise KeyError(f"Shot references unknown clip_id '{shot.clip_id}'.")
            src = Path(clip.file_path)
            if not src.is_file():
                raise FileNotFoundError(f"Source footage clip not found: {src}")

            seg_out = tmp_dir / f"seg_{shot.sequence_index:03d}.mp4"
            src_span = max(0.1, round(shot.source_end_sec - shot.source_start_sec, 3))
            target_dur = max(0.4, round(shot.target_duration_sec, 3))
            pad_needed = max(0.0, round(target_dur - src_span, 3))

            vf_parts = [
                f"scale={width}:{height}:force_original_aspect_ratio=increase",
                f"crop={width}:{height}",
                f"fps={fps}",
                "setsar=1",
            ]
            if pad_needed > 0.02:
                vf_parts.append(f"tpad=stop_mode=clone:stop_duration={pad_needed:.3f}")
            vf_parts.append("format=yuv420p")

            proc_seg = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{shot.source_start_sec:.3f}",
                    "-t",
                    f"{src_span:.3f}",
                    "-i",
                    str(src),
                    "-t",
                    f"{target_dur:.3f}",
                    "-an",
                    "-vf",
                    ",".join(vf_parts),
                    "-c:v",
                    "libx264",
                    "-preset",
                    preset,
                    "-crf",
                    "23",
                    "-r",
                    str(fps),
                    "-pix_fmt",
                    "yuv420p",
                    str(seg_out),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=120,
            )
            if proc_seg.returncode != 0 or not seg_out.is_file():
                raise RuntimeError(
                    f"FFmpeg failed encoding shot {shot.sequence_index}: {proc_seg.stderr.strip()}"
                )
            seg_files.append(seg_out)

        concat_list = tmp_dir / "concat_list.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_files) + "\n",
            encoding="utf-8",
        )

        mux_cmd: List[str] = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-i",
            str(vo_path),
        ]

        burn_subs = bool(subtitle_ass_path and Path(subtitle_ass_path).is_file())
        if burn_subs:
            assert subtitle_ass_path is not None
            escaped = _escape_ass_path(Path(subtitle_ass_path))
            mux_cmd.extend(
                [
                    "-vf",
                    f"ass='{escaped}'",
                    "-c:v",
                    "libx264",
                    "-preset",
                    preset,
                    "-crf",
                    "22",
                    "-pix_fmt",
                    "yuv420p",
                ]
            )
        else:
            mux_cmd.extend(["-c:v", "copy"])

        mux_cmd.extend(
            [
                "-af",
                "apad",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-shortest",
                "-movflags",
                "+faststart",
                str(dst),
            ]
        )

        proc_mux = subprocess.run(
            mux_cmd, capture_output=True, text=True, check=False, timeout=180
        )
        if proc_mux.returncode != 0 or not dst.is_file():
            raise RuntimeError(f"FFmpeg final mux failed: {proc_mux.stderr.strip()}")

    info = probe_rendered_mp4(dst)
    if not info["exists"] or info["width"] != width or info["height"] != height:
        raise RuntimeError(
            f"Rendered MP4 failed dimension verification: expected {width}x{height}, got {info}"
        )
    if not info["video_codec"] or not info["audio_codec"]:
        raise RuntimeError(f"Rendered MP4 missing video/audio stream: {info}")

    return EditManifest(
        engine="ffmpeg_9.1",
        output_mp4_path=str(dst),
        width=info["width"],
        height=info["height"],
        fps=info["fps"],
        video_codec=info["video_codec"],
        audio_codec=info["audio_codec"],
        duration_sec=info["duration_sec"],
        size_bytes=info["size_bytes"],
        shots_rendered=len(shot_plan.shots),
        hyperframes_index_html=hyperframes_index_html,
        subtitle_burned=burn_subs,
    )
