import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.agents import (
    CaptionAgent,
    CaptionAgentInput,
    ProductIntelligenceAgent,
    QualityAssuranceAgent,
    QualityAssuranceInput,
    SocialPackagingAgent,
    SocialPackagingInput,
)
from shopee_studio.ingest import load_product_folder
from shopee_studio.models import (
    ApprovalStatus,
    AudioSegment,
    PlatformTarget,
    ProductInput,
    ProductIntelligence,
    SceneScript,
    ShotSelectionPlan,
    SocialPackagingBundle,
    SocialPostCopy,
    VerifiedFact,
    VideoScript,
    VoiceoverMetadata,
    VoiceProfile,
    WorkflowStage,
)
from shopee_studio.models.production import OnScreenCaptionTrack
from shopee_studio.pipeline import (
    Phase2Pipeline,
    Phase3Pipeline,
    Phase4Pipeline,
    Phase5Pipeline,
    Phase7Pipeline,
)
from shopee_studio.video import probe_rendered_mp4
from shopee_studio.workflow import WorkflowError


def _gen_color_mp4(dst: Path, color: str, duration: float = 2.0) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg must be installed for Phase 7 tests"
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


class TestPhase7EndToEnd(unittest.TestCase):
    def test_caption_and_social_packaging_agents(self):
        with tempfile.TemporaryDirectory() as tmp:
            vo = VoiceoverMetadata(
                provider="offline_draft",
                model_id="offline_draft_not_for_production",
                voice_profile=VoiceProfile(
                    profile_id="p", provider="offline_draft", voice_name="local", language="id"
                ),
                duration_sec=4.0,
                segments=[
                    AudioSegment(
                        segment_index=1,
                        scene_number=1,
                        text="Rompi Taslan Waterproof isi dakron 6 oz!",
                        start_sec=0.0,
                        end_sec=4.0,
                    )
                ],
            )
            script = VideoScript(
                language="id",
                scenes=[SceneScript(scene_number=1, beat_label="Hook", voiceover_text=vo.segments[0].text, duration_sec=4.0)],
            )
            cap = CaptionAgent().run(
                CaptionAgentInput(voiceover=vo, script=script, output_dir=tmp)
            )
            ass_text = Path(cap.captions_ass_path).read_text(encoding="utf-8")
            self.assertIn("PlayResX: 1080", ass_text)
            self.assertIn("PlayResY: 1920", ass_text)
            self.assertIn(r"\c&H00D7FF&", ass_text)

            prod = ProductInput(project_slug="rompi", product_title="MnG Rompi Taslan Waterproof")
            intel = ProductIntelligence(
                product_title=prod.product_title,
                category="fashion",
                verified_facts=[VerifiedFact(claim="Bahan Taslan Waterproof", source="spec")],
                features=["Bahan Utama: Taslan Waterproof", "Isi Dakron: 6 oz"],
            )
            soc = SocialPackagingAgent().run(
                SocialPackagingInput(product_input=prod, product_intelligence=intel, script=script, output_dir=tmp)
            )
            self.assertEqual(len(soc.bundle.posts), 3)
            platforms = {p.platform for p in soc.bundle.posts}
            self.assertEqual(
                platforms,
                {PlatformTarget.SHOPEE_VIDEO, PlatformTarget.TIKTOK, PlatformTarget.INSTAGRAM_REELS},
            )
            # Platform copy MUST be distinct
            self.assertEqual(len({p.opening_line for p in soc.bundle.posts}), 3)
            self.assertEqual(len({p.description for p in soc.bundle.posts}), 3)
            for p in soc.bundle.posts:
                self.assertTrue(p.affiliate_disclosure.strip())

    def test_qa_blocks_missing_disclosure_and_corrupt_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_bundle = SocialPackagingBundle(
                posts=[
                    SocialPostCopy(
                        platform=PlatformTarget.SHOPEE_VIDEO,
                        opening_line="Halo",
                        description="Desc",
                        cta="Cek link",
                        affiliate_disclosure="",
                    )
                ]
            )
            qa = QualityAssuranceAgent().run(
                QualityAssuranceInput(
                    rendered_mp4_path=str(Path(tmp) / "missing.mp4"),
                    product_intelligence=ProductIntelligence(product_title="X"),
                    storyboard_plan=ShotSelectionPlan(),
                    caption_track=OnScreenCaptionTrack(),
                    social_bundle=bad_bundle,
                    output_dir=tmp,
                )
            )
            self.assertFalse(qa.report.export_ready)
            self.assertGreater(len(qa.report.critical_failures), 0)

    def test_load_product_folder_handles_halal_belum_ada(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "mng-test"
            folder.mkdir()
            (folder / "deskripsi.txt").write_text(
                "MnG Rompi Taslan Waterproof\nMerek\nMnG\nSertifikat Halal\nBelum Ada\n"
                "Bahan Non Halal\nTidak mengandung bahan Non Halal\n"
                "Klik +Tas untuk mendapatkan Tas slempang Gratis\n"
                "-Isi Dakron: 6 oz, ringan dan hangat.\n",
                encoding="utf-8",
            )
            (folder / "foto1.jpeg").write_bytes(b"fake")
            (folder / "video1.mp4").write_bytes(b"fake")
            prod = load_product_folder(folder)
            self.assertEqual(prod.product_title, "MnG Rompi Taslan Waterproof")
            self.assertEqual(prod.specifications.get("Merek"), "MnG")
            self.assertEqual(prod.specifications.get("Sertifikat Halal"), "Belum Ada")
            self.assertEqual(len(prod.offers), 1)
            self.assertEqual(len(prod.photo_paths), 1)
            self.assertEqual(len(prod.footage_paths), 1)

    def test_fashion_category_and_feature_priority_for_rompi(self):
        prod = ProductInput(
            project_slug="rompi-prio",
            product_title="MnG Rompi Taslan Waterproof Tebal Hoodie Outdoor",
            description="Stylish dan praktis untuk cuaca dingin maupun musim hujan.",
            specifications={
                "Stok": "TERSEDIA",
                "Merek": "MnG",
                "Bahan Utama": "Taslan Waterproof",
                "Isi Dakron": "6 oz",
                "Furing": "Asahi",
                "Sertifikat Halal": "Belum Ada",
            },
            language="id",
        )
        intel = ProductIntelligenceAgent().run(prod)
        self.assertEqual(intel.category, "fashion")
        self.assertTrue(intel.features[0].startswith("Bahan Utama"))
        self.assertNotIn("Stok: TERSEDIA", intel.features)
        self.assertNotIn("Merek: MnG", intel.features)
        self.assertTrue(any("Belum Ada" in lim for lim in intel.limitations))

    def test_full_16_stage_e2e_to_export_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip_f = _gen_color_mp4(Path(tmp) / "clip_front.mp4", "red", 2.0)
            clip_m = _gen_color_mp4(Path(tmp) / "clip_macro.mp4", "blue", 2.0)

            prod = ProductInput(
                project_slug="e2e-16",
                product_title="Rompi Taslan Waterproof",
                description="Rompi outdoor ringan berbahan taslan.",
                specifications={"Bahan": "Taslan", "Isi Dakron": "6 oz"},
                footage_paths=[str(clip_f), str(clip_m)],
                language="id",
            )
            p2 = Phase2Pipeline(projects_root=Path(tmp))
            p2.run(prod, requested_mode="offline")
            p2.decide_approval("e2e-16", WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)

            Phase3Pipeline(projects_root=Path(tmp)).run(
                "e2e-16", profile_id="offline_draft_id", provider_mode="offline_draft"
            )
            Phase4Pipeline(projects_root=Path(tmp)).run("e2e-16")

            p5 = Phase5Pipeline(projects_root=Path(tmp))
            p5.prepare_storyboard("e2e-16")
            p2.decide_approval("e2e-16", WorkflowStage.STORYBOARD_APPROVAL, ApprovalStatus.APPROVED)
            p5.edit_video("e2e-16", width=540, height=960, fps=30, preset="ultrafast")

            p7 = Phase7Pipeline(projects_root=Path(tmp))
            post = p7.run_post_production("e2e-16", width=540, height=960, fps=30, preset="ultrafast", margin_v=210)
            self.assertEqual(post.current_stage, WorkflowStage.FINAL_APPROVAL)
            self.assertTrue(post.awaiting_human_approval)
            self.assertTrue(post.quality_report.export_ready)
            mp4_info = probe_rendered_mp4(Path(post.final_mp4_path))
            self.assertEqual(mp4_info["video_codec"], "h264")
            self.assertEqual(mp4_info["audio_codec"], "aac")

            with self.assertRaises(WorkflowError):
                p7.finalize_export("e2e-16")

            p2.decide_approval("e2e-16", WorkflowStage.FINAL_APPROVAL, ApprovalStatus.APPROVED)
            exp = p7.finalize_export("e2e-16")
            self.assertEqual(exp.current_stage, WorkflowStage.EXPORT_READY)
            self.assertFalse(exp.auto_published)
            self.assertTrue(Path(exp.package_manifest_path).is_file())


if __name__ == "__main__":
    unittest.main()
