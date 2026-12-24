"""Loader and selector for vendored MIT skills from coreyhaines31/marketingskills."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field


DEFAULT_MARKETING_SKILLS_ROOT = (
    Path(__file__).resolve().parents[3] / "third_party" / "marketingskills" / "skills"
)

# Verified skill IDs present in third_party/marketingskills/skills/
AGENT_SKILL_MAP: Dict[str, List[str]] = {
    "product_intelligence": [
        "product-marketing",
        "customer-research",
    ],
    "marketing_research": [
        "product-marketing",
        "customer-research",
        "marketing-psychology",
        "marketing-plan",
        "competitor-profiling",
        "offers",
        "pricing",
        "cro",
        "ab-testing",
        "analytics",
    ],
    "creative_director": [
        "ad-creative",
        "content-strategy",
        "video",
        "social",
        "marketing-psychology",
    ],
    "scriptwriter": [
        "copywriting",
        "copy-editing",
        "ad-creative",
        "video",
        "offers",
        "launch",
    ],
    "social_packaging": [
        "social",
        "copywriting",
        "copy-editing",
        "ad-creative",
    ],
}


class MarketingSkillSummary(BaseModel):
    skill_id: str
    name: str
    description: str
    path: str
    source_repo: str = "coreyhaines31/marketingskills"
    license: str = "MIT"


class MarketingSkillDocument(MarketingSkillSummary):
    body: str = ""
    metadata: Dict[str, str] = Field(default_factory=dict)


def _parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return {}, normalized
    end_idx = normalized.find("\n---\n", 4)
    if end_idx == -1:
        return {}, normalized
    raw_header = normalized[4:end_idx]
    body = normalized[end_idx + 5 :].strip()

    meta: Dict[str, str] = {}
    current_key: Optional[str] = None
    for line in raw_header.splitlines():
        if not line.strip():
            continue
        if line.startswith((" ", "\t")) and current_key:
            meta[current_key] = f"{meta[current_key]} {line.strip()}".strip()
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if val in (">", "|", ">-", "|-"):
                val = ""
            meta[key] = val
            current_key = key
    return meta, body


class MarketingSkillsLoader:
    """Discovers and reads real SKILL.md playbooks from third_party/marketingskills/skills."""

    def __init__(self, skills_root: Path | None = None) -> None:
        self.skills_root = Path(skills_root) if skills_root else DEFAULT_MARKETING_SKILLS_ROOT

    def is_available(self) -> bool:
        return self.skills_root.is_dir()

    def _load_file(self, skill_dir: Path) -> Optional[MarketingSkillDocument]:
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            return None
        raw = skill_md.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        skill_id = skill_dir.name
        return MarketingSkillDocument(
            skill_id=skill_id,
            name=meta.get("name") or skill_id,
            description=meta.get("description", ""),
            path=str(skill_md),
            body=body,
            metadata=meta,
        )

    def list_skills(self) -> List[MarketingSkillSummary]:
        if not self.is_available():
            return []
        results: List[MarketingSkillSummary] = []
        for entry in sorted(self.skills_root.iterdir(), key=lambda p: p.name):
            if not entry.is_dir():
                continue
            doc = self._load_file(entry)
            if doc is not None:
                results.append(
                    MarketingSkillSummary(
                        skill_id=doc.skill_id,
                        name=doc.name,
                        description=doc.description,
                        path=doc.path,
                        source_repo=doc.source_repo,
                        license=doc.license,
                    )
                )
        return results

    def get_skill(self, skill_id: str) -> MarketingSkillDocument:
        skill_dir = self.skills_root / skill_id
        doc = self._load_file(skill_dir)
        if doc is None:
            raise FileNotFoundError(
                f"Skill '{skill_id}' not found under {self.skills_root}"
            )
        return doc

    def select_for_agent(self, agent_id: str) -> List[MarketingSkillDocument]:
        preferred_ids = AGENT_SKILL_MAP.get(agent_id, [])
        if not self.is_available() or not preferred_ids:
            return []
        selected: List[MarketingSkillDocument] = []
        for sid in preferred_ids:
            doc = self._load_file(self.skills_root / sid)
            if doc is not None:
                selected.append(doc)
        return selected

    def license_present(self) -> bool:
        return (self.skills_root.parent / "LICENSE").is_file()
