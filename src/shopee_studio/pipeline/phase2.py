"""Resumable Phase 2 pipeline: INPUT_RECEIVED -> ... -> SCRIPT_APPROVAL."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from shopee_studio.agents.creative_director import CreativeDirectorAgent, CreativeDirectorInput
from shopee_studio.agents.marketing_research import MarketingResearchAgent, MarketingResearchInput
from shopee_studio.agents.product_intelligence import ProductIntelligenceAgent
from shopee_studio.agents.scriptwriter import ScriptwriterAgent, ScriptwriterInput
from shopee_studio.llm.client import ExecutionMode, GeminiLLMClient, resolve_execution_mode
from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.product import (
    CreativeBrief,
    MarketingStrategy,
    ProductInput,
    ProductIntelligence,
)
from shopee_studio.models.script import VideoScript
from shopee_studio.models.workflow import ApprovalRecord, WorkflowStage
from shopee_studio.skills.marketing import MarketingSkillsLoader
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine


class Phase2Result(BaseModel):
    project_slug: str
    current_stage: WorkflowStage
    execution_mode: ExecutionMode
    loaded_marketing_skills: List[str] = Field(default_factory=list)
    artifacts: Dict[str, str] = Field(default_factory=dict)
    product_intelligence: ProductIntelligence
    marketing_strategy: MarketingStrategy
    creative_brief: CreativeBrief
    video_script: VideoScript
    awaiting_human_approval: bool = True


class Phase2Pipeline:
    """Runs Product Intelligence, Marketing Research, Creative Director, and Scriptwriter."""

    def __init__(
        self,
        projects_root: Path | None = None,
        skills_loader: MarketingSkillsLoader | None = None,
    ) -> None:
        self.engine = ProductionWorkflowEngine(projects_root or DEFAULT_PROJECTS_ROOT)
        self.skills_loader = skills_loader or MarketingSkillsLoader()

    def _artifacts_dir(self, slug: str) -> Path:
        d = self.engine.projects_root / slug / "artifacts"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _write_json(self, path: Path, model: BaseModel) -> str:
        path.write_text(model.model_dump_json(indent=2), encoding="utf-8")
        return str(path)

    def run(
        self,
        product_input: ProductInput,
        *,
        selected_angle_id: Optional[str] = None,
        requested_mode: str = "auto",
        force: bool = False,
    ) -> Phase2Result:
        mode = resolve_execution_mode(requested_mode)
        llm_client = GeminiLLMClient() if mode == "gemini_api" else None

        slug = product_input.project_slug
        artifacts_dir = self._artifacts_dir(slug)
        artifacts: Dict[str, str] = {}

        state_path = self.engine.projects_root / slug / "state" / "workflow_state.json"
        if state_path.exists():
            state = self.engine.load_state(slug)
        else:
            state = self.engine.init_project(
                slug, product_title=product_input.product_title, shopee_url=product_input.shopee_url
            )

        input_path = artifacts_dir / "product_input.json"
        artifacts[WorkflowStage.INPUT_RECEIVED.value] = self._write_json(input_path, product_input)

        # Stage: PRODUCT_ANALYSIS
        intel_path = artifacts_dir / "product_intelligence.json"
        if not force and intel_path.is_file() and self.engine.can_skip_stage(state, WorkflowStage.PRODUCT_ANALYSIS):
            intel = ProductIntelligence.model_validate_json(intel_path.read_text(encoding="utf-8"))
        else:
            intel = ProductIntelligenceAgent(llm_client=llm_client).run(product_input)
            self._write_json(intel_path, intel)
            if state.current_stage == WorkflowStage.INPUT_RECEIVED:
                self.engine.advance_stage(state, WorkflowStage.PRODUCT_ANALYSIS, artifact_path=str(intel_path))
            else:
                self.engine.save_checkpoint(
                    state, WorkflowStage.PRODUCT_ANALYSIS, artifact_path=str(intel_path), approved=True, summary="Re-ran PRODUCT_ANALYSIS"
                )
        artifacts[WorkflowStage.PRODUCT_ANALYSIS.value] = str(intel_path)

        # Stage: MARKETING_RESEARCH
        mkt_path = artifacts_dir / "marketing_strategy.json"
        mkt_agent = MarketingResearchAgent(llm_client=llm_client, skills_loader=self.skills_loader)
        if not force and mkt_path.is_file() and self.engine.can_skip_stage(state, WorkflowStage.MARKETING_RESEARCH):
            strategy = MarketingStrategy.model_validate_json(mkt_path.read_text(encoding="utf-8"))
            loaded_skills = [d.skill_id for d in self.skills_loader.select_for_agent("marketing_research")]
        else:
            strategy = mkt_agent.run(
                MarketingResearchInput(product_input=product_input, product_intelligence=intel)
            )
            loaded_skills = list(mkt_agent.loaded_skill_ids)
            self._write_json(mkt_path, strategy)
            if state.current_stage == WorkflowStage.PRODUCT_ANALYSIS:
                self.engine.advance_stage(state, WorkflowStage.MARKETING_RESEARCH, artifact_path=str(mkt_path))
            else:
                self.engine.save_checkpoint(
                    state, WorkflowStage.MARKETING_RESEARCH, artifact_path=str(mkt_path), approved=True, summary="Re-ran MARKETING_RESEARCH"
                )
        artifacts[WorkflowStage.MARKETING_RESEARCH.value] = str(mkt_path)

        # Stage: CREATIVE_BRIEF
        brief_path = artifacts_dir / "creative_brief.json"
        if (
            not force
            and selected_angle_id is None
            and brief_path.is_file()
            and self.engine.can_skip_stage(state, WorkflowStage.CREATIVE_BRIEF)
        ):
            brief = CreativeBrief.model_validate_json(brief_path.read_text(encoding="utf-8"))
        else:
            brief = CreativeDirectorAgent(llm_client=llm_client).run(
                CreativeDirectorInput(
                    product_input=product_input,
                    marketing_strategy=strategy,
                    selected_angle_id=selected_angle_id,
                )
            )
            self._write_json(brief_path, brief)
            if state.current_stage == WorkflowStage.MARKETING_RESEARCH:
                self.engine.advance_stage(state, WorkflowStage.CREATIVE_BRIEF, artifact_path=str(brief_path))
            else:
                self.engine.save_checkpoint(
                    state, WorkflowStage.CREATIVE_BRIEF, artifact_path=str(brief_path), approved=True, summary="Re-ran CREATIVE_BRIEF"
                )
        artifacts[WorkflowStage.CREATIVE_BRIEF.value] = str(brief_path)

        # Stage: SCRIPT_GENERATION
        existing_scripts = sorted(artifacts_dir.glob("video_script_v*.json"))
        next_version = len(existing_scripts) + 1
        if (
            not force
            and selected_angle_id is None
            and existing_scripts
            and self.engine.can_skip_stage(state, WorkflowStage.SCRIPT_GENERATION)
        ):
            script_path = existing_scripts[-1]
            script = VideoScript.model_validate_json(script_path.read_text(encoding="utf-8"))
        else:
            script = ScriptwriterAgent(llm_client=llm_client).run(
                ScriptwriterInput(
                    product_input=product_input,
                    product_intelligence=intel,
                    marketing_strategy=strategy,
                    creative_brief=brief,
                    version=next_version,
                )
            )
            script_path = artifacts_dir / f"video_script_v{script.version}.json"
            self._write_json(script_path, script)
            if state.current_stage == WorkflowStage.CREATIVE_BRIEF:
                self.engine.advance_stage(state, WorkflowStage.SCRIPT_GENERATION, artifact_path=str(script_path))
            else:
                self.engine.save_checkpoint(
                    state, WorkflowStage.SCRIPT_GENERATION, artifact_path=str(script_path), approved=True, summary=f"Generated script v{script.version}"
                )
        artifacts[WorkflowStage.SCRIPT_GENERATION.value] = str(script_path)

        # Stop strictly at SCRIPT_APPROVAL — never auto-approve human gate!
        if state.current_stage == WorkflowStage.SCRIPT_GENERATION:
            self.engine.advance_stage(state, WorkflowStage.SCRIPT_APPROVAL, artifact_path=str(script_path))

        approval = state.approvals.get(WorkflowStage.SCRIPT_APPROVAL.value)
        awaiting = not (approval and approval.status == ApprovalStatus.APPROVED)

        return Phase2Result(
            project_slug=slug,
            current_stage=state.current_stage,
            execution_mode=mode,
            loaded_marketing_skills=loaded_skills,
            artifacts=artifacts,
            product_intelligence=intel,
            marketing_strategy=strategy,
            creative_brief=brief,
            video_script=script,
            awaiting_human_approval=awaiting,
        )

    def decide_approval(
        self,
        slug: str,
        stage: WorkflowStage,
        status: ApprovalStatus,
        *,
        reviewer: str = "human_operator",
        comment: str = "",
    ) -> ApprovalRecord:
        state = self.engine.load_state(slug)
        return self.engine.record_approval(
            state, stage, status, reviewer=reviewer, comment=comment
        )
