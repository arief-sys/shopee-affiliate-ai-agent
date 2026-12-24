"""Resumable Phase 4 pipeline: VOICE_GENERATION -> FOOTAGE_ANALYSIS."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel

from shopee_studio.agents.footage_intelligence import (
    FootageIntelligenceAgent,
    FootageIntelligenceInput,
    FootageIntelligenceOutput,
)
from shopee_studio.models.footage import CameraAngleType, FootageInventory, ShotSelectionPlan
from shopee_studio.models.product import ProductInput
from shopee_studio.models.script import VideoScript
from shopee_studio.models.workflow import WORKFLOW_ORDER, WorkflowStage
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine, WorkflowError


class Phase4Result(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    artifact_paths: Dict[str, str]
    clip_count: int
    scene_count: int
    shot_count: int
    contains_synthetic_media: bool


class Phase4Pipeline:
    """Runs Footage Intelligence & Multi-Angle Director after VOICE_GENERATION."""

    def __init__(self, projects_root: Path | None = None) -> None:
        self.engine = ProductionWorkflowEngine(projects_root or DEFAULT_PROJECTS_ROOT)
        self.agent = FootageIntelligenceAgent()

    def run(
        self,
        slug: str,
        *,
        footage_paths: Optional[List[str]] = None,
        explicit_angle_overrides: Optional[Dict[str, CameraAngleType]] = None,
        scene_threshold: float = 10.0,
        force: bool = False,
    ) -> Phase4Result:
        state = self.engine.load_state(slug)
        cur_idx = WORKFLOW_ORDER.index(state.current_stage)
        voice_idx = WORKFLOW_ORDER.index(WorkflowStage.VOICE_GENERATION)
        if cur_idx < voice_idx:
            raise WorkflowError(
                f"Cannot run Phase 4 for '{slug}': current stage is '{state.current_stage.value}', "
                f"must reach '{WorkflowStage.VOICE_GENERATION.value}' first."
            )

        artifacts_dir = self.engine.projects_root / slug / "artifacts"
        footage_dir = artifacts_dir / "footage"

        required_names = [
            "FOOTAGE_INVENTORY.JSON",
            "CAMERA_ANGLES.JSON",
            "SCENE_DETECTION.JSON",
            "BEST_MOMENTS.JSON",
            "SHOT_SELECTION.JSON",
            "CONTACT_SHEET.JPG",
        ]
        if (
            not force
            and self.engine.can_skip_stage(state, WorkflowStage.FOOTAGE_ANALYSIS)
            and all((footage_dir / n).is_file() for n in required_names)
        ):
            inv = FootageInventory.model_validate_json(
                (footage_dir / "FOOTAGE_INVENTORY.JSON").read_text(encoding="utf-8")
            )
            sel = ShotSelectionPlan.model_validate_json(
                (footage_dir / "SHOT_SELECTION.JSON").read_text(encoding="utf-8")
            )
            return Phase4Result(
                project_slug=slug,
                current_stage=state.current_stage,
                artifact_paths={n: str(footage_dir / n) for n in required_names},
                clip_count=len(inv.clips),
                scene_count=0,
                shot_count=len(sel.shots),
                contains_synthetic_media=sel.contains_synthetic_media,
            )

        scripts = sorted(artifacts_dir.glob("video_script_v*.json"))
        if not scripts:
            raise FileNotFoundError(f"No video_script_v*.json found in {artifacts_dir}")
        script = VideoScript.model_validate_json(scripts[-1].read_text(encoding="utf-8"))

        paths = footage_paths
        if not paths:
            p_in_path = artifacts_dir / "product_input.json"
            if p_in_path.is_file():
                p_in = ProductInput.model_validate_json(p_in_path.read_text(encoding="utf-8"))
                paths = p_in.footage_paths
        if not paths:
            raise ValueError("No footage_paths provided and none found in product_input.json.")

        output: FootageIntelligenceOutput = self.agent.run(
            FootageIntelligenceInput(
                footage_paths=paths,
                script=script,
                output_dir=str(footage_dir),
                scene_threshold=scene_threshold,
                explicit_angle_overrides=explicit_angle_overrides or {},
            )
        )

        sel_path = output.artifact_paths["SHOT_SELECTION.JSON"]
        if state.current_stage == WorkflowStage.VOICE_GENERATION:
            self.engine.advance_stage(
                state, WorkflowStage.FOOTAGE_ANALYSIS, artifact_path=sel_path
            )
        else:
            self.engine.save_checkpoint(
                state,
                WorkflowStage.FOOTAGE_ANALYSIS,
                artifact_path=sel_path,
                approved=True,
                summary=f"Analyzed {len(output.inventory.clips)} clips, {len(output.shot_selection.shots)} shots selected.",
            )

        return Phase4Result(
            project_slug=slug,
            current_stage=state.current_stage,
            artifact_paths=output.artifact_paths,
            clip_count=len(output.inventory.clips),
            scene_count=len(output.scenes),
            shot_count=len(output.shot_selection.shots),
            contains_synthetic_media=output.shot_selection.contains_synthetic_media,
        )
