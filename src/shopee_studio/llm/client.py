"""LLM client abstraction with honest runtime availability checks and ModelRouter integration."""

from __future__ import annotations

import importlib.util
import json
import os
from typing import Any, Literal, Optional, Type, TypeVar

from pydantic import BaseModel

from shopee_studio.env import load_studio_env
from shopee_studio.routing.router import ModelRouter, RoutingDecision

T = TypeVar("T", bound=BaseModel)

ExecutionMode = Literal["gemini_api", "deterministic_offline"]


class LLMExecutionMeta(BaseModel):
    mode: ExecutionMode
    task_profile: str
    routing_decision: RoutingDecision
    warning: Optional[str] = None


def _has_google_genai_sdk() -> bool:
    try:
        return importlib.util.find_spec("google.genai") is not None
    except ModuleNotFoundError:
        return False


def _has_gemini_api_key() -> bool:
    load_studio_env()
    return bool(os.environ.get("GEMINI_API_KEY"))


class GeminiLLMClient:
    """Thin live adapter for Google Gemini Interactions API (`google-genai >= 3.8.0`)."""

    def __init__(self, router: ModelRouter | None = None) -> None:
        load_studio_env()
        self.router = router or ModelRouter()

    @staticmethod
    def sdk_installed() -> bool:
        return _has_google_genai_sdk()

    @staticmethod
    def api_key_present() -> bool:
        return _has_gemini_api_key()

    @classmethod
    def is_available(cls) -> bool:
        return cls.sdk_installed() and cls.api_key_present()

    def unavailable_reason(self) -> Optional[str]:
        missing = []
        if not self.sdk_installed():
            missing.append("google-genai SDK not installed (`pip install -U google-genai`)")
        if not self.api_key_present():
            missing.append("GEMINI_API_KEY environment variable not set")
        return "; ".join(missing) if missing else None

    def generate_json(
        self,
        *,
        task_profile: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        preferred_model: Optional[str] = None,
    ) -> tuple[T, LLMExecutionMeta]:
        decision = self.router.route(task_profile, preferred_model=preferred_model)
        if not self.is_available():
            reason = self.unavailable_reason() or "Gemini API unavailable"
            raise RuntimeError(
                f"GeminiLLMClient cannot execute live call for '{task_profile}': {reason}."
            )

        # Late import keeps Phase 1/2 runnable without google-genai installed
        from google import genai  # type: ignore[import-not-found]

        client = genai.Client()
        interaction = client.interactions.create(
            model=decision.resolved_model,
            system_instruction=system_prompt,
            input=user_prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": response_schema.model_json_schema(),
            },
        )
        raw_text = interaction.output_text
        if not raw_text:
            raise RuntimeError(
                f"Gemini model '{decision.resolved_model}' returned empty output for '{task_profile}'."
            )
        parsed: Any = json.loads(raw_text)
        result = response_schema.model_validate(parsed)
        meta = LLMExecutionMeta(
            mode="gemini_api",
            task_profile=task_profile,
            routing_decision=decision,
            warning=decision.substitution_reason if decision.substituted else None,
        )
        return result, meta


def resolve_execution_mode(
    requested_mode: str = "auto",
    llm_client: GeminiLLMClient | None = None,
) -> ExecutionMode:
    client = llm_client or GeminiLLMClient()
    norm = requested_mode.lower().strip()
    if norm not in ("auto", "offline", "gemini"):
        raise ValueError(f"Invalid mode '{requested_mode}'. Expected: auto, offline, gemini.")
    if norm == "offline":
        return "deterministic_offline"
    if norm == "gemini":
        if not client.is_available():
            raise RuntimeError(
                f"Live Gemini mode requested but unavailable: {client.unavailable_reason()}."
            )
        return "gemini_api"
    return "gemini_api" if client.is_available() else "deterministic_offline"
