import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from shopee_studio.agents import VoiceProductionAgent, get_voice_profile
from shopee_studio.audio import (
    analyze_audio_quality,
    apply_pronunciation_hints,
    cleanup_and_master_wav,
    probe_wav_info,
)
from shopee_studio.cli import main as cli_main
from shopee_studio.models import ApprovalStatus, ProductInput, WorkflowStage
from shopee_studio.pipeline import Phase2Pipeline, Phase3Pipeline
from shopee_studio.providers import (
    ElevenLabsProvider,
    GeminiTTSProvider,
    VoiceStudioProvider,
)
from shopee_studio.workflow import WorkflowError


def _gen_wav(dst: Path, lavfi: str, duration: float = 2.0) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg must be installed for Phase 3 real audio tests"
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
            lavfi,
            "-t",
            str(duration),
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
        check=True,
    )
    return dst


class TestPhase3Audio(unittest.TestCase):
    def test_pronunciation_hints_do_not_mutate_case_unrelated_words(self):
        out = apply_pronunciation_hints(
            "Cek di Shopee: kapasitas 500 ml bahan 304!",
            {"Shopee": "Sopi", "ml": "mililiter", "304": "tiga nol empat"},
        )
        self.assertEqual(out, "Cek di Sopi: kapasitas 500 mililiter bahan tiga nol empat!")

    def test_ffmpeg_qa_clean_wav_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = _gen_wav(Path(tmp) / "clean.wav", "sine=frequency=440:sample_rate=24000,volume=0.25", 2.0)
            master = cleanup_and_master_wav(wav, Path(tmp) / "master.wav")
            info = probe_wav_info(master)
            self.assertTrue(info["audio_present"])
            self.assertEqual(info["codec_name"], "pcm_s16le")
            self.assertEqual(info["sample_rate_hz"], 24000)
            self.assertEqual(info["channels"], 1)

            qa = analyze_audio_quality(master)
            self.assertTrue(qa.audio_present)
            self.assertFalse(qa.clipping_detected)
            self.assertFalse(qa.excessive_silence_detected)
            self.assertIsInstance(qa.integrated_lufs, float)
            self.assertTrue(qa.passed)

    def test_ffmpeg_qa_detects_clipping(self):
        with tempfile.TemporaryDirectory() as tmp:
            loud = _gen_wav(
                Path(tmp) / "clip.wav",
                "sine=frequency=440:sample_rate=24000,volume=16.0",
                1.5,
            )
            qa = analyze_audio_quality(loud)
            self.assertTrue(qa.audio_present)
            self.assertTrue(qa.clipping_detected)
            self.assertFalse(qa.passed)

    def test_ffmpeg_qa_detects_excessive_silence(self):
        with tempfile.TemporaryDirectory() as tmp:
            silent = _gen_wav(Path(tmp) / "silent.wav", "anullsrc=r=24000:cl=mono", 2.5)
            qa = analyze_audio_quality(silent, max_silence_sec=1.5)
            self.assertTrue(qa.audio_present)
            self.assertTrue(qa.excessive_silence_detected)
            self.assertFalse(qa.passed)

    def test_voicestudio_commercial_guard_blocks_by_default(self):
        provider = VoiceStudioProvider(base_url="http://127.0.0.1:8000")
        profile = get_voice_profile("id_voicestudio_local")
        with self.assertRaises(RuntimeError) as ctx:
            provider.synthesize_to_wav("Halo", Path("unused.wav"), profile, allow_non_commercial=False)
        self.assertIn("commercial license guard", str(ctx.exception).lower())

    def test_cloud_providers_fail_honestly_without_credentials(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_API_KEY", None)
            os.environ.pop("ELEVENLABS_API_KEY", None)
            with self.assertRaises(RuntimeError):
                GeminiTTSProvider().synthesize_to_wav(
                    "Halo", Path("unused.wav"), get_voice_profile("id_warm_narrator")
                )
            with self.assertRaises(RuntimeError):
                ElevenLabsProvider().synthesize_to_wav(
                    "Halo", Path("unused.wav"), get_voice_profile("id_elevenlabs_studio")
                )

    def test_phase3_pipeline_enforces_script_approval_then_generates_verified_wav(self):
        product = ProductInput(
            project_slug="p3-demo",
            product_title="Tumbler Stainless 500ml",
            description="Tumbler dinding ganda stainless steel 304.",
            specifications={"Kapasitas": "500 ml", "Material": "Stainless steel 304"},
            price_display="Rp89.000",
            language="id",
        )
        with tempfile.TemporaryDirectory() as tmp:
            p2 = Phase2Pipeline(projects_root=Path(tmp))
            p2_res = p2.run(product, requested_mode="offline")

            p3 = Phase3Pipeline(projects_root=Path(tmp))
            with self.assertRaises(WorkflowError):
                p3.run("p3-demo", profile_id="offline_draft_id", provider_mode="offline_draft")

            p2.decide_approval("p3-demo", WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)
            p3_res = p3.run("p3-demo", profile_id="offline_draft_id", provider_mode="offline_draft")

            self.assertEqual(p3_res.current_stage, WorkflowStage.VOICE_GENERATION)
            self.assertTrue(Path(p3_res.voiceover_wav_path).is_file())
            self.assertTrue(Path(p3_res.metadata_path).is_file())
            self.assertTrue(Path(p3_res.quality_report_path).is_file())
            self.assertEqual(p3_res.metadata.model_id, "offline_draft_not_for_production")
            self.assertEqual(len(p3_res.metadata.segments), len(p2_res.video_script.scenes))
            # Original verbatim script text preserved in metadata despite glossary hints
            for seg, scene in zip(p3_res.metadata.segments, p2_res.video_script.scenes):
                self.assertEqual(seg.text, scene.voiceover_text)
            self.assertTrue(p3_res.quality_report.passed)

    def test_cli_voices_and_check_audio(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli_main(["voices"]), 0)
        data = json.loads(buf.getvalue())
        self.assertIn("id_warm_narrator", data["profiles"])
        self.assertIn("offline_draft", data["providers"])

        with tempfile.TemporaryDirectory() as tmp:
            wav = _gen_wav(Path(tmp) / "cli_clean.wav", "sine=frequency=330:sample_rate=24000,volume=0.25", 1.5)
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                self.assertEqual(cli_main(["check-audio", str(wav)]), 0)
            qa = json.loads(buf2.getvalue())
            self.assertTrue(qa["audio_present"])
            self.assertTrue(qa["passed"])


if __name__ == "__main__":
    unittest.main()
