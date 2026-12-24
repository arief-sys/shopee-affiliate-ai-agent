"""Resumable Phase 5 pipeline: FOOTAGE_ANALYSIS -> VISUAL_PRODUCTION -> STORYBOARD_APPROVAL -> VIDEO_EDITING."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel

from shopee_studio.agents.video_editor import VideoEditorAgent, VideoEditorInput
from shopee_studio.agents.visual_production import (
    VisualProductionAgent,
    VisualProductionInput,
)
from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.footage import FootageInventory, ShotSelectionItem, ShotSelectionPlan
from shopee_studio.models.script import VideoScript
from shopee_studio.models.workflow import WORKFLOW_ORDER, WorkflowStage
from shopee_studio.video.editor import EditManifest
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine, WorkflowError


class StoryboardPrepResult(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    storyboard_manifest_path: str
    synthetic_count: int
    awaiting_human_approval: bool = True


class Phase5EditResult(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    edit_manifest_path: str
    manifest: EditManifest
    hyperframes_files: Dict[str, str]


class Phase5Pipeline:
    """Manages Visual Production, STORYBOARD_APPROVAL gate, and real FFmpeg 1080x1920 editing."""

    def __init__(self, projects_root: Path | None = None) -> None:
        self.engine = ProductionWorkflowEngine(projects_root or DEFAULT_PROJECTS_ROOT)
        self.visual_agent = VisualProductionAgent()
        self.editor_agent = VideoEditorAgent()

    def prepare_storyboard(
        self,
        slug: str,
        *,
        synthetic_inserts: Optional[List[ShotSelectionItem]] = None,
        force: bool = False,
    ) -> StoryboardPrepResult:
        state = self.engine.load_state(slug)
        cur_idx = WORKFLOW_ORDER.index(state.current_stage)
        foot_idx = WORKFLOW_ORDER.index(WorkflowStage.FOOTAGE_ANALYSIS)
        if cur_idx < foot_idx:
            raise WorkflowError(
                f"Cannot prepare storyboard for '{slug}': current stage is '{state.current_stage.value}', "
                f"must reach '{WorkflowStage.FOOTAGE_ANALYSIS.value}' first."
            )

        artifacts_dir = self.engine.projects_root / slug / "artifacts"
        footage_dir = artifacts_dir / "footage"
        visual_dir = artifacts_dir / "visual"
        manifest_path = visual_dir / "storyboard_manifest.json"

        if (
            not force
            and not synthetic_inserts
            and manifest_path.is_file()
            and self.engine.can_skip_stage(state, WorkflowStage.VISUAL_PRODUCTION)
        ):
            sb = ShotSelectionPlan.model_validate_json(manifest_path.read_text(encoding="utf-8"))
            approval = state.approvals.get(WorkflowStage.STORYBOARD_APPROVAL.value)
            awaiting = not (approval and approval.status == ApprovalStatus.APPROVED)
            return StoryboardPrepResult(
                project_slug=slug,
                current_stage=state.current_stage,
                storyboard_manifest_path=str(manifest_path),
                synthetic_count=1 if sb.contains_synthetic_media else 0,
                awaiting_human_approval=awaiting,
            )

        shot_plan = ShotSelectionPlan.model_validate_json(
            (footage_dir / "SHOT_SELECTION.JSON").read_text(encoding="utf-8")
        )
        inventory = FootageInventory.model_validate_json(
            (footage_dir / "FOOTAGE_INVENTORY.JSON").read_text(encoding="utf-8")
        )

        out = self.visual_agent.run(
            VisualProductionInput(
                shot_plan=shot_plan,
                inventory=inventory,
                output_dir=str(visual_dir),
                synthetic_inserts=synthetic_inserts or [],
            )
        )

        if state.current_stage == WorkflowStage.FOOTAGE_ANALYSIS:
            self.engine.advance_stage(
                state, WorkflowStage.VISUAL_PRODUCTION, artifact_path=out.storyboard_manifest_path
            )
            self.engine.advance_stage(
                state, WorkflowStage.STORYBOARD_APPROVAL, artifact_path=out.storyboard_manifest_path
            )
        elif state.current_stage == WorkflowStage.VISUAL_PRODUCTION:
            self.engine.advance_stage(
                state, WorkflowStage.STORYBOARD_APPROVAL, artifact_path=out.storyboard_manifest_path
            )
        else:
            self.engine.save_checkpoint(
                state,
                WorkflowStage.VISUAL_PRODUCTION,
                artifact_path=out.storyboard_manifest_path,
                approved=True,
                summary=f"Storyboard refreshed (synthetic_count={out.synthetic_count})",
            )

        approval = state.approvals.get(WorkflowStage.STORYBOARD_APPROVAL.value)
        awaiting = not (approval and approval.status == ApprovalStatus.APPROVED)
        return StoryboardPrepResult(
            project_slug=slug,
            current_stage=state.current_stage,
            storyboard_manifest_path=out.storyboard_manifest_path,
            synthetic_count=out.synthetic_count,
            awaiting_human_approval=awaiting,
        )

    def edit_video(
        self,
        slug: str,
        *,
        width: int = 1080,
        height: int = 1920,
        fps: int = 30,
        preset: str = "veryfast",
        force: bool = False,
    ) -> Phase5EditResult:
        state = self.engine.load_state(slug)
        approval = state.approvals.get(WorkflowStage.STORYBOARD_APPROVAL.value)
        if not approval or approval.status != ApprovalStatus.APPROVED:
            raise WorkflowError(
                f"Cannot edit video for '{slug}': STORYBOARD_APPROVAL must be explicitly approved first."
            )

        artifacts_dir = self.engine.projects_root / slug / "artifacts"
        edit_dir = artifacts_dir / "edit"
        manifest_path = edit_dir / "edit_manifest.json"
        hf_index = edit_dir / "hyperframes" / "index.html"
        hf_timeline = edit_dir / "hyperframes" / "timeline.json"

        if (
            not force
            and manifest_path.is_file()
            and self.engine.can_skip_stage(state, WorkflowStage.VIDEO_EDITING)
        ):
            manifest = EditManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
            if Path(manifest.output_mp4_path).is_file():
                return Phase5EditResult(
                    project_slug=slug,
                    current_stage=state.current_stage,
                    edit_manifest_path=str(manifest_path),
                    manifest=manifest,
                    hyperframes_files={
                        "index_html": str(hf_index),
                        "timeline_json": str(hf_timeline),
                    },
                )

        storyboard = ShotSelectionPlan.model_validate_json(
            (artifacts_dir / "visual" / "storyboard_manifest.json").read_text(encoding="utf-8")
        )
        inventory = FootageInventory.model_validate_json(
            (artifacts_dir / "footage" / "FOOTAGE_INVENTORY.JSON").read_text(encoding="utf-8")
        )
        scripts = sorted(artifacts_dir.glob("video_script_v*.json"))
        if not scripts:
            raise FileNotFoundError(f"No video_script_v*.json found in {artifacts_dir}")
        script = VideoScript.model_validate_json(scripts[-1].read_text(encoding="utf-8"))
        vo_wav = artifacts_dir / "audio" / "voiceover.wav"

        out = self.editor_agent.run(
            VideoEditorInput(
                script=script,
                shot_plan=storyboard,
                inventory=inventory,
                voiceover_wav=str(vo_wav),
                output_dir=str(edit_dir),
                width=width,
                height=height,
                fps=fps,
                preset=preset,
            )
        )

        if state.current_stage == WorkflowStage.STORYBOARD_APPROVAL:
            self.engine.advance_stage(
                state, WorkflowStage.VIDEO_EDITING, artifact_path=out.edit_manifest_path
            )
        else:
            self.engine.save_checkpoint(
                state,
                WorkflowStage.VIDEO_EDITING,
                artifact_path=out.edit_manifest_path,
                approved=True,
                summary=f"Edited {out.manifest.width}x{out.manifest.height} MP4 ({out.manifest.shots_rendered} shots)",
            )

        return Phase5EditResult(
            project_slug=slug,
            current_stage=state.current_stage,
            edit_manifest_path=out.edit_manifest_path,
            manifest=out.manifest,
            hyperframes_files=out.hyperframes_files,
        )
