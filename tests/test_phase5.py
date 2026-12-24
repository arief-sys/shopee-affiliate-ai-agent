import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.agents import VisualProductionAgent, VisualProductionInput
from shopee_studio.cli import main as cli_main
from shopee_studio.models import (
    ApprovalStatus,
    CameraAngleType,
    FootageInventory,
    MediaOrigin,
    ProductInput,
    ShotSelectionItem,
    ShotSelectionPlan,
    WorkflowStage,
)
from shopee_studio.pipeline import (
    Phase2Pipeline,
    Phase3Pipeline,
    Phase4Pipeline,
    Phase5Pipeline,
)
from shopee_studio.video import probe_rendered_mp4
from shopee_studio.workflow import WorkflowError


def _gen_color_mp4(dst: Path, color: str, duration: float = 2.0) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg must be installed for Phase 5 tests"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s=640x360:d={duration}:r=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(dst),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return dst


class TestPhase5Video(unittest.TestCase):
    def test_visual_production_enforces_synthetic_disclosure(self):
        with tempfile.TemporaryDirectory() as tmp:
            base_plan = ShotSelectionPlan(shots=[], total_duration_sec=0.0)
            inv = FootageInventory(clips=[], total_duration_sec=0.0)

            bad_insert = ShotSelectionItem(
                sequence_index=1,
                scene_number=1,
                clip_id="ai_01",
                source_start_sec=0.0,
                source_end_sec=2.0,
                target_duration_sec=2.0,
                angle=CameraAngleType.ORBIT_ROTATIONAL,
                origin=MediaOrigin.SYNTHETIC_AI_MEDIA,
                synthetic_disclosure="",
            )
            with self.assertRaises(ValueError):
                VisualProductionAgent().run(
                    VisualProductionInput(
                        shot_plan=base_plan,
                        inventory=inv,
                        output_dir=tmp,
                        synthetic_inserts=[bad_insert],
                    )
                )

            good_insert = bad_insert.model_copy(
                update={"synthetic_disclosure": "AI-generated background B-roll"}
            )
            out = VisualProductionAgent().run(
                VisualProductionInput(
                    shot_plan=base_plan,
                    inventory=inv,
                    output_dir=tmp,
                    synthetic_inserts=[good_insert],
                )
            )
            self.assertEqual(out.synthetic_count, 1)
            self.assertTrue(out.storyboard_plan.contains_synthetic_media)

    def test_full_e2e_phase2_to_phase5_renders_real_1080x1920_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip_f = _gen_color_mp4(Path(tmp) / "clip_front.mp4", "red", 2.0)
            clip_m = _gen_color_mp4(Path(tmp) / "clip_macro.mp4", "blue", 2.0)

            prod = ProductInput(
                project_slug="p5-demo",
                product_title="Tumbler Stainless 500ml",
                description="Dinding ganda stainless steel 304.",
                specifications={"Kapasitas": "500 ml"},
                footage_paths=[str(clip_f), str(clip_m)],
                language="id",
            )
            p2 = Phase2Pipeline(projects_root=Path(tmp))
            p2.run(prod, requested_mode="offline")
            p2.decide_approval("p5-demo", WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)

            Phase3Pipeline(projects_root=Path(tmp)).run(
                "p5-demo", profile_id="offline_draft_id", provider_mode="offline_draft"
            )
            Phase4Pipeline(projects_root=Path(tmp)).run("p5-demo")

            p5 = Phase5Pipeline(projects_root=Path(tmp))
            sb = p5.prepare_storyboard("p5-demo")
            self.assertEqual(sb.current_stage, WorkflowStage.STORYBOARD_APPROVAL)
            self.assertTrue(sb.awaiting_human_approval)

            # Must block editing before STORYBOARD_APPROVAL
            with self.assertRaises(WorkflowError):
                p5.edit_video("p5-demo", preset="ultrafast")

            p2.decide_approval("p5-demo", WorkflowStage.STORYBOARD_APPROVAL, ApprovalStatus.APPROVED)
            edit_res = p5.edit_video("p5-demo", width=1080, height=1920, fps=30, preset="ultrafast")

            self.assertEqual(edit_res.current_stage, WorkflowStage.VIDEO_EDITING)
            self.assertTrue(Path(edit_res.edit_manifest_path).is_file())
            self.assertTrue(Path(edit_res.hyperframes_files["index_html"]).is_file())
            self.assertTrue(Path(edit_res.hyperframes_files["timeline_json"]).is_file())

            mp4_info = probe_rendered_mp4(Path(edit_res.manifest.output_mp4_path))
            self.assertTrue(mp4_info["exists"])
            self.assertEqual(mp4_info["width"], 1080)
            self.assertEqual(mp4_info["height"], 1920)
            self.assertEqual(mp4_info["video_codec"], "h264")
            self.assertEqual(mp4_info["audio_codec"], "aac")
            self.assertGreater(mp4_info["duration_sec"], 10.0)
            self.assertGreater(mp4_info["size_bytes"], 5000)

    def test_cli_prepare_storyboard_and_edit_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip_f = _gen_color_mp4(Path(tmp) / "clip_front.mp4", "green", 2.0)
            prod = ProductInput(
                project_slug="p5-cli",
                product_title="Botol Minum 600ml",
                description="Botol minum harian ringan.",
                specifications={"Kapasitas": "600 ml"},
                footage_paths=[str(clip_f)],
                language="id",
            )
            p2 = Phase2Pipeline(projects_root=Path(tmp))
            p2.run(prod, requested_mode="offline")
            p2.decide_approval("p5-cli", WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)
            Phase3Pipeline(projects_root=Path(tmp)).run(
                "p5-cli", profile_id="offline_draft_id", provider_mode="offline_draft"
            )
            Phase4Pipeline(projects_root=Path(tmp)).run("p5-cli")

            out1 = io.StringIO()
            with redirect_stdout(out1):
                self.assertEqual(
                    cli_main(["prepare-storyboard", "p5-cli", "--projects-root", tmp]), 0
                )
            self.assertEqual(json.loads(out1.getvalue())["current_stage"], "STORYBOARD_APPROVAL")

            p2.decide_approval("p5-cli", WorkflowStage.STORYBOARD_APPROVAL, ApprovalStatus.APPROVED)
            out2 = io.StringIO()
            with redirect_stdout(out2):
                self.assertEqual(
                    cli_main(
                        ["edit-video", "p5-cli", "--width", "540", "--height", "960", "--projects-root", tmp]
                    ),
                    0,
                )
            data = json.loads(out2.getvalue())
            self.assertEqual(data["current_stage"], "VIDEO_EDITING")
            self.assertEqual(data["manifest"]["width"], 540)
            self.assertEqual(data["manifest"]["height"], 960)


if __name__ == "__main__":
    unittest.main()
