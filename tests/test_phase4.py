import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.cli import main as cli_main
from shopee_studio.footage import (
    build_contact_sheet,
    classify_camera_angles,
    detect_scenes,
    extract_best_moments,
    probe_video_clip,
    select_shots_for_script,
)
from shopee_studio.models import (
    ApprovalStatus,
    CameraAngleRecord,
    CameraAngleType,
    ClipMetadata,
    FootageInventory,
    ProductInput,
    SceneScript,
    VideoScript,
    WorkflowStage,
)
from shopee_studio.pipeline import Phase2Pipeline, Phase3Pipeline, Phase4Pipeline
from shopee_studio.workflow import WorkflowError


def _gen_color_mp4(dst: Path, color: str = "blue", duration: float = 2.0) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg must be installed for Phase 4 tests"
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


def _gen_cut_mp4(dst: Path) -> Path:
    """Create a 2-second MP4 with a hard red -> blue scene cut at 1.0s."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg must be installed for Phase 4 tests"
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
            "color=c=red:s=640x360:d=1.0:r=30",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=640x360:d=1.0:r=30",
            "-filter_complex",
            "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map",
            "[v]",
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


class TestPhase4Footage(unittest.TestCase):
    def test_scdet_detects_real_cut_and_contact_sheet_renders(self):
        with tempfile.TemporaryDirectory() as tmp:
            cut_clip = _gen_cut_mp4(Path(tmp) / "clip_front.mp4")
            macro_clip = _gen_color_mp4(Path(tmp) / "clip_macro.mp4", "green", 2.0)
            unlabeled_clip = _gen_color_mp4(Path(tmp) / "raw_clip_01.mp4", "yellow", 2.0)

            meta_front = probe_video_clip(cut_clip, "clip_01")
            self.assertEqual(meta_front.width, 640)
            self.assertEqual(meta_front.height, 360)
            self.assertAlmostEqual(meta_front.duration_sec, 2.0, delta=0.2)

            scenes = detect_scenes(cut_clip, "clip_01", duration_sec=meta_front.duration_sec, threshold=10.0)
            self.assertGreaterEqual(len(scenes), 2, f"Expected >=2 scenes from red->blue cut, got {scenes}")

            angles_front = classify_camera_angles(meta_front, scenes)
            self.assertEqual(angles_front[0].angle, CameraAngleType.FRONT)

            meta_macro = probe_video_clip(macro_clip, "clip_02")
            meta_raw = probe_video_clip(unlabeled_clip, "clip_03")
            angles_raw = classify_camera_angles(
                meta_raw,
                detect_scenes(unlabeled_clip, "clip_03", duration_sec=meta_raw.duration_sec),
            )
            self.assertEqual(angles_raw[0].angle, CameraAngleType.UNKNOWN)
            self.assertFalse(angles_raw[0].is_synthetic)

            sheet = build_contact_sheet([meta_front, meta_macro, meta_raw], Path(tmp) / "CONTACT_SHEET.JPG")
            sheet_path = Path(sheet.output_path)
            self.assertTrue(sheet_path.is_file())
            self.assertGreater(sheet_path.stat().st_size, 1000)

    def test_director_matches_angle_to_narration_purpose(self):
        with tempfile.TemporaryDirectory() as tmp:
            p_front = _gen_color_mp4(Path(tmp) / "clip_front.mp4", "white", 3.0)
            p_macro = _gen_color_mp4(Path(tmp) / "clip_macro.mp4", "green", 3.0)
            p_life = _gen_color_mp4(Path(tmp) / "clip_lifestyle.mp4", "cyan", 3.0)

            clips = [
                probe_video_clip(p_front, "clip_01"),
                probe_video_clip(p_macro, "clip_02"),
                probe_video_clip(p_life, "clip_03"),
            ]
            angles = []
            for c in clips:
                angles.extend(
                    classify_camera_angles(
                        c, detect_scenes(Path(c.file_path), c.clip_id, duration_sec=c.duration_sec)
                    )
                )
            inv = FootageInventory(clips=clips, total_duration_sec=9.0)
            moments = extract_best_moments(clips, angles)
            script = VideoScript(
                scenes=[
                    SceneScript(
                        scene_number=1,
                        beat_label="Hook",
                        voiceover_text="Lihat tampilan depan!",
                        duration_sec=1.0,
                        suggested_shot_purpose="quick_impact",
                    ),
                    SceneScript(
                        scene_number=2,
                        beat_label="Detail",
                        voiceover_text="Zoom detail material!",
                        duration_sec=1.5,
                        suggested_shot_purpose="detail_insert",
                    ),
                    SceneScript(
                        scene_number=3,
                        beat_label="Demo",
                        voiceover_text="Dipakai harian!",
                        duration_sec=4.0,
                        suggested_shot_purpose="demonstration",
                    ),
                ]
            )
            plan = select_shots_for_script(script, inv, angles, moments)
            self.assertFalse(plan.contains_synthetic_media)
            self.assertEqual(plan.shots[0].angle, CameraAngleType.FRONT)
            self.assertEqual(plan.shots[1].angle, CameraAngleType.MACRO)
            self.assertEqual(plan.shots[2].angle, CameraAngleType.LIFESTYLE)

    def test_phase4_pipeline_order_and_all_6_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip_f = _gen_cut_mp4(Path(tmp) / "clip_front.mp4")
            clip_m = _gen_color_mp4(Path(tmp) / "clip_macro.mp4", "green", 2.0)

            prod = ProductInput(
                project_slug="p4-demo",
                product_title="Tumbler Stainless 500ml",
                description="Dinding ganda stainless steel 304.",
                specifications={"Kapasitas": "500 ml"},
                footage_paths=[str(clip_f), str(clip_m)],
                language="id",
            )
            p2 = Phase2Pipeline(projects_root=Path(tmp))
            p2.run(prod, requested_mode="offline")

            p4 = Phase4Pipeline(projects_root=Path(tmp))
            with self.assertRaises(WorkflowError):
                p4.run("p4-demo")

            p2.decide_approval("p4-demo", WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)
            Phase3Pipeline(projects_root=Path(tmp)).run(
                "p4-demo", profile_id="offline_draft_id", provider_mode="offline_draft"
            )

            res = p4.run("p4-demo")
            self.assertEqual(res.current_stage, WorkflowStage.FOOTAGE_ANALYSIS)
            self.assertEqual(res.clip_count, 2)
            self.assertGreaterEqual(res.scene_count, 3)
            self.assertGreater(res.shot_count, 0)
            self.assertFalse(res.contains_synthetic_media)
            for name in (
                "FOOTAGE_INVENTORY.JSON",
                "CAMERA_ANGLES.JSON",
                "SCENE_DETECTION.JSON",
                "BEST_MOMENTS.JSON",
                "SHOT_SELECTION.JSON",
                "CONTACT_SHEET.JPG",
            ):
                self.assertIn(name, res.artifact_paths)
                self.assertTrue(Path(res.artifact_paths[name]).is_file())

    def test_director_diversifies_scenes_within_single_long_clip(self):
        clip = ClipMetadata(
            clip_id="clip_01",
            file_path="long.mp4",
            duration_sec=18.0,
            width=1080,
            height=1920,
            fps=30.0,
        )
        inv = FootageInventory(clips=[clip], total_duration_sec=18.0)
        angles = [
            CameraAngleRecord(
                clip_id="clip_01",
                start_sec=float(i * 3),
                end_sec=float((i + 1) * 3),
                angle=CameraAngleType.UNKNOWN,
                confidence=0.35,
            )
            for i in range(6)
        ]
        moments = extract_best_moments([clip], angles)
        script = VideoScript(
            scenes=[
                SceneScript(scene_number=1, beat_label="Hook", voiceover_text="a", duration_sec=2.0, suggested_shot_purpose="product_showcase"),
                SceneScript(scene_number=2, beat_label="Demo", voiceover_text="b", duration_sec=2.0, suggested_shot_purpose="product_showcase"),
                SceneScript(scene_number=3, beat_label="Proof", voiceover_text="c", duration_sec=2.0, suggested_shot_purpose="product_showcase"),
                SceneScript(scene_number=4, beat_label="CTA", voiceover_text="d", duration_sec=2.0, suggested_shot_purpose="product_showcase"),
            ]
        )
        plan = select_shots_for_script(script, inv, angles, moments)
        starts = [s.source_start_sec for s in plan.shots]
        self.assertEqual(len(starts), len(set(starts)), f"Expected diverse scenes, got {starts}")

    def test_cli_inspect_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = _gen_color_mp4(Path(tmp) / "sample_side.mp4", "blue", 1.5)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(cli_main(["inspect-clip", str(clip)]), 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["clip"]["width"], 640)
            self.assertEqual(data["angles"][0]["angle"], "side")


if __name__ == "__main__":
    unittest.main()
