"""Unit tests for the HD Photo-to-Motion Slideshow Engine."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from shopee_studio.video.editor import probe_rendered_mp4
from shopee_studio.video.slideshow import render_hd_photo_slideshow


def _generate_test_jpeg(ffmpeg: str, path: Path, color: str, size: str = "800x800") -> None:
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
            f"color=c={color}:s={size}:d=1",
            "-frames:v",
            "1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if proc.returncode != 0 or not path.is_file():
        raise RuntimeError(f"Failed creating test JPEG {path}: {proc.stderr.strip()}")


def _generate_test_wav(ffmpeg: str, path: Path, duration_sec: float = 4.5) -> None:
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
            f"sine=frequency=440:sample_rate=24000:duration={duration_sec}",
            "-af",
            "volume=0.5",
            "-ar",
            "24000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if proc.returncode != 0 or not path.is_file():
        raise RuntimeError(f"Failed creating test WAV {path}: {proc.stderr.strip()}")


def _write_minimal_ass(path: Path, width: int = 540, height: int = 960) -> None:
    path.write_text(
        f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,32,&H00FFFFFF,&H0000D7FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,2,1,2,24,24,180,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:04.50,Default,,0,0,0,,Test {chr(123)}\\c&H00D7FF&{chr(125)}Slideshow{chr(123)}\\c&HFFFFFF&{chr(125)} HD
""",
        encoding="utf-8",
    )


class TestHDPhotoSlideshow(unittest.TestCase):
    def test_render_hd_photo_slideshow_with_captions(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            photos = [
                tmp_dir / "photo_1.jpg",
                tmp_dir / "photo_2.jpg",
                tmp_dir / "photo_3.jpg",
            ]
            _generate_test_jpeg(ffmpeg, photos[0], "0x2E86AB")
            _generate_test_jpeg(ffmpeg, photos[1], "0xA23B72")
            _generate_test_jpeg(ffmpeg, photos[2], "0xF18F01")

            wav = tmp_dir / "voice.wav"
            _generate_test_wav(ffmpeg, wav, duration_sec=4.5)

            ass = tmp_dir / "captions.ass"
            _write_minimal_ass(ass, width=540, height=960)

            out_mp4 = tmp_dir / "slideshow.mp4"
            manifest = render_hd_photo_slideshow(
                photo_paths=photos,
                voiceover_wav=wav,
                output_mp4=out_mp4,
                width=540,
                height=960,
                fps=30,
                preset="ultrafast",
                subtitle_ass_path=ass,
            )

            self.assertTrue(out_mp4.is_file())
            self.assertEqual(manifest.shots_rendered, 3)
            self.assertTrue(manifest.subtitle_burned)

            info = probe_rendered_mp4(out_mp4)
            self.assertTrue(info["exists"])
            self.assertEqual(info["width"], 540)
            self.assertEqual(info["height"], 960)
            self.assertEqual(info["video_codec"], "h264")
            self.assertEqual(info["audio_codec"], "aac")
            self.assertGreaterEqual(info["duration_sec"], 4.0)


if __name__ == "__main__":
    unittest.main()
