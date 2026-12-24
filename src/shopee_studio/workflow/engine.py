"""Resumable 16-stage production workflow state machine."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.production import QualityReport
from shopee_studio.models.workflow import (
    ApprovalRecord,
    CheckpointRecord,
    StageSpec,
    WORKFLOW_ORDER,
    WorkflowStage,
    WorkflowState,
)

DEFAULT_PROJECTS_ROOT = Path(__file__).resolve().parents[3] / "projects"

STAGE_SPECS: Dict[WorkflowStage, StageSpec] = {
    WorkflowStage.INPUT_RECEIVED: StageSpec(
        stage=WorkflowStage.INPUT_RECEIVED,
        owner_agent="master_orchestrator",
        input_schema="ProductInput",
        output_schema="ProductInput",
        required_skills=["antigravity-guide"],
        required_tools=["workflow_engine"],
        validation_rules=["product_title non-empty", "valid project_slug"],
        requires_human_approval=False,
        max_retries=1,
    ),
    WorkflowStage.PRODUCT_ANALYSIS: StageSpec(
        stage=WorkflowStage.PRODUCT_ANALYSIS,
        owner_agent="product_intelligence",
        input_schema="ProductInput",
        output_schema="ProductIntelligence",
        required_skills=["gemini-api-dev"],
        required_tools=["model_router"],
        validation_rules=["verified facts separated from assumptions"],
        max_retries=2,
    ),
    WorkflowStage.MARKETING_RESEARCH: StageSpec(
        stage=WorkflowStage.MARKETING_RESEARCH,
        owner_agent="marketing_research",
        input_schema="ProductIntelligence",
        output_schema="MarketingStrategy",
        required_skills=["gemini-api-dev"],
        required_tools=["model_router"],
        validation_rules=["no fabricated testimonials or discounts", "at least 3 angles when data sufficient"],
        max_retries=2,
    ),
    WorkflowStage.CREATIVE_BRIEF: StageSpec(
        stage=WorkflowStage.CREATIVE_BRIEF,
        owner_agent="creative_director",
        input_schema="MarketingStrategy",
        output_schema="CreativeBrief",
        required_skills=["canva-agent-guide"],
        required_tools=["model_router"],
        validation_rules=["selected_angle_id exists", "aspect_ratio 9:16 default"],
        max_retries=2,
    ),
    WorkflowStage.SCRIPT_GENERATION: StageSpec(
        stage=WorkflowStage.SCRIPT_GENERATION,
        owner_agent="scriptwriter",
        input_schema="CreativeBrief",
        output_schema="VideoScript",
        required_skills=["gemini-api-dev"],
        required_tools=["model_router"],
        validation_rules=["hooks non-empty", "scenes non-empty", "cta_variations non-empty"],
        max_retries=2,
    ),
    WorkflowStage.SCRIPT_APPROVAL: StageSpec(
        stage=WorkflowStage.SCRIPT_APPROVAL,
        owner_agent="scriptwriter",
        input_schema="VideoScript",
        output_schema="ApprovalRecord",
        required_skills=[],
        required_tools=["workflow_engine"],
        validation_rules=["explicit human approval required"],
        requires_human_approval=True,
        max_retries=0,
    ),
    WorkflowStage.VOICE_GENERATION: StageSpec(
        stage=WorkflowStage.VOICE_GENERATION,
        owner_agent="voice_production",
        input_schema="VideoScript",
        output_schema="VoiceoverMetadata",
        required_skills=["gemini-api-dev", "elevenlabs"],
        required_tools=["gemini_tts", "elevenlabs", "voicestudio"],
        validation_rules=["WAV output exists", "audio quality report passed"],
        max_retries=2,
    ),
    WorkflowStage.FOOTAGE_ANALYSIS: StageSpec(
        stage=WorkflowStage.FOOTAGE_ANALYSIS,
        owner_agent="footage_intelligence",
        input_schema="ProductInput",
        output_schema="FootageInventory",
        required_skills=["gemini-api-dev", "gemini-omni-flash-api"],
        required_tools=["ffmpeg", "ffprobe"],
        validation_rules=["all 6 footage artifacts generated", "no invented camera angles"],
        max_retries=2,
    ),
    WorkflowStage.VISUAL_PRODUCTION: StageSpec(
        stage=WorkflowStage.VISUAL_PRODUCTION,
        owner_agent="visual_production",
        input_schema="ShotSelectionPlan",
        output_schema="ShotSelectionPlan",
        required_skills=["gemini-omni-flash-api", "kling-ai-generate-video"],
        required_tools=["gemini_omni", "kling_ai"],
        validation_rules=["synthetic media explicitly tagged", "spend approval checked"],
        max_retries=2,
    ),
    WorkflowStage.STORYBOARD_APPROVAL: StageSpec(
        stage=WorkflowStage.STORYBOARD_APPROVAL,
        owner_agent="visual_production",
        input_schema="ShotSelectionPlan",
        output_schema="ApprovalRecord",
        required_skills=[],
        required_tools=["workflow_engine"],
        validation_rules=["explicit human approval required before rendering"],
        requires_human_approval=True,
        max_retries=0,
    ),
    WorkflowStage.VIDEO_EDITING: StageSpec(
        stage=WorkflowStage.VIDEO_EDITING,
        owner_agent="video_editor",
        input_schema="ShotSelectionPlan",
        output_schema="VersionedArtifact",
        required_skills=["flexclip-video"],
        required_tools=["ffmpeg", "hyperframes", "openmotion"],
        validation_rules=["narration synchronized with selected shots"],
        max_retries=2,
    ),
    WorkflowStage.CAPTION_GENERATION: StageSpec(
        stage=WorkflowStage.CAPTION_GENERATION,
        owner_agent="caption",
        input_schema="VoiceoverMetadata",
        output_schema="OnScreenCaptionTrack",
        required_skills=["gemini-api-dev"],
        required_tools=["gemini_transcribe", "ffmpeg"],
        validation_rules=["mobile-safe positioning validated", "contrast validated"],
        max_retries=2,
    ),
    WorkflowStage.RENDERING: StageSpec(
        stage=WorkflowStage.RENDERING,
        owner_agent="video_editor",
        input_schema="OnScreenCaptionTrack",
        output_schema="VersionedArtifact",
        required_skills=[],
        required_tools=["ffmpeg", "hyperframes"],
        validation_rules=["1080x1920 H.264/AAC MP4 output exists"],
        max_retries=2,
    ),
    WorkflowStage.QUALITY_CONTROL: StageSpec(
        stage=WorkflowStage.QUALITY_CONTROL,
        owner_agent="quality_assurance",
        input_schema="VersionedArtifact",
        output_schema="QualityReport",
        required_skills=["verification-before-completion"],
        required_tools=["ffprobe", "ffmpeg"],
        validation_rules=["zero critical failures required for export_ready=True"],
        max_retries=1,
    ),
    WorkflowStage.FINAL_APPROVAL: StageSpec(
        stage=WorkflowStage.FINAL_APPROVAL,
        owner_agent="quality_assurance",
        input_schema="QualityReport",
        output_schema="ApprovalRecord",
        required_skills=[],
        required_tools=["workflow_engine"],
        validation_rules=["explicit human approval required", "export_ready must be True"],
        requires_human_approval=True,
        max_retries=0,
    ),
    WorkflowStage.EXPORT_READY: StageSpec(
        stage=WorkflowStage.EXPORT_READY,
        owner_agent="master_orchestrator",
        input_schema="QualityReport",
        output_schema="SocialPackagingBundle",
        required_skills=["canva-social-media-campaign"],
        required_tools=["workflow_engine"],
        validation_rules=["never auto-publish"],
        max_retries=0,
    ),
}


class WorkflowError(RuntimeError):
    """Raised when a workflow transition violates ordering, QA, or approval gates."""


class ProductionWorkflowEngine:
    def __init__(self, projects_root: Path | None = None) -> None:
        self.projects_root = Path(projects_root) if projects_root else DEFAULT_PROJECTS_ROOT

    def _project_dir(self, slug: str) -> Path:
        return self.projects_root / slug

    def _state_path(self, slug: str) -> Path:
        return self._project_dir(slug) / "state" / "workflow_state.json"

    def _checkpoints_dir(self, slug: str) -> Path:
        return self._project_dir(slug) / "checkpoints"

    def init_project(
        self, slug: str, product_title: str, shopee_url: Optional[str] = None
    ) -> WorkflowState:
        state_path = self._state_path(slug)
        if state_path.exists():
            raise WorkflowError(f"Project '{slug}' already exists at {state_path}")
        state = WorkflowState(
            project_slug=slug,
            product_title=product_title,
            shopee_url=shopee_url,
            current_stage=WorkflowStage.INPUT_RECEIVED,
        )
        self._persist_state(state)
        self.save_checkpoint(
            state,
            WorkflowStage.INPUT_RECEIVED,
            summary=f"Initialized project '{product_title}'.",
            approved=True,
        )
        return state

    def load_state(self, slug: str) -> WorkflowState:
        state_path = self._state_path(slug)
        if not state_path.exists():
            raise FileNotFoundError(f"No workflow state found for project '{slug}' at {state_path}")
        return WorkflowState.model_validate_json(state_path.read_text(encoding="utf-8"))

    def _persist_state(self, state: WorkflowState) -> Path:
        state.updated_at = datetime.now(timezone.utc)
        state_path = self._state_path(state.project_slug)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
        return state_path

    def save_checkpoint(
        self,
        state: WorkflowState,
        stage: WorkflowStage,
        *,
        artifact_path: Optional[str] = None,
        approved: bool = False,
        summary: str = "",
    ) -> CheckpointRecord:
        existing_versions = [c.version for c in state.checkpoints if c.stage == stage]
        next_version = max(existing_versions, default=0) + 1
        record = CheckpointRecord(
            stage=stage,
            version=next_version,
            artifact_path=artifact_path,
            approved=approved,
            summary=summary,
        )
        state.checkpoints.append(record)
        cp_dir = self._checkpoints_dir(state.project_slug)
        cp_dir.mkdir(parents=True, exist_ok=True)
        cp_path = cp_dir / f"{stage.value}_v{next_version}.json"
        cp_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
        self._persist_state(state)
        return record

    def can_skip_stage(self, state: WorkflowState, stage: WorkflowStage) -> bool:
        """Avoid regenerating assets that already have an approved checkpoint."""
        return any(c.stage == stage and c.approved for c in state.checkpoints)

    def record_approval(
        self,
        state: WorkflowState,
        stage: WorkflowStage,
        status: ApprovalStatus,
        *,
        reviewer: str = "human_operator",
        comment: str = "",
    ) -> ApprovalRecord:
        record = ApprovalRecord(
            stage=stage,
            status=status,
            reviewer=reviewer,
            comment=comment,
        )
        state.approvals[stage.value] = record
        if status == ApprovalStatus.APPROVED:
            self.save_checkpoint(
                state, stage, approved=True, summary=f"Approved by {reviewer}: {comment}"
            )
        else:
            self._persist_state(state)
        return record

    def advance_stage(
        self,
        state: WorkflowState,
        target_stage: WorkflowStage,
        *,
        quality_report: Optional[QualityReport] = None,
        artifact_path: Optional[str] = None,
    ) -> WorkflowState:
        current_idx = WORKFLOW_ORDER.index(state.current_stage)
        target_idx = WORKFLOW_ORDER.index(target_stage)
        if target_idx != current_idx + 1:
            raise WorkflowError(
                f"Invalid transition {state.current_stage.value} -> {target_stage.value}. "
                f"Next allowed stage is {WORKFLOW_ORDER[current_idx + 1].value if current_idx + 1 < len(WORKFLOW_ORDER) else 'NONE'}."
            )

        current_spec = STAGE_SPECS[state.current_stage]
        if current_spec.requires_human_approval:
            approval = state.approvals.get(state.current_stage.value)
            if not approval or approval.status != ApprovalStatus.APPROVED:
                raise WorkflowError(
                    f"Cannot leave '{state.current_stage.value}' without explicit human approval."
                )

        if state.current_stage == WorkflowStage.QUALITY_CONTROL:
            if quality_report is None:
                raise WorkflowError("Advancing past QUALITY_CONTROL requires a QualityReport.")
            if not quality_report.export_ready:
                raise WorkflowError(
                    f"QUALITY_CONTROL blocked export: {'; '.join(quality_report.critical_failures)}"
                )

        if state.current_stage not in state.completed_stages:
            state.completed_stages.append(state.current_stage)
        state.current_stage = target_stage
        self.save_checkpoint(
            state,
            target_stage,
            artifact_path=artifact_path,
            approved=not STAGE_SPECS[target_stage].requires_human_approval,
            summary=f"Entered {target_stage.value}",
        )
        return state
