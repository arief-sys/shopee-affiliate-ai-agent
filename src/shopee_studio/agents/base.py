"""Base contracts for specialized Studio agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, List

from pydantic import BaseModel, Field

from shopee_studio.models.workflow import WorkflowStage


class AgentContract(BaseModel):
    agent_id: str
    display_name: str
    mission: str
    owned_stages: List[WorkflowStage] = Field(default_factory=list)
    input_schemas: List[str] = Field(default_factory=list)
    output_schemas: List[str] = Field(default_factory=list)
    default_task_profile: str
    required_skills: List[str] = Field(default_factory=list)
    required_tools: List[str] = Field(default_factory=list)
    mcp_servers: List[str] = Field(default_factory=list)
    human_approval_gate: bool = False


class BaseAgent(ABC):
    contract: AgentContract

    @abstractmethod
    def run(self, payload: Any) -> Any:
        """Execute agent logic for the given validated payload."""
