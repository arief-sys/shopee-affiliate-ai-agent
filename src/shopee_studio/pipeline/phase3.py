"""Resumable Phase 3 pipeline: SCRIPT_APPROVAL (approved) -> VOICE_GENERATION."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from shopee_studio.agents.voice_production import VoiceProductionAgent, VoiceProductionInput
from shopee_studio.models.audio import AudioQualityReport, VoiceoverMetadata
from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.script import VideoScript
from shopee_studio.models.workflow import WorkflowStage
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine, WorkflowError


class Phase3Result(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    voiceover_wav_path: str
    metadata_path: str
    quality_report_path: str
    metadata: VoiceoverMetadata
    quality_report: AudioQualityReport


class Phase3Pipeline:
    """Executes Voice Production after explicit human SCRIPT_APPROVAL."""

    def __init__(self, projects_root: Path | None = None) -> None:
        self.engine = ProductionWorkflowEngine(projects_root or DEFAULT_PROJECTS_ROOT)
        self.agent = VoiceProductionAgent()

    def run(
        self,
        slug: str,
        *,
        profile_id: str = "id_warm_narrator",
        provider_mode: str = "auto",
        allow_non_commercial: bool = False,
        force: bool = False,
    ) -> Phase3Result:
        state = self.engine.load_state(slug)
        approval = state.approvals.get(WorkflowStage.SCRIPT_APPROVAL.value)
        if not approval or approval.status != ApprovalStatus.APPROVED:
            raise WorkflowError(
                f"Cannot run Phase 3 for '{slug}': SCRIPT_APPROVAL must be explicitly approved first."
            )

        artifacts_dir = self.engine.projects_root / slug / "artifacts"
        audio_dir = artifacts_dir / "audio"
        wav_path = audio_dir / "voiceover.wav"
        meta_path = audio_dir / "voiceover_metadata.json"
        qa_path = audio_dir / "audio_quality_report.json"

        if (
            not force
            and self.engine.can_skip_stage(state, WorkflowStage.VOICE_GENERATION)
            and wav_path.is_file()
            and meta_path.is_file()
            and qa_path.is_file()
        ):
            meta = VoiceoverMetadata.model_validate_json(meta_path.read_text(encoding="utf-8"))
            qa = AudioQualityReport.model_validate_json(qa_path.read_text(encoding="utf-8"))
            return Phase3Result(
                project_slug=slug,
                current_stage=state.current_stage,
                voiceover_wav_path=str(wav_path),
                metadata_path=str(meta_path),
                quality_report_path=str(qa_path),
                metadata=meta,
                quality_report=qa,
            )

        scripts = sorted(artifacts_dir.glob("video_script_v*.json"))
        if not scripts:
            raise FileNotFoundError(f"No video_script_v*.json found in {artifacts_dir}")
        script = VideoScript.model_validate_json(scripts[-1].read_text(encoding="utf-8"))

        output = self.agent.run(
            VoiceProductionInput(
                script=script,
                output_dir=str(audio_dir),
                profile_id=profile_id,
                provider_mode=provider_mode,
                allow_non_commercial=allow_non_commercial,
            )
        )

        if state.current_stage == WorkflowStage.SCRIPT_APPROVAL:
            self.engine.advance_stage(
                state, WorkflowStage.VOICE_GENERATION, artifact_path=output.metadata_path
            )
        else:
            self.engine.save_checkpoint(
                state,
                WorkflowStage.VOICE_GENERATION,
                artifact_path=output.metadata_path,
                approved=output.quality_report.passed,
                summary=f"Voice generation provider={output.metadata.provider}, passed={output.quality_report.passed}",
            )

        return Phase3Result(
            project_slug=slug,
            current_stage=state.current_stage,
            voiceover_wav_path=output.voiceover_wav_path,
            metadata_path=output.metadata_path,
            quality_report_path=output.quality_report_path,
            metadata=output.metadata,
            quality_report=output.quality_report,
        )
