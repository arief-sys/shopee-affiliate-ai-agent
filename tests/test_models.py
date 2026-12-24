import unittest

from shopee_studio.models import (
    AudioQualityMetrics,
    CameraAngleType,
    ContentQualityMetrics,
    MediaOrigin,
    PlatformTarget,
    ProductInput,
    QualityReport,
    ShotSelectionItem,
    ShotSelectionPlan,
    VideoQualityMetrics,
)


class TestModels(unittest.TestCase):
    def test_product_input_defaults(self):
        item = ProductInput(project_slug="demo", product_title="Stainless Tumbler 500ml")
        self.assertEqual(item.language, "id")
        self.assertEqual(
            item.target_platforms,
            [
                PlatformTarget.SHOPEE_VIDEO,
                PlatformTarget.TIKTOK,
                PlatformTarget.INSTAGRAM_REELS,
            ],
        )

    def test_camera_angle_taxonomy_count(self):
        self.assertEqual(len(CameraAngleType), 16)

    def test_quality_report_blocks_export_on_critical_failure(self):
        report = QualityReport(
            video=VideoQualityMetrics(
                width=1080,
                height=1920,
                fps=30.0,
                duration_sec=25.0,
                video_codec="h264",
                audio_codec="aac",
                black_frames_detected=True,
            ),
            audio=AudioQualityMetrics(audio_present=True),
            content=ContentQualityMetrics(
                product_facts_verified=True,
                affiliate_disclosure_present=False,
                visual_authenticity_ok=True,
            ),
            export_ready=True,
        )
        self.assertFalse(report.export_ready)
        self.assertTrue(any("Black frames" in f for f in report.critical_failures))
        self.assertTrue(any("Affiliate disclosure" in f for f in report.critical_failures))

    def test_quality_report_passes_when_all_critical_checks_ok(self):
        report = QualityReport(
            video=VideoQualityMetrics(
                width=1080,
                height=1920,
                fps=30.0,
                duration_sec=25.0,
                video_codec="h264",
                audio_codec="aac",
            ),
            audio=AudioQualityMetrics(audio_present=True, clipping_detected=False),
            content=ContentQualityMetrics(
                product_facts_verified=True,
                affiliate_disclosure_present=True,
                visual_authenticity_ok=True,
            ),
            export_ready=True,
        )
        self.assertTrue(report.export_ready)
        self.assertEqual(report.critical_failures, [])

    def test_shot_selection_supports_synthetic_origin(self):
        plan = ShotSelectionPlan(
            shots=[
                ShotSelectionItem(
                    sequence_index=1,
                    scene_number=1,
                    clip_id="clip_01",
                    source_start_sec=0.0,
                    source_end_sec=2.0,
                    target_duration_sec=2.0,
                    angle=CameraAngleType.THREE_QUARTER,
                    origin=MediaOrigin.SYNTHETIC_AI_MEDIA,
                    synthetic_disclosure="AI-generated transition B-roll",
                )
            ],
            total_duration_sec=2.0,
            contains_synthetic_media=True,
        )
        self.assertTrue(plan.contains_synthetic_media)
        self.assertEqual(plan.shots[0].origin, MediaOrigin.SYNTHETIC_AI_MEDIA)


if __name__ == "__main__":
    unittest.main()
