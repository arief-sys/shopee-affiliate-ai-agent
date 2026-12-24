"""Resumable Phase 7 pipeline: VIDEO_EDITING -> CAPTION_GENERATION -> RENDERING -> QUALITY_CONTROL -> FINAL_APPROVAL -> EXPORT_READY."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from pydantic import BaseModel

from shopee_studio.agents.caption import CaptionAgent, CaptionAgentInput
from shopee_studio.agents.quality_assurance import QualityAssuranceAgent, QualityAssuranceInput
from shopee_studio.agents.social_packaging import SocialPackagingAgent, SocialPackagingInput
from shopee_studio.agents.video_editor import VideoEditorAgent, VideoEditorInput
from shopee_studio.models.audio import VoiceoverMetadata
from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.footage import FootageInventory, ShotSelectionPlan
from shopee_studio.models.product import ProductInput, ProductIntelligence
from shopee_studio.models.production import QualityReport, SocialPackagingBundle
from shopee_studio.models.script import VideoScript
from shopee_studio.models.workflow import WORKFLOW_ORDER, WorkflowStage
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine, WorkflowError


class Phase7PostResult(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    captions_ass_path: str
    captions_json_path: str
    final_mp4_path: str
    social_packaging_path: str
    quality_report_path: str
    quality_report: QualityReport
    awaiting_human_approval: bool


class ExportPackageResult(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    package_manifest_path: str
    artifacts: Dict[str, str]
    auto_published: bool = False


class Phase7Pipeline:
    """Runs captions, burned-in final MP4 render, social packaging, QA gate, and export handoff."""

    def __init__(self, projects_root: Path | None = None) -> None:
        self.engine = ProductionWorkflowEngine(projects_root or DEFAULT_PROJECTS_ROOT)
        self.caption_agent = CaptionAgent()
        self.editor_agent = VideoEditorAgent()
        self.social_agent = SocialPackagingAgent()
        self.qa_agent = QualityAssuranceAgent()

    def run_post_production(
        self,
        slug: str,
        *,
        width: int = 1080,
        height: int = 1920,
        fps: int = 30,
        preset: str = "veryfast",
        margin_v: int = 420,
    ) -> Phase7PostResult:
        state = self.engine.load_state(slug)
        cur_idx = WORKFLOW_ORDER.index(state.current_stage)
        edit_idx = WORKFLOW_ORDER.index(WorkflowStage.VIDEO_EDITING)
        if cur_idx < edit_idx:
            raise WorkflowError(
                f"Cannot run Phase 7 post-production for '{slug}': current stage is "
                f"'{state.current_stage.value}', must reach '{WorkflowStage.VIDEO_EDITING.value}' first."
            )

        artifacts_dir = self.engine.projects_root / slug / "artifacts"
        prod_in = ProductInput.model_validate_json(
            (artifacts_dir / "product_input.json").read_text(encoding="utf-8")
        )
        intel = ProductIntelligence.model_validate_json(
            (artifacts_dir / "product_intelligence.json").read_text(encoding="utf-8")
        )
        scripts = sorted(artifacts_dir.glob("video_script_v*.json"))
        if not scripts:
            raise FileNotFoundError(f"No video_script_v*.json found in {artifacts_dir}")
        script = VideoScript.model_validate_json(scripts[-1].read_text(encoding="utf-8"))
        vo_meta = VoiceoverMetadata.model_validate_json(
            (artifacts_dir / "audio" / "voiceover_metadata.json").read_text(encoding="utf-8")
        )
        storyboard = ShotSelectionPlan.model_validate_json(
            (artifacts_dir / "visual" / "storyboard_manifest.json").read_text(encoding="utf-8")
        )
        inventory = FootageInventory.model_validate_json(
            (artifacts_dir / "footage" / "FOOTAGE_INVENTORY.JSON").read_text(encoding="utf-8")
        )

        # 1. CAPTION_GENERATION
        cap_out = self.caption_agent.run(
            CaptionAgentInput(
                voiceover=vo_meta,
                script=script,
                output_dir=str(artifacts_dir / "captions"),
                width=width,
                height=height,
                margin_v=margin_v,
            )
        )
        if state.current_stage == WorkflowStage.VIDEO_EDITING:
            self.engine.advance_stage(
                state, WorkflowStage.CAPTION_GENERATION, artifact_path=cap_out.captions_json_path
            )

        # 2. RENDERING (burns in mobile-safe ASS captions)
        render_out = self.editor_agent.run(
            VideoEditorInput(
                script=script,
                shot_plan=storyboard,
                inventory=inventory,
                voiceover_wav=vo_meta.output_wav_path,
                output_dir=str(artifacts_dir / "render"),
                output_filename="final_video_1080x1920.mp4",
                width=width,
                height=height,
                fps=fps,
                preset=preset,
                subtitle_ass_path=cap_out.captions_ass_path,
            )
        )
        if state.current_stage == WorkflowStage.CAPTION_GENERATION:
            self.engine.advance_stage(
                state, WorkflowStage.RENDERING, artifact_path=render_out.manifest.output_mp4_path
            )

        # 3. Social Packaging (platform-distinct copy + mandatory affiliate disclosures)
        social_out = self.social_agent.run(
            SocialPackagingInput(
                product_input=prod_in,
                product_intelligence=intel,
                script=script,
                output_dir=str(artifacts_dir / "social"),
            )
        )

        # 4. QUALITY_CONTROL
        qa_out = self.qa_agent.run(
            QualityAssuranceInput(
                rendered_mp4_path=render_out.manifest.output_mp4_path,
                product_intelligence=intel,
                storyboard_plan=storyboard,
                caption_track=cap_out.caption_track,
                social_bundle=social_out.bundle,
                output_dir=str(artifacts_dir / "qa"),
                expected_width=width,
                expected_height=height,
            )
        )
        if state.current_stage == WorkflowStage.RENDERING:
            self.engine.advance_stage(
                state, WorkflowStage.QUALITY_CONTROL, artifact_path=qa_out.quality_report_path
            )

        awaiting = False
        if qa_out.report.export_ready and state.current_stage == WorkflowStage.QUALITY_CONTROL:
            self.engine.advance_stage(
                state,
                WorkflowStage.FINAL_APPROVAL,
                quality_report=qa_out.report,
                artifact_path=qa_out.quality_report_path,
            )
            awaiting = True

        return Phase7PostResult(
            project_slug=slug,
            current_stage=state.current_stage,
            captions_ass_path=cap_out.captions_ass_path,
            captions_json_path=cap_out.captions_json_path,
            final_mp4_path=render_out.manifest.output_mp4_path,
            social_packaging_path=social_out.social_packaging_path,
            quality_report_path=qa_out.quality_report_path,
            quality_report=qa_out.report,
            awaiting_human_approval=awaiting,
        )

    def finalize_export(self, slug: str) -> ExportPackageResult:
        state = self.engine.load_state(slug)
        approval = state.approvals.get(WorkflowStage.FINAL_APPROVAL.value)
        if not approval or approval.status != ApprovalStatus.APPROVED:
            raise WorkflowError(
                f"Cannot finalize export for '{slug}': FINAL_APPROVAL must be explicitly approved first."
            )

        artifacts_dir = self.engine.projects_root / slug / "artifacts"
        bundle_map = {
            "final_mp4": str(artifacts_dir / "render" / "final_video_1080x1920.mp4"),
            "voiceover_wav": str(artifacts_dir / "audio" / "voiceover.wav"),
            "captions_ass": str(artifacts_dir / "captions" / "captions.ass"),
            "captions_json": str(artifacts_dir / "captions" / "on_screen_captions.json"),
            "social_packaging": str(artifacts_dir / "social" / "social_packaging.json"),
            "quality_report": str(artifacts_dir / "qa" / "quality_report.json"),
            "contact_sheet": str(artifacts_dir / "footage" / "CONTACT_SHEET.JPG"),
            "shot_selection": str(artifacts_dir / "footage" / "SHOT_SELECTION.JSON"),
        }
        slideshow_mp4 = artifacts_dir / "render" / "final_slideshow_hd_1080x1920.mp4"
        if slideshow_mp4.is_file():
            bundle_map["final_slideshow_hd_mp4"] = str(slideshow_mp4)
        slideshow_qa = artifacts_dir / "qa_slideshow" / "quality_report.json"
        if slideshow_qa.is_file():
            bundle_map["slideshow_quality_report"] = str(slideshow_qa)

        exports_dir = artifacts_dir / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = exports_dir / "production_package_manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "project_slug": slug,
                    "status": WorkflowStage.EXPORT_READY.value,
                    "auto_published": False,
                    "note": "Ready for human review & manual publishing to Shopee Video, TikTok, and Instagram Reels.",
                    "artifacts": bundle_map,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        if state.current_stage == WorkflowStage.FINAL_APPROVAL:
            self.engine.advance_stage(
                state, WorkflowStage.EXPORT_READY, artifact_path=str(manifest_path)
            )

        return ExportPackageResult(
            project_slug=slug,
            current_stage=state.current_stage,
            package_manifest_path=str(manifest_path),
            artifacts=bundle_map,
            auto_published=False,
        )
