"""Local AST + registry architectural knowledge graph builder (Graphify companion)."""

from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.models.workflow import WORKFLOW_ORDER
from shopee_studio.providers.media import ProviderRegistry
from shopee_studio.workflow.engine import STAGE_SPECS

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]


def _module_name_from_path(src_root: Path, file_path: Path) -> str:
    rel = file_path.relative_to(src_root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _extract_python_imports(src_root: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    nodes: Set[str] = set()
    edges: List[Dict[str, str]] = []
    for py_file in sorted(src_root.rglob("*.py")):
        mod = _module_name_from_path(src_root, py_file)
        if not mod:
            continue
        nodes.add(mod)
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("shopee_studio"):
                edges.append(
                    {
                        "source": mod,
                        "target": node.module,
                        "relation": "imports",
                        "provenance": "EXTRACTED",
                    }
                )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("shopee_studio"):
                        edges.append(
                            {
                                "source": mod,
                                "target": alias.name,
                                "relation": "imports",
                                "provenance": "EXTRACTED",
                            }
                        )
    # Deduplicate while preserving deterministic order
    seen: Set[Tuple[str, str, str]] = set()
    deduped: List[Dict[str, str]] = []
    for e in edges:
        key = (e["source"], e["target"], e["relation"])
        if key not in seen and e["source"] != e["target"]:
            seen.add(key)
            deduped.append(e)
    return sorted(nodes), deduped


def _safe_id(value: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in value)


def build_knowledge_graph(repo_root: Path | None = None) -> Dict[str, Any]:
    root = Path(repo_root) if repo_root else DEFAULT_REPO_ROOT
    src_root = root / "src"
    docs_graph = root / "docs" / "graph"
    docs_graph.mkdir(parents=True, exist_ok=True)

    modules, import_edges = _extract_python_imports(src_root)
    agent_registry = AgentRegistry()
    provider_registry = ProviderRegistry(root / "config" / "providers.json")

    duplicate_owners = agent_registry.find_duplicate_stage_owners()
    stage_owner_mismatches: List[str] = []
    for stage in WORKFLOW_ORDER:
        spec = STAGE_SPECS[stage]
        owner = agent_registry.owner_for_stage(stage)
        if owner is None or owner.agent_id != spec.owner_agent:
            stage_owner_mismatches.append(
                f"{stage.value}: spec={spec.owner_agent}, registry={owner.agent_id if owner else None}"
            )

    agent_nodes = [
        {
            "id": a.agent_id,
            "type": "agent",
            "display_name": a.display_name,
            "owned_stages": [s.value for s in a.owned_stages],
            "human_approval_gate": a.human_approval_gate,
            "provenance": "EXTRACTED",
        }
        for a in agent_registry.list_agents()
    ]
    provider_nodes = [
        {
            "id": p.capability.provider_id,
            "type": f"provider_{p.capability.category}",
            "license": p.capability.license,
            "isolated_out_of_process": p.capability.isolated_out_of_process,
            "mcp_server": p.capability.mcp_server,
            "status": p.declared_status.value,
            "provenance": "EXTRACTED",
        }
        for p in provider_registry.list_providers()
    ]

    agent_edges: List[Dict[str, str]] = []
    mcp_edges: List[Dict[str, str]] = []
    for a in agent_registry.list_agents():
        for s in a.owned_stages:
            agent_edges.append(
                {
                    "source": a.agent_id,
                    "target": s.value,
                    "relation": "owns_stage",
                    "provenance": "EXTRACTED",
                }
            )
        for mcp in a.mcp_servers:
            mcp_edges.append(
                {
                    "source": a.agent_id,
                    "target": mcp,
                    "relation": "uses_mcp",
                    "provenance": "EXTRACTED",
                }
            )

    # Explicit INFERRED architectural layer links (distinct from EXTRACTED AST facts)
    inferred_edges = [
        {
            "source": "marketing_research",
            "target": "scriptwriter",
            "relation": "informs_creative_angles",
            "provenance": "INFERRED",
        },
        {
            "source": "product_intelligence",
            "target": "quality_assurance",
            "relation": "supplies_fact_baseline",
            "provenance": "INFERRED",
        },
        {
            "source": "footage_intelligence",
            "target": "video_editor",
            "relation": "supplies_shot_selection",
            "provenance": "INFERRED",
        },
        {
            "source": "social_packaging",
            "target": "quality_assurance",
            "relation": "supplies_disclosure_and_copy",
            "provenance": "INFERRED",
        },
    ]

    graph_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generator": "shopee_studio.graph.builder (local AST companion to Graphify)",
        "summary": {
            "python_modules": len(modules),
            "extracted_import_edges": len(import_edges),
            "agents": len(agent_nodes),
            "providers": len(provider_nodes),
            "workflow_stages": len(WORKFLOW_ORDER),
            "extracted_agent_stage_edges": len(agent_edges),
            "extracted_mcp_edges": len(mcp_edges),
            "inferred_edges": len(inferred_edges),
            "duplicate_stage_owners": duplicate_owners,
            "stage_owner_mismatches": stage_owner_mismatches,
        },
        "nodes": {
            "modules": modules,
            "agents": agent_nodes,
            "providers": provider_nodes,
            "stages": [s.value for s in WORKFLOW_ORDER],
        },
        "edges": {
            "imports": import_edges,
            "agent_stages": agent_edges,
            "mcp_links": mcp_edges,
            "inferred": inferred_edges,
        },
    }

    # 1. DEPENDENCY_MAP.json
    dep_path = docs_graph / "DEPENDENCY_MAP.json"
    dep_path.write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")

    # 2. ARCHITECTURE_MAP.mmd
    arch_lines = ["flowchart TD"]
    for mod in modules:
        arch_lines.append(f'    {_safe_id(mod)}["{mod}"]')
    for e in import_edges:
        arch_lines.append(f'    {_safe_id(e["source"])} --> {_safe_id(e["target"])}')
    (docs_graph / "ARCHITECTURE_MAP.mmd").write_text("\n".join(arch_lines) + "\n", encoding="utf-8")

    # 3. AGENT_RELATIONSHIPS.mmd
    ag_lines = ["flowchart LR"]
    for a in agent_registry.list_agents():
        ag_lines.append(f'    agent_{_safe_id(a.agent_id)}["{a.display_name}"]')
    for s in WORKFLOW_ORDER:
        ag_lines.append(f'    stage_{_safe_id(s.value)}["{s.value}"]')
    for e in agent_edges:
        ag_lines.append(
            f'    agent_{_safe_id(e["source"])} -->|owns| stage_{_safe_id(e["target"])}'
        )
    for e in inferred_edges:
        ag_lines.append(
            f'    agent_{_safe_id(e["source"])} -.->|"{e["relation"]} (inferred)"| agent_{_safe_id(e["target"])}'
        )
    (docs_graph / "AGENT_RELATIONSHIPS.mmd").write_text("\n".join(ag_lines) + "\n", encoding="utf-8")

    # 4. MCP_RELATIONSHIPS.mmd
    mcp_lines = ["flowchart LR"]
    seen_mcps: Set[str] = set()
    for e in mcp_edges:
        ag_id = _safe_id(e["source"])
        mcp_id = _safe_id(e["target"])
        mcp_lines.append(f'    ag_{ag_id}["{e["source"]}"]')
        if e["target"] not in seen_mcps:
            seen_mcps.add(e["target"])
            mcp_lines.append(f'    mcp_{mcp_id}["MCP: {e["target"]}"]')
        mcp_lines.append(f"    ag_{ag_id} --> mcp_{mcp_id}")
    (docs_graph / "MCP_RELATIONSHIPS.mmd").write_text("\n".join(mcp_lines) + "\n", encoding="utf-8")

    # 5. GRAPH_REPORT.md
    s = graph_payload["summary"]
    report_lines = [
        "# Knowledge Graph Report — Shopee Affiliate AI Studio",
        "",
        f"> **Generated:** {graph_payload['generated_at']}  ",
        f"> **Generator:** `{graph_payload['generator']}`  ",
        "> **Note:** Antigravity `graphify_graphify` MCP is signed in and indexed for `arief-sys/shopee-affiliate-ai-agent` (commit `af27f9b`: `288` nodes, `769` edges, `15` communities). This report is also generated deterministically from local Python AST and registry schemas for immediate uncommitted change inspection.",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Count | Provenance |",
        "|---|---|---|",
        f"| Python Modules | `{s['python_modules']}` | EXTRACTED |",
        f"| Module Import Edges | `{s['extracted_import_edges']}` | EXTRACTED |",
        f"| Registered Agents | `{s['agents']}` | EXTRACTED |",
        f"| Registered Providers | `{s['providers']}` | EXTRACTED |",
        f"| Workflow Stages | `{s['workflow_stages']}` | EXTRACTED |",
        f"| Agent-to-Stage Edges | `{s['extracted_agent_stage_edges']}` | EXTRACTED |",
        f"| Agent-to-MCP Edges | `{s['extracted_mcp_edges']}` | EXTRACTED |",
        f"| Cross-Agent Data Edges | `{s['inferred_edges']}` | INFERRED |",
        "",
        "## Structural Integrity Checks",
        "",
        f"- **Duplicate stage owners:** `{len(duplicate_owners)}` "
        + ("(PASS)" if not duplicate_owners else f"(FAIL: {duplicate_owners})"),
        f"- **Stage/registry mismatches:** `{len(stage_owner_mismatches)}` "
        + ("(PASS)" if not stage_owner_mismatches else f"(FAIL: {stage_owner_mismatches})"),
        "",
        "## AGPL-3.0 Isolation Verification",
        "",
    ]
    for p in provider_registry.list_providers():
        if "AGPL" in p.capability.license:
            state = "ISOLATED (PASS)" if p.capability.isolated_out_of_process else "NOT ISOLATED (FAIL)"
            report_lines.append(
                f"- `{p.capability.provider_id}` (`{p.capability.license}`): `{state}`"
            )
    report_lines.extend(
        [
            "",
            "## Generated Graph Files",
            "",
            "- `ARCHITECTURE_MAP.mmd`",
            "- `DEPENDENCY_MAP.json`",
            "- `AGENT_RELATIONSHIPS.mmd`",
            "- `MCP_RELATIONSHIPS.mmd`",
            "- `GRAPH_REPORT.md`",
        ]
    )
    (docs_graph / "GRAPH_REPORT.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return graph_payload
