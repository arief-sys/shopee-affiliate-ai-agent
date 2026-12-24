"""16-stage production workflow state machine schemas."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from shopee_studio.models.common import ApprovalStatus, utc_now


class WorkflowStage(str, Enum):
    INPUT_RECEIVED = "INPUT_RECEIVED"
    PRODUCT_ANALYSIS = "PRODUCT_ANALYSIS"
    MARKETING_RESEARCH = "MARKETING_RESEARCH"
    CREATIVE_BRIEF = "CREATIVE_BRIEF"
    SCRIPT_GENERATION = "SCRIPT_GENERATION"
    SCRIPT_APPROVAL = "SCRIPT_APPROVAL"
    VOICE_GENERATION = "VOICE_GENERATION"
    FOOTAGE_ANALYSIS = "FOOTAGE_ANALYSIS"
    VISUAL_PRODUCTION = "VISUAL_PRODUCTION"
    STORYBOARD_APPROVAL = "STORYBOARD_APPROVAL"
    VIDEO_EDITING = "VIDEO_EDITING"
    CAPTION_GENERATION = "CAPTION_GENERATION"
    RENDERING = "RENDERING"
    QUALITY_CONTROL = "QUALITY_CONTROL"
    FINAL_APPROVAL = "FINAL_APPROVAL"
    EXPORT_READY = "EXPORT_READY"


WORKFLOW_ORDER: List[WorkflowStage] = list(WorkflowStage)


class StageSpec(BaseModel):
    stage: WorkflowStage
    owner_agent: str
    input_schema: str
    output_schema: str
    required_skills: List[str] = Field(default_factory=list)
    required_tools: List[str] = Field(default_factory=list)
    validation_rules: List[str] = Field(default_factory=list)
    requires_human_approval: bool = False
    max_retries: int = Field(default=2, ge=0)


class ApprovalRecord(BaseModel):
    stage: WorkflowStage
    status: ApprovalStatus = ApprovalStatus.PENDING
    reviewer: str = "human_operator"
    comment: str = ""
    decided_at: datetime = Field(default_factory=utc_now)


class CheckpointRecord(BaseModel):
    stage: WorkflowStage
    version: int = Field(default=1, ge=1)
    artifact_path: Optional[str] = None
    approved: bool = False
    created_at: datetime = Field(default_factory=utc_now)
    summary: str = ""


class WorkflowState(BaseModel):
    project_slug: str
    product_title: str
    shopee_url: Optional[str] = None
    current_stage: WorkflowStage = WorkflowStage.INPUT_RECEIVED
    completed_stages: List[WorkflowStage] = Field(default_factory=list)
    approvals: Dict[str, ApprovalRecord] = Field(default_factory=dict)
    checkpoints: List[CheckpointRecord] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=utc_now)
