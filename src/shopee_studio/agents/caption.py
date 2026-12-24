"""Caption Intelligence Agent — produces word-level dynamic mobile-safe ASS captions."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.captions.generator import build_caption_track, write_ass_subtitles
from shopee_studio.models.audio import VoiceoverMetadata
from shopee_studio.models.production import OnScreenCaptionTrack
from shopee_studio.models.script import VideoScript


class CaptionAgentInput(BaseModel):
    voiceover: VoiceoverMetadata
    script: VideoScript
    output_dir: str
    width: int = 1080
    height: int = 1920
    margin_v: int = 420


class CaptionAgentOutput(BaseModel):
    captions_json_path: str
    captions_ass_path: str
    caption_track: OnScreenCaptionTrack


class CaptionAgent(BaseAgent):
    """Generates synchronized on-screen dynamic captions and ASS subtitle file."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("caption")

    def run(self, payload: CaptionAgentInput) -> CaptionAgentOutput:
        out_dir = Path(payload.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        track = build_caption_track(payload.voiceover, payload.script)
        ass_path = write_ass_subtitles(
            track,
            out_dir / "captions.ass",
            width=payload.width,
            height=payload.height,
            margin_v=payload.margin_v,
        )
        track = track.model_copy(update={"ass_path": str(ass_path)})

        json_path = out_dir / "on_screen_captions.json"
        json_path.write_text(track.model_dump_json(indent=2), encoding="utf-8")

        return CaptionAgentOutput(
            captions_json_path=str(json_path),
            captions_ass_path=str(ass_path),
            caption_track=track,
        )
