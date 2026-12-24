"""Safe, read-only local environment auditor (never exposes secret values)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from shopee_studio.models.common import IntegrationStatus


EXPECTED_ENV_VARS = [
    "GEMINI_API_KEY",
    "ELEVENLABS_API_KEY",
    "HEYGEN_API_KEY",
    "DASHSCOPE_API_KEY",
    "OPENAI_API_KEY",
    "VOICESTUDIO_BASE_URL",
    "INVIDEO_API_TOKEN",
    "DREAMINA_API_TOKEN",
]

INSPECTED_BINARIES = [
    ("python", ["--version"]),
    ("node", ["-v"]),
    ("npm", ["-v"]),
    ("git", ["--version"]),
    ("ffmpeg", ["-version"]),
    ("ffprobe", ["-version"]),
    ("uv", ["--version"]),
    ("gh", ["--version"]),
    ("graphify", ["--version"]),
    ("gemini-api", ["--version"]),
]


class BinaryStatus(BaseModel):
    name: str
    path: Optional[str] = None
    version_line: Optional[str] = None
    status: IntegrationStatus


class EnvironmentReport(BaseModel):
    os_platform: str
    python_version: str
    cpu_count: Optional[int]
    binaries: List[BinaryStatus] = Field(default_factory=list)
    env_var_presence: Dict[str, bool] = Field(default_factory=dict)


def _probe_version(binary_path: str, args: List[str]) -> Optional[str]:
    try:
        proc = subprocess.run(
            [binary_path, *args],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        output = (proc.stdout or proc.stderr or "").strip()
        return output.splitlines()[0] if output else None
    except (OSError, subprocess.SubprocessError):
        return None


def inspect_environment() -> EnvironmentReport:
    binaries: List[BinaryStatus] = []
    for name, args in INSPECTED_BINARIES:
        path = shutil.which(name)
        if path:
            version = _probe_version(path, args)
            status = (
                IntegrationStatus.INSTALLED_AND_VERIFIED
                if version
                else IntegrationStatus.INSTALLED_NOT_VERIFIED
            )
            binaries.append(BinaryStatus(name=name, path=path, version_line=version, status=status))
        else:
            binaries.append(
                BinaryStatus(
                    name=name,
                    path=None,
                    version_line=None,
                    status=IntegrationStatus.AVAILABLE_NOT_INSTALLED,
                )
            )

    # Presence check ONLY — NEVER read or emit secret values.
    env_presence = {var: bool(os.environ.get(var)) for var in EXPECTED_ENV_VARS}

    return EnvironmentReport(
        os_platform=platform.platform(),
        python_version=platform.python_version(),
        cpu_count=os.cpu_count(),
        binaries=binaries,
        env_var_presence=env_presence,
    )
