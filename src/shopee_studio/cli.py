"""Command-line interface for Shopee Affiliate AI Studio."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.audit.inspector import inspect_environment
from shopee_studio.graph.builder import build_knowledge_graph
from shopee_studio.routing.router import ModelRouter
from shopee_studio.workflow.engine import ProductionWorkflowEngine


def _cmd_audit(_args: argparse.Namespace) -> int:
    report = inspect_environment()
    print(report.model_dump_json(indent=2))
    return 0


def _cmd_graph(_args: argparse.Namespace) -> int:
    result = build_knowledge_graph()
    print(json.dumps(result["summary"], indent=2))
    return 0


def _cmd_agents(_args: argparse.Namespace) -> int:
    registry = AgentRegistry()
    payload = [a.model_dump(mode="json") for a in registry.list_agents()]
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_route(args: argparse.Namespace) -> int:
    router = ModelRouter()
    decision = router.route(args.task_profile, preferred_model=args.preferred)
    print(decision.model_dump_json(indent=2))
    return 0


def _cmd_init_project(args: argparse.Namespace) -> int:
    engine = ProductionWorkflowEngine()
    state = engine.init_project(args.slug, product_title=args.title, shopee_url=args.url)
    print(state.model_dump_json(indent=2))
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    engine = ProductionWorkflowEngine()
    state = engine.load_state(args.slug)
    print(state.model_dump_json(indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shopee-studio",
        description="Shopee Affiliate AI Studio — Phase 1 CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Inspect local environment safely (no secrets printed)")
    p_audit.set_defaults(func=_cmd_audit)

    p_graph = sub.add_parser("graph", help="Generate local AST + registry knowledge graph artifacts")
    p_graph.set_defaults(func=_cmd_graph)

    p_agents = sub.add_parser("agents", help="List all 12 registered agent contracts")
    p_agents.set_defaults(func=_cmd_agents)

    p_route = sub.add_parser("route", help="Resolve model routing for a task profile")
    p_route.add_argument("task_profile", help="Task profile name from config/models.json")
    p_route.add_argument("--preferred", default=None, help="Optional candidate model name")
    p_route.set_defaults(func=_cmd_route)

    p_init = sub.add_parser("init-project", help="Initialize a new resumable production project")
    p_init.add_argument("slug", help="Project slug (folder name under projects/)")
    p_init.add_argument("--title", required=True, help="Product title")
    p_init.add_argument("--url", default=None, help="Shopee affiliate product URL")
    p_init.set_defaults(func=_cmd_init_project)

    p_status = sub.add_parser("status", help="Show workflow status for an existing project")
    p_status.add_argument("slug", help="Project slug")
    p_status.set_defaults(func=_cmd_status)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
