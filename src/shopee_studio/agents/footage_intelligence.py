"""Footage Intelligence & Multi-Angle Director Agent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.footage.analyzer import (
    build_contact_sheet,
    classify_camera_angles,
    detect_scenes,
    extract_best_moments,
    probe_video_clip,
)
from shopee_studio.footage.director import select_shots_for_script
from shopee_studio.models.footage import (
    BestMoment,
    CameraAngleRecord,
    CameraAngleType,
    ClipMetadata,
    ContactSheetSpec,
    FootageInventory,
    SceneBoundary,
    ShotSelectionPlan,
)
from shopee_studio.models.script import VideoScript


class FootageIntelligenceInput(BaseModel):
    footage_paths: List[str]
    script: VideoScript
    output_dir: str
    scene_threshold: float = 10.0
    explicit_angle_overrides: Dict[str, CameraAngleType] = Field(default_factory=dict)


class FootageIntelligenceOutput(BaseModel):
    artifact_paths: Dict[str, str]
    inventory: FootageInventory
    camera_angles: List[CameraAngleRecord]
    scenes: List[SceneBoundary]
    best_moments: List[BestMoment]
    shot_selection: ShotSelectionPlan
    contact_sheet: ContactSheetSpec


class FootageIntelligenceAgent(BaseAgent):
    """Analyzes authentic raw footage and outputs all 6 canonical Part-5 artifacts."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("footage_intelligence")

    def run(self, payload: FootageIntelligenceInput) -> FootageIntelligenceOutput:
        if not payload.footage_paths:
            raise ValueError("footage_paths must not be empty.")
        for raw_path in payload.footage_paths:
            if not Path(raw_path).is_file():
                raise FileNotFoundError(f"Footage file not found: {raw_path}")

        out_dir = Path(payload.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        clips: List[ClipMetadata] = []
        all_scenes: List[SceneBoundary] = []
        all_angles: List[CameraAngleRecord] = []

        for idx, raw_path in enumerate(payload.footage_paths, start=1):
            path = Path(raw_path)
            clip_id = f"clip_{idx:02d}"
            meta = probe_video_clip(path, clip_id)
            scenes = detect_scenes(
                path, clip_id, duration_sec=meta.duration_sec, threshold=payload.scene_threshold
            )
            angles = classify_camera_angles(
                meta, scenes, explicit_angle_overrides=payload.explicit_angle_overrides
            )
            clips.append(meta)
            all_scenes.extend(scenes)
            all_angles.extend(angles)

        inventory = FootageInventory(
            clips=clips,
            total_duration_sec=round(sum(c.duration_sec for c in clips), 3),
        )
        best_moments = extract_best_moments(clips, all_angles)
        shot_selection = select_shots_for_script(
            payload.script, inventory, all_angles, best_moments
        )
        contact_sheet_path = out_dir / "CONTACT_SHEET.JPG"
        contact_sheet = build_contact_sheet(clips, contact_sheet_path)

        inv_path = out_dir / "FOOTAGE_INVENTORY.JSON"
        ang_path = out_dir / "CAMERA_ANGLES.JSON"
        scn_path = out_dir / "SCENE_DETECTION.JSON"
        bst_path = out_dir / "BEST_MOMENTS.JSON"
        sel_path = out_dir / "SHOT_SELECTION.JSON"

        inv_path.write_text(inventory.model_dump_json(indent=2), encoding="utf-8")
        ang_path.write_text(
            json.dumps([a.model_dump(mode="json") for a in all_angles], indent=2),
            encoding="utf-8",
        )
        scn_path.write_text(
            json.dumps([s.model_dump(mode="json") for s in all_scenes], indent=2),
            encoding="utf-8",
        )
        bst_path.write_text(
            json.dumps([m.model_dump(mode="json") for m in best_moments], indent=2),
            encoding="utf-8",
        )
        sel_path.write_text(shot_selection.model_dump_json(indent=2), encoding="utf-8")

        return FootageIntelligenceOutput(
            artifact_paths={
                "FOOTAGE_INVENTORY.JSON": str(inv_path),
                "CAMERA_ANGLES.JSON": str(ang_path),
                "SCENE_DETECTION.JSON": str(scn_path),
                "BEST_MOMENTS.JSON": str(bst_path),
                "SHOT_SELECTION.JSON": str(sel_path),
                "CONTACT_SHEET.JPG": str(contact_sheet_path),
            },
            inventory=inventory,
            camera_angles=all_angles,
            scenes=all_scenes,
            best_moments=best_moments,
            shot_selection=shot_selection,
            contact_sheet=contact_sheet,
        )
