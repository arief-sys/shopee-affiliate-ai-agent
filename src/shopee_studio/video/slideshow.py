"""HD Photo-to-Motion Slideshow Engine using FFmpeg 9.1 (blurred vertical BG + Ken Burns)."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from shopee_studio.audio.processor import probe_wav_info
from shopee_studio.video.editor import EditManifest, _escape_ass_path, probe_rendered_mp4


def _require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def _even(value: int) -> int:
    return max(2, value - (value % 2))


def _probe_image_size(image_path: Path) -> Tuple[int, int]:
    """Read native image dimensions via ffprobe; falls back to (1, 1) on failure."""
    ffprobe = _require_binary("ffprobe")
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(image_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if proc.returncode != 0:
        return (1, 1)
    try:
        data = json.loads(proc.stdout or "{}")
        streams = data.get("streams", [])
        if streams:
            w = int(streams[0].get("width") or 1)
            h = int(streams[0].get("height") or 1)
            if w > 0 and h > 0:
                return (w, h)
    except (ValueError, TypeError, KeyError):
        pass
    return (1, 1)


def _compute_fit_box(img_w: int, img_h: int, max_w: int, max_h: int) -> Tuple[int, int]:
    """Scale (img_w, img_h) to fit completely inside (max_w, max_h) without cropping."""
    if img_w <= 0 or img_h <= 0:
        return (_even(max_w), _even(max_w))
    scale = min(max_w / img_w, max_h / img_h)
    return (_even(int(round(img_w * scale))), _even(int(round(img_h * scale))))


def _distribute_frames(total_frames: int, count: int) -> List[int]:
    base = total_frames // count
    rem = total_frames % count
    return [base + (1 if i < rem else 0) for i in range(count)]


def render_hd_photo_slideshow(
    photo_paths: List[Path],
    voiceover_wav: Path,
    output_mp4: Path,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    preset: str = "veryfast",
    subtitle_ass_path: Optional[Path] = None,
    total_duration_sec: Optional[float] = None,
) -> EditManifest:
    """Render an uncropped HD vertical slideshow with blurred BG, gentle zoompan, and narration."""
    valid_photos = [Path(p) for p in photo_paths if Path(p).is_file()]
    if not valid_photos:
        raise ValueError("No valid photo files provided for HD slideshow.")

    vo_path = Path(voiceover_wav)
    if not vo_path.is_file():
        raise FileNotFoundError(f"Voiceover WAV not found: {vo_path}")

    wav_info = probe_wav_info(vo_path)
    if not wav_info["audio_present"] or wav_info["duration_sec"] <= 0:
        raise RuntimeError(f"Voiceover WAV has no valid audio stream: {vo_path}")

    target_total = max(
        0.5,
        float(total_duration_sec if total_duration_sec is not None else wav_info["duration_sec"]),
    )
    total_frames = max(len(valid_photos), math.ceil(target_total * fps))
    frame_counts = _distribute_frames(total_frames, len(valid_photos))

    ffmpeg = _require_binary("ffmpeg")
    dst = Path(output_mp4)
    dst.parent.mkdir(parents=True, exist_ok=True)

    # Keep foreground photo uncropped and above the mobile-safe caption zone (~bottom 32%).
    fg_max_w = _even(int(width * 0.94))
    fg_max_h = _even(int(height * 0.60))
    usable_top_h = int(height * 0.68)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        seg_files: List[Path] = []

        for idx, (photo, frames) in enumerate(zip(valid_photos, frame_counts)):
            seg_out = tmp_dir / f"slide_{idx:03d}.mp4"
            seg_dur = frames / float(fps)
            img_w, img_h = _probe_image_size(photo)
            fit_w, fit_h = _compute_fit_box(img_w, img_h, fg_max_w, fg_max_h)
            up_w, up_h = _even(fit_w * 2), _even(fit_h * 2)
            y_pos = max(0, (usable_top_h - fit_h) // 2)

            if idx % 2 == 0:
                zoom_expr = f"min(1.0+0.07*on/{max(1, frames)},1.07)"
            else:
                zoom_expr = f"max(1.07-0.07*on/{max(1, frames)},1.0)"

            filter_complex = (
                f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},gblur=sigma=28,eq=brightness=-0.12,"
                f"setsar=1,fps={fps},format=yuv420p[bg];"
                f"[1:v]scale={up_w}:{up_h}:flags=lanczos,"
                f"zoompan=z='{zoom_expr}':d={frames}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"s={fit_w}x{fit_h}:fps={fps},setsar=1,format=yuv420p[fg];"
                f"[bg][fg]overlay=(W-w)/2:{y_pos}:format=auto,format=yuv420p[vout]"
            )

            # IMPORTANT: -loop 1 ONLY on input [0:v] (background). Never on zoompan input [1:v].
            cmd_seg = [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-loop",
                "1",
                "-t",
                f"{seg_dur:.3f}",
                "-i",
                str(photo),
                "-i",
                str(photo),
                "-filter_complex",
                filter_complex,
                "-map",
                "[vout]",
                "-frames:v",
                str(frames),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                preset,
                "-crf",
                "21",
                "-r",
                str(fps),
                "-pix_fmt",
                "yuv420p",
                str(seg_out),
            ]
            proc_seg = subprocess.run(
                cmd_seg, capture_output=True, text=True, check=False, timeout=180
            )
            if proc_seg.returncode != 0 or not seg_out.is_file():
                raise RuntimeError(
                    f"FFmpeg failed encoding slideshow frame {idx} ({photo.name}): "
                    f"{proc_seg.stderr.strip()}"
                )
            seg_files.append(seg_out)

        concat_list = tmp_dir / "slides_concat.txt"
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
                    "21",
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
            mux_cmd, capture_output=True, text=True, check=False, timeout=240
        )
        if proc_mux.returncode != 0 or not dst.is_file():
            raise RuntimeError(f"FFmpeg slideshow final mux failed: {proc_mux.stderr.strip()}")

    info = probe_rendered_mp4(dst)
    if not info["exists"] or info["width"] != width or info["height"] != height:
        raise RuntimeError(
            f"Rendered slideshow MP4 failed dimension verification: expected {width}x{height}, got {info}"
        )
    if not info["video_codec"] or not info["audio_codec"]:
        raise RuntimeError(f"Rendered slideshow MP4 missing video/audio stream: {info}")

    return EditManifest(
        engine="ffmpeg_9.1_photo_slideshow",
        output_mp4_path=str(dst),
        width=info["width"],
        height=info["height"],
        fps=info["fps"],
        video_codec=info["video_codec"],
        audio_codec=info["audio_codec"],
        duration_sec=info["duration_sec"],
        size_bytes=info["size_bytes"],
        shots_rendered=len(valid_photos),
        subtitle_burned=burn_subs,
    )
