"""Visual Production Agent — enforces authentic footage priority and synthetic media tagging."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.models.common import MediaOrigin
from shopee_studio.models.footage import FootageInventory, ShotSelectionItem, ShotSelectionPlan


class VisualProductionInput(BaseModel):
    shot_plan: ShotSelectionPlan
    inventory: FootageInventory
    output_dir: str
    synthetic_inserts: List[ShotSelectionItem] = Field(default_factory=list)


class VisualProductionOutput(BaseModel):
    storyboard_manifest_path: str
    storyboard_plan: ShotSelectionPlan
    synthetic_count: int


class VisualProductionAgent(BaseAgent):
    """Prepares storyboard manifest with strict synthetic_ai_media disclosure checks."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("visual_production")

    def run(self, payload: VisualProductionInput) -> VisualProductionOutput:
        shots: List[ShotSelectionItem] = list(payload.shot_plan.shots)

        for insert in payload.synthetic_inserts:
            if insert.origin != MediaOrigin.SYNTHETIC_AI_MEDIA:
                raise ValueError(
                    f"Synthetic insert (seq={insert.sequence_index}) must be tagged "
                    f"origin='{MediaOrigin.SYNTHETIC_AI_MEDIA.value}'."
                )
            if not (insert.synthetic_disclosure and insert.synthetic_disclosure.strip()):
                raise ValueError(
                    f"Synthetic insert (seq={insert.sequence_index}) requires a non-empty "
                    "synthetic_disclosure before STORYBOARD_APPROVAL."
                )
            shots.append(insert)

        # Re-index sequentially
        reindexed: List[ShotSelectionItem] = []
        for idx, shot in enumerate(shots, start=1):
            reindexed.append(shot.model_copy(update={"sequence_index": idx}))

        synthetic_count = sum(
            1 for s in reindexed if s.origin == MediaOrigin.SYNTHETIC_AI_MEDIA
        )
        storyboard_plan = ShotSelectionPlan(
            shots=reindexed,
            total_duration_sec=round(sum(s.target_duration_sec for s in reindexed), 3),
            contains_synthetic_media=synthetic_count > 0,
        )

        out_dir = Path(payload.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = out_dir / "storyboard_manifest.json"
        manifest_path.write_text(storyboard_plan.model_dump_json(indent=2), encoding="utf-8")

        return VisualProductionOutput(
            storyboard_manifest_path=str(manifest_path),
            storyboard_plan=storyboard_plan,
            synthetic_count=synthetic_count,
        )
