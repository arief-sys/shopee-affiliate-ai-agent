"""Centralized model routing with explicit substitution logging."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


DEFAULT_MODELS_CONFIG = Path(__file__).resolve().parents[3] / "config" / "models.json"


class RoutingDecision(BaseModel):
    task_profile: str
    requested_model: Optional[str] = None
    resolved_model: str
    provider: str = "google_gemini"
    tier: str = "unknown"
    status: str = "unknown"
    substituted: bool = False
    substitution_reason: Optional[str] = None
    fallback_chain: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ModelRouter:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = Path(config_path) if config_path else DEFAULT_MODELS_CONFIG
        self.config: Dict[str, Any] = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.substitution_log: List[RoutingDecision] = []

    def _build_decision(
        self,
        *,
        task_profile: str,
        requested_model: Optional[str],
        resolved_model: str,
        substituted: bool,
        reason: Optional[str],
        fallback_chain: List[str],
    ) -> RoutingDecision:
        meta = self.config.get("models", {}).get(resolved_model, {})
        decision = RoutingDecision(
            task_profile=task_profile,
            requested_model=requested_model,
            resolved_model=resolved_model,
            provider=meta.get("provider", "google_gemini"),
            tier=meta.get("tier", "unknown"),
            status=meta.get("status", "Unsupported or unavailable"),
            substituted=substituted,
            substitution_reason=reason,
            fallback_chain=fallback_chain,
        )
        if substituted:
            self.substitution_log.append(decision)
        return decision

    def route(self, task_profile: str, preferred_model: Optional[str] = None) -> RoutingDecision:
        profiles = self.config.get("task_profiles", {})
        if task_profile not in profiles:
            raise ValueError(f"Unknown task_profile '{task_profile}'. Valid: {sorted(profiles.keys())}")

        profile = profiles[task_profile]
        primary: str = profile["primary"]
        fallbacks: List[str] = list(profile.get("fallbacks", []))
        models = self.config.get("models", {})

        if not preferred_model:
            return self._build_decision(
                task_profile=task_profile,
                requested_model=None,
                resolved_model=primary,
                substituted=False,
                reason=None,
                fallback_chain=fallbacks,
            )

        # 1. Exact verified public model ID
        if preferred_model in models:
            return self._build_decision(
                task_profile=task_profile,
                requested_model=preferred_model,
                resolved_model=preferred_model,
                substituted=False,
                reason=None,
                fallback_chain=[m for m in [primary, *fallbacks] if m != preferred_model],
            )

        # 2. IDE reasoning tier alias (e.g. "Gemini Neon High")
        ide_models = self.config.get("ide_models", {})
        if preferred_model in ide_models:
            entry = ide_models[preferred_model]
            target = entry["api_equivalent"]
            return self._build_decision(
                task_profile=task_profile,
                requested_model=preferred_model,
                resolved_model=target,
                substituted=True,
                reason=(
                    f"'{preferred_model}' is an Antigravity IDE tier alias ({entry['ide_display_name']}); "
                    f"mapped to public API model '{target}'."
                ),
                fallback_chain=fallbacks,
            )

        # 3. Known unsupported / aliased candidate names (e.g. "Gemini Omni 2.1 Flash")
        unsupported = self.config.get("unsupported_aliases", {})
        if preferred_model in unsupported:
            entry = unsupported[preferred_model]
            target = entry["replacement"]
            return self._build_decision(
                task_profile=task_profile,
                requested_model=preferred_model,
                resolved_model=target,
                substituted=True,
                reason=entry["reason"],
                fallback_chain=fallbacks,
            )

        # 4. Deprecated model prefixes
        lowered = preferred_model.lower()
        for rule in self.config.get("deprecated_prefixes", []):
            if lowered.startswith(rule["prefix"].lower()):
                target = rule["tts_replacement"] if task_profile == "tts" else rule["default_replacement"]
                return self._build_decision(
                    task_profile=task_profile,
                    requested_model=preferred_model,
                    resolved_model=target,
                    substituted=True,
                    reason=f"Deprecated model '{preferred_model}': {rule['reason']} Substituted '{target}'.",
                    fallback_chain=[m for m in fallbacks if m != target],
                )

        # 5. Any other unknown model -> explicit substitution to profile primary
        return self._build_decision(
            task_profile=task_profile,
            requested_model=preferred_model,
            resolved_model=primary,
            substituted=True,
            reason=(
                f"Model '{preferred_model}' is not in verified registry; "
                f"substituted task_profile '{task_profile}' primary '{primary}'."
            ),
            fallback_chain=fallbacks,
        )
