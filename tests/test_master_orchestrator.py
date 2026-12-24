"""End-to-end tests for MasterOrchestratorAgent and resumable run-e2e CLI."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.agents import MasterOrchestratorAgent, MasterOrchestratorInput
from shopee_studio.cli import main as cli_main
from shopee_studio.models import ApprovalStatus, ProductInput, WorkflowStage
from shopee_studio.pipeline import Phase2Pipeline


def _gen_clip(ffmpeg: str, path: Path) -> None:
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
            "testsrc=size=360x640:rate=25:duration=4",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=24000:duration=4",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )


def _gen_photo(ffmpeg: str, path: Path, color: str) -> None:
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
            f"color=c={color}:s=800x800:d=1",
            "-frames:v",
            "1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )


class TestMasterOrchestrator(unittest.TestCase):
    def test_resumable_e2e_stops_at_every_human_gate_and_exports_slideshow(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            clip = tmp_dir / "front.mp4"
            p1 = tmp_dir / "p1.jpg"
            p2 = tmp_dir / "p2.jpg"
            _gen_clip(ffmpeg, clip)
            _gen_photo(ffmpeg, p1, "0x2E86AB")
            _gen_photo(ffmpeg, p2, "0xF18F01")

            projects_root = tmp_dir / "projects"
            product = ProductInput(
                project_slug="orch-demo",
                product_title="Tumbler Stainless 500ml",
                description="Tumbler dinding ganda stainless steel 304 anti tumpah.",
                specifications={"Kapasitas": "500 ml", "Material": "Stainless steel 304"},
                price_display="Rp89.000",
                photo_paths=[str(p1), str(p2)],
                footage_paths=[str(clip)],
                language="id",
            )
            orch = MasterOrchestratorAgent()
            p2 = Phase2Pipeline(projects_root=projects_root)

            # 1. Initial run stops at SCRIPT_APPROVAL
            r1 = orch.run(
                MasterOrchestratorInput(
                    project_slug="orch-demo",
                    product_input=product,
                    llm_mode="offline",
                    voice_profile_id="offline_draft_id",
                    voice_mode="offline_draft",
                    width=540,
                    height=960,
                    fps=30,
                    render_slideshow=True,
                    projects_root=str(projects_root),
                )
            )
            self.assertEqual(r1.current_stage, WorkflowStage.SCRIPT_APPROVAL)
            self.assertEqual(r1.awaiting_human_gate, WorkflowStage.SCRIPT_APPROVAL)
            self.assertFalse(r1.auto_published)

            # 2. Re-running before approval remains blocked
            r1_wait = orch.run(
                MasterOrchestratorInput(
                    project_slug="orch-demo",
                    llm_mode="offline",
                    voice_profile_id="offline_draft_id",
                    voice_mode="offline_draft",
                    projects_root=str(projects_root),
                )
            )
            self.assertEqual(r1_wait.awaiting_human_gate, WorkflowStage.SCRIPT_APPROVAL)
            self.assertEqual(r1_wait.executed_phases, [])

            # 3. Approve script -> runs Phase 3, Phase 4, Phase 5 storyboard -> stops at STORYBOARD_APPROVAL
            p2.decide_approval("orch-demo", WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)
            r2 = orch.run(
                MasterOrchestratorInput(
                    project_slug="orch-demo",
                    llm_mode="offline",
                    voice_profile_id="offline_draft_id",
                    voice_mode="offline_draft",
                    width=540,
                    height=960,
                    fps=30,
                    render_slideshow=True,
                    projects_root=str(projects_root),
                )
            )
            self.assertEqual(r2.current_stage, WorkflowStage.STORYBOARD_APPROVAL)
            self.assertEqual(r2.awaiting_human_gate, WorkflowStage.STORYBOARD_APPROVAL)
            self.assertEqual(r2.executed_phases, ["phase3", "phase4", "phase5_storyboard"])

            # 4. Approve storyboard -> runs edit, post-production, slideshow -> stops at FINAL_APPROVAL
            p2.decide_approval("orch-demo", WorkflowStage.STORYBOARD_APPROVAL, ApprovalStatus.APPROVED)
            r3 = orch.run(
                MasterOrchestratorInput(
                    project_slug="orch-demo",
                    llm_mode="offline",
                    voice_profile_id="offline_draft_id",
                    voice_mode="offline_draft",
                    width=540,
                    height=960,
                    fps=30,
                    render_slideshow=True,
                    projects_root=str(projects_root),
                )
            )
            self.assertEqual(r3.current_stage, WorkflowStage.FINAL_APPROVAL)
            self.assertEqual(r3.awaiting_human_gate, WorkflowStage.FINAL_APPROVAL)
            self.assertIn("hd_slideshow", r3.executed_phases)
            self.assertTrue(r3.slideshow_mp4_path and Path(r3.slideshow_mp4_path).is_file())

            # 5. Approve final -> EXPORT_READY with auto_published=False & slideshow included
            p2.decide_approval("orch-demo", WorkflowStage.FINAL_APPROVAL, ApprovalStatus.APPROVED)
            r4 = orch.run(
                MasterOrchestratorInput(
                    project_slug="orch-demo",
                    projects_root=str(projects_root),
                )
            )
            self.assertEqual(r4.current_stage, WorkflowStage.EXPORT_READY)
            self.assertIsNone(r4.awaiting_human_gate)
            self.assertFalse(r4.auto_published)
            self.assertTrue(r4.export_manifest_path and Path(r4.export_manifest_path).is_file())
            manifest = json.loads(Path(r4.export_manifest_path).read_text(encoding="utf-8"))
            self.assertIn("final_slideshow_hd_mp4", manifest["artifacts"])
            self.assertFalse(manifest["auto_published"])

    def test_cli_run_e2e_from_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "sample-prod"
            folder.mkdir()
            (folder / "deskripsi.txt").write_text(
                "link:https://s.shopee.co.id/test123\n"
                "Tumbler Travel 500ml\n"
                "Bahan Stainless steel 304 tahan panas dan dingin untuk harian.\n",
                encoding="utf-8",
            )
            projects_root = Path(tmp) / "projects"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(
                    [
                        "run-e2e",
                        "cli-orch",
                        "--folder",
                        str(folder),
                        "--mode",
                        "offline",
                        "--projects-root",
                        str(projects_root),
                    ]
                )
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["current_stage"], "SCRIPT_APPROVAL")
            self.assertEqual(data["awaiting_human_gate"], "SCRIPT_APPROVAL")
            self.assertFalse(data["auto_published"])


if __name__ == "__main__":
    unittest.main()
