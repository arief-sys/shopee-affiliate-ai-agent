"""Video Editor Agent — assembles multi-angle MP4 + HyperFrames HTML composition."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.models.footage import FootageInventory, ShotSelectionPlan
from shopee_studio.models.script import VideoScript
from shopee_studio.video.editor import EditManifest, assemble_multi_angle_mp4
from shopee_studio.video.hyperframes_composer import generate_hyperframes_project


class VideoEditorInput(BaseModel):
    script: VideoScript
    shot_plan: ShotSelectionPlan
    inventory: FootageInventory
    voiceover_wav: str
    output_dir: str
    output_filename: str = "edited_master_1080x1920.mp4"
    width: int = 1080
    height: int = 1920
    fps: int = 30
    preset: str = "veryfast"
    subtitle_ass_path: Optional[str] = None


class VideoEditorOutput(BaseModel):
    edit_manifest_path: str
    manifest: EditManifest
    hyperframes_files: Dict[str, str]


class VideoEditorAgent(BaseAgent):
    """Combines HyperFrames composition scaffold + FFmpeg 9.1 multi-angle MP4 render."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("video_editor")

    def run(self, payload: VideoEditorInput) -> VideoEditorOutput:
        out_dir = Path(payload.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        hf_files = generate_hyperframes_project(
            payload.script,
            payload.shot_plan,
            out_dir / "hyperframes",
            width=payload.width,
            height=payload.height,
            fps=payload.fps,
        )

        output_mp4 = out_dir / payload.output_filename
        sub_path = Path(payload.subtitle_ass_path) if payload.subtitle_ass_path else None
        manifest = assemble_multi_angle_mp4(
            payload.shot_plan,
            payload.inventory,
            Path(payload.voiceover_wav),
            output_mp4,
            width=payload.width,
            height=payload.height,
            fps=payload.fps,
            preset=payload.preset,
            subtitle_ass_path=sub_path,
            hyperframes_index_html=hf_files["index_html"],
        )

        manifest_path = out_dir / "edit_manifest.json"
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

        return VideoEditorOutput(
            edit_manifest_path=str(manifest_path),
            manifest=manifest,
            hyperframes_files=hf_files,
        )
