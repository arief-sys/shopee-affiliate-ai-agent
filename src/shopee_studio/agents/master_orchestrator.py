"""Master Orchestrator Agent — resumable end-to-end coordinator across all 16 stages."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.ingest.folder import load_product_folder
from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.product import ProductInput
from shopee_studio.models.workflow import WORKFLOW_ORDER, WorkflowStage
from shopee_studio.pipeline.phase2 import Phase2Pipeline
from shopee_studio.pipeline.phase3 import Phase3Pipeline
from shopee_studio.pipeline.phase4 import Phase4Pipeline
from shopee_studio.pipeline.phase5 import Phase5Pipeline
from shopee_studio.pipeline.phase7 import Phase7Pipeline
from shopee_studio.video.slideshow import render_hd_photo_slideshow
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine


class MasterOrchestratorInput(BaseModel):
    project_slug: str
    product_input: Optional[ProductInput] = None
    folder_path: Optional[str] = None
    llm_mode: str = "auto"
    voice_profile_id: str = "id_warm_narrator"
    voice_mode: str = "auto"
    width: int = 1080
    height: int = 1920
    fps: int = 30
    render_slideshow: bool = False
    force: bool = False
    projects_root: Optional[str] = None


class MasterOrchestratorOutput(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    awaiting_human_gate: Optional[WorkflowStage] = None
    next_action: str
    executed_phases: List[str] = Field(default_factory=list)
    slideshow_mp4_path: Optional[str] = None
    export_manifest_path: Optional[str] = None
    auto_published: bool = False


class MasterOrchestratorAgent(BaseAgent):
    """Coordinates all specialized pipelines while strictly halting at human approval gates."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("master_orchestrator")

    def _is_approved(self, state, stage: WorkflowStage) -> bool:
        approval = state.approvals.get(stage.value)
        return bool(approval and approval.status == ApprovalStatus.APPROVED)

    def _resolve_product_input(
        self, payload: MasterOrchestratorInput, artifacts_dir: Path
    ) -> Optional[ProductInput]:
        if payload.product_input is not None:
            return payload.product_input.model_copy(update={"project_slug": payload.project_slug})
        if payload.folder_path:
            return load_product_folder(Path(payload.folder_path), slug=payload.project_slug)
        saved = artifacts_dir / "product_input.json"
        if saved.is_file():
            return ProductInput.model_validate_json(saved.read_text(encoding="utf-8"))
        return None

    def run(self, payload: MasterOrchestratorInput) -> MasterOrchestratorOutput:
        root = Path(payload.projects_root) if payload.projects_root else DEFAULT_PROJECTS_ROOT
        engine = ProductionWorkflowEngine(root)
        slug = payload.project_slug
        artifacts_dir = root / slug / "artifacts"
        state_file = engine._state_path(slug)
        executed: List[str] = []
        slideshow_path: Optional[str] = None

        prod_in = self._resolve_product_input(payload, artifacts_dir)

        # Gate 0 / Phase 2: INPUT_RECEIVED -> SCRIPT_APPROVAL
        if not state_file.is_file():
            if prod_in is None:
                raise ValueError(
                    f"Project '{slug}' does not exist yet. Provide product_input or folder_path."
                )
            Phase2Pipeline(projects_root=root).run(
                prod_in, requested_mode=payload.llm_mode, force=payload.force
            )
            executed.append("phase2")
            state = engine.load_state(slug)
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=state.current_stage,
                awaiting_human_gate=WorkflowStage.SCRIPT_APPROVAL,
                next_action=(
                    f"Review video script and approve SCRIPT_APPROVAL: "
                    f"approve {slug} --stage SCRIPT_APPROVAL --decision approved"
                ),
                executed_phases=executed,
                auto_published=False,
            )

        state = engine.load_state(slug)
        cur_idx = WORKFLOW_ORDER.index(state.current_stage)
        script_app_idx = WORKFLOW_ORDER.index(WorkflowStage.SCRIPT_APPROVAL)

        if cur_idx < script_app_idx:
            if prod_in is None:
                raise ValueError(
                    f"Project '{slug}' is at '{state.current_stage.value}' and needs ProductInput."
                )
            Phase2Pipeline(projects_root=root).run(
                prod_in, requested_mode=payload.llm_mode, force=payload.force
            )
            executed.append("phase2")
            state = engine.load_state(slug)
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=state.current_stage,
                awaiting_human_gate=WorkflowStage.SCRIPT_APPROVAL,
                next_action=(
                    f"Review video script and approve SCRIPT_APPROVAL: "
                    f"approve {slug} --stage SCRIPT_APPROVAL --decision approved"
                ),
                executed_phases=executed,
                auto_published=False,
            )

        if state.current_stage == WorkflowStage.SCRIPT_APPROVAL and not self._is_approved(
            state, WorkflowStage.SCRIPT_APPROVAL
        ):
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=state.current_stage,
                awaiting_human_gate=WorkflowStage.SCRIPT_APPROVAL,
                next_action=(
                    f"Waiting for human SCRIPT_APPROVAL: "
                    f"approve {slug} --stage SCRIPT_APPROVAL --decision approved"
                ),
                executed_phases=executed,
                auto_published=False,
            )

        # Phase 3: VOICE_GENERATION
        if WORKFLOW_ORDER.index(state.current_stage) < WORKFLOW_ORDER.index(
            WorkflowStage.VOICE_GENERATION
        ):
            Phase3Pipeline(projects_root=root).run(
                slug,
                profile_id=payload.voice_profile_id,
                provider_mode=payload.voice_mode,
                force=payload.force,
            )
            executed.append("phase3")
            state = engine.load_state(slug)

        # Phase 4: FOOTAGE_ANALYSIS (requires authentic footage clips)
        if WORKFLOW_ORDER.index(state.current_stage) < WORKFLOW_ORDER.index(
            WorkflowStage.FOOTAGE_ANALYSIS
        ):
            footage_paths = prod_in.footage_paths if prod_in else []
            if not footage_paths:
                return MasterOrchestratorOutput(
                    project_slug=slug,
                    current_stage=state.current_stage,
                    awaiting_human_gate=None,
                    next_action=(
                        "Add raw footage clips and run analyze-footage, "
                        "or use render-slideshow for authentic product photos."
                    ),
                    executed_phases=executed,
                    auto_published=False,
                )
            Phase4Pipeline(projects_root=root).run(
                slug, footage_paths=footage_paths, force=payload.force
            )
            executed.append("phase4")
            state = engine.load_state(slug)

        # Phase 5 prep: VISUAL_PRODUCTION -> STORYBOARD_APPROVAL
        if WORKFLOW_ORDER.index(state.current_stage) < WORKFLOW_ORDER.index(
            WorkflowStage.STORYBOARD_APPROVAL
        ):
            Phase5Pipeline(projects_root=root).prepare_storyboard(slug, force=payload.force)
            executed.append("phase5_storyboard")
            state = engine.load_state(slug)
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=state.current_stage,
                awaiting_human_gate=WorkflowStage.STORYBOARD_APPROVAL,
                next_action=(
                    f"Review storyboard manifest and approve STORYBOARD_APPROVAL: "
                    f"approve {slug} --stage STORYBOARD_APPROVAL --decision approved"
                ),
                executed_phases=executed,
                auto_published=False,
            )

        if state.current_stage == WorkflowStage.STORYBOARD_APPROVAL and not self._is_approved(
            state, WorkflowStage.STORYBOARD_APPROVAL
        ):
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=state.current_stage,
                awaiting_human_gate=WorkflowStage.STORYBOARD_APPROVAL,
                next_action=(
                    f"Waiting for human STORYBOARD_APPROVAL: "
                    f"approve {slug} --stage STORYBOARD_APPROVAL --decision approved"
                ),
                executed_phases=executed,
                auto_published=False,
            )

        # Phase 5 edit + Phase 7 post-production -> FINAL_APPROVAL
        if WORKFLOW_ORDER.index(state.current_stage) < WORKFLOW_ORDER.index(
            WorkflowStage.VIDEO_EDITING
        ):
            Phase5Pipeline(projects_root=root).edit_video(
                slug,
                width=payload.width,
                height=payload.height,
                fps=payload.fps,
                force=payload.force,
            )
            executed.append("phase5_edit")
            state = engine.load_state(slug)

        if WORKFLOW_ORDER.index(state.current_stage) < WORKFLOW_ORDER.index(
            WorkflowStage.FINAL_APPROVAL
        ):
            Phase7Pipeline(projects_root=root).run_post_production(
                slug, width=payload.width, height=payload.height, fps=payload.fps
            )
            executed.append("phase7_post")
            state = engine.load_state(slug)

        if payload.render_slideshow and prod_in and prod_in.photo_paths:
            vo_wav = artifacts_dir / "audio" / "voiceover.wav"
            ass_path = artifacts_dir / "captions" / "captions.ass"
            out_ss = artifacts_dir / "render" / "final_slideshow_hd_1080x1920.mp4"
            if vo_wav.is_file() and (payload.force or not out_ss.is_file()):
                render_hd_photo_slideshow(
                    photo_paths=[Path(p) for p in prod_in.photo_paths if Path(p).is_file()],
                    voiceover_wav=vo_wav,
                    output_mp4=out_ss,
                    width=payload.width,
                    height=payload.height,
                    fps=payload.fps,
                    subtitle_ass_path=ass_path if ass_path.is_file() else None,
                )
                executed.append("hd_slideshow")
            if out_ss.is_file():
                slideshow_path = str(out_ss)

        if state.current_stage == WorkflowStage.FINAL_APPROVAL and not self._is_approved(
            state, WorkflowStage.FINAL_APPROVAL
        ):
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=state.current_stage,
                awaiting_human_gate=WorkflowStage.FINAL_APPROVAL,
                next_action=(
                    f"Review rendered MP4 & QA report, then approve FINAL_APPROVAL: "
                    f"approve {slug} --stage FINAL_APPROVAL --decision approved"
                ),
                executed_phases=executed,
                slideshow_mp4_path=slideshow_path,
                auto_published=False,
            )

        # Final export handoff (never auto-publishes)
        if state.current_stage == WorkflowStage.FINAL_APPROVAL and self._is_approved(
            state, WorkflowStage.FINAL_APPROVAL
        ):
            exp = Phase7Pipeline(projects_root=root).finalize_export(slug)
            executed.append("finalize_export")
            return MasterOrchestratorOutput(
                project_slug=slug,
                current_stage=exp.current_stage,
                awaiting_human_gate=None,
                next_action="Production package EXPORT_READY for manual publishing (never auto-published).",
                executed_phases=executed,
                slideshow_mp4_path=slideshow_path
                or exp.artifacts.get("final_slideshow_hd_mp4"),
                export_manifest_path=exp.package_manifest_path,
                auto_published=False,
            )

        manifest_path = artifacts_dir / "exports" / "production_package_manifest.json"
        existing_ss = artifacts_dir / "render" / "final_slideshow_hd_1080x1920.mp4"
        return MasterOrchestratorOutput(
            project_slug=slug,
            current_stage=state.current_stage,
            awaiting_human_gate=None,
            next_action="Workflow already EXPORT_READY (never auto-published).",
            executed_phases=executed,
            slideshow_mp4_path=str(existing_ss) if existing_ss.is_file() else slideshow_path,
            export_manifest_path=str(manifest_path) if manifest_path.is_file() else None,
            auto_published=False,
        )
