import tempfile
import unittest
from pathlib import Path

from shopee_studio.models import (
    ApprovalStatus,
    AudioQualityMetrics,
    ContentQualityMetrics,
    QualityReport,
    VideoQualityMetrics,
    WORKFLOW_ORDER,
    WorkflowStage,
)
from shopee_studio.workflow import ProductionWorkflowEngine, STAGE_SPECS, WorkflowError


def _passing_qa() -> QualityReport:
    return QualityReport(
        video=VideoQualityMetrics(
            width=1080,
            height=1920,
            fps=30.0,
            duration_sec=30.0,
            video_codec="h264",
            audio_codec="aac",
        ),
        audio=AudioQualityMetrics(audio_present=True),
        content=ContentQualityMetrics(
            product_facts_verified=True,
            affiliate_disclosure_present=True,
            visual_authenticity_ok=True,
        ),
        export_ready=True,
    )


def _failing_qa() -> QualityReport:
    return QualityReport(
        video=VideoQualityMetrics(width=1080, height=1920, fps=30.0, corrupt_media=True),
        audio=AudioQualityMetrics(audio_present=False),
        content=ContentQualityMetrics(
            product_facts_verified=False,
            affiliate_disclosure_present=False,
            visual_authenticity_ok=False,
        ),
        export_ready=True,
    )


class TestWorkflowEngine(unittest.TestCase):
    def test_all_16_stages_defined(self):
        self.assertEqual(len(WORKFLOW_ORDER), 16)
        self.assertEqual(set(STAGE_SPECS.keys()), set(WORKFLOW_ORDER))

    def test_skipping_stage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = ProductionWorkflowEngine(Path(tmp))
            state = engine.init_project("p1", "Test Product")
            with self.assertRaises(WorkflowError):
                engine.advance_stage(state, WorkflowStage.MARKETING_RESEARCH)

    def test_approval_gate_blocks_until_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = ProductionWorkflowEngine(Path(tmp))
            state = engine.init_project("p2", "Test Product")
            for stage in [
                WorkflowStage.PRODUCT_ANALYSIS,
                WorkflowStage.MARKETING_RESEARCH,
                WorkflowStage.CREATIVE_BRIEF,
                WorkflowStage.SCRIPT_GENERATION,
                WorkflowStage.SCRIPT_APPROVAL,
            ]:
                engine.advance_stage(state, stage)

            with self.assertRaises(WorkflowError):
                engine.advance_stage(state, WorkflowStage.VOICE_GENERATION)

            engine.record_approval(state, WorkflowStage.SCRIPT_APPROVAL, ApprovalStatus.APPROVED)
            engine.advance_stage(state, WorkflowStage.VOICE_GENERATION)
            self.assertEqual(state.current_stage, WorkflowStage.VOICE_GENERATION)

            reloaded = engine.load_state("p2")
            self.assertEqual(reloaded.current_stage, WorkflowStage.VOICE_GENERATION)
            self.assertTrue(engine.can_skip_stage(reloaded, WorkflowStage.SCRIPT_APPROVAL))

    def test_qa_failure_blocks_final_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = ProductionWorkflowEngine(Path(tmp))
            state = engine.init_project("p3", "Test Product")
            for stage in WORKFLOW_ORDER[1:]:
                if state.current_stage in {
                    WorkflowStage.SCRIPT_APPROVAL,
                    WorkflowStage.STORYBOARD_APPROVAL,
                    WorkflowStage.FINAL_APPROVAL,
                }:
                    engine.record_approval(state, state.current_stage, ApprovalStatus.APPROVED)

                if state.current_stage == WorkflowStage.QUALITY_CONTROL:
                    with self.assertRaises(WorkflowError):
                        engine.advance_stage(state, stage, quality_report=_failing_qa())
                    engine.advance_stage(state, stage, quality_report=_passing_qa())
                else:
                    engine.advance_stage(state, stage)

            self.assertEqual(state.current_stage, WorkflowStage.EXPORT_READY)


if __name__ == "__main__":
    unittest.main()
