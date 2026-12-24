"""Command-line interface for Shopee Affiliate AI Studio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.agents.voice_production import load_voice_profiles
from shopee_studio.audio.processor import analyze_audio_quality
from shopee_studio.audit.inspector import inspect_environment
from shopee_studio.env import load_studio_env
from shopee_studio.footage.analyzer import classify_camera_angles, detect_scenes, probe_video_clip
from shopee_studio.graph.builder import build_knowledge_graph
from shopee_studio.ingest.folder import load_product_folder
from shopee_studio.models.common import ApprovalStatus
from shopee_studio.models.product import ProductInput
from shopee_studio.models.workflow import WorkflowStage
from shopee_studio.pipeline.phase2 import Phase2Pipeline
from shopee_studio.pipeline.phase3 import Phase3Pipeline
from shopee_studio.pipeline.phase4 import Phase4Pipeline
from shopee_studio.pipeline.phase5 import Phase5Pipeline
from shopee_studio.pipeline.phase7 import Phase7Pipeline
from shopee_studio.providers.voice import (
    ElevenLabsProvider,
    GeminiTTSProvider,
    OfflineDraftTTSProvider,
    VoiceStudioProvider,
)
from shopee_studio.routing.router import ModelRouter
from shopee_studio.skills.marketing import MarketingSkillsLoader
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


def _cmd_skills(_args: argparse.Namespace) -> int:
    loader = MarketingSkillsLoader()
    skills = loader.list_skills()
    payload = {
        "source_repo": "coreyhaines31/marketingskills",
        "license": "MIT",
        "license_present": loader.license_present(),
        "count": len(skills),
        "skills": [s.skill_id for s in skills],
    }
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_init_project(args: argparse.Namespace) -> int:
    engine = ProductionWorkflowEngine()
    state = engine.init_project(args.slug, product_title=args.title, shopee_url=args.url)
    print(state.model_dump_json(indent=2))
    return 0


def _cmd_run_phase2(args: argparse.Namespace) -> int:
    if args.input_json:
        raw = Path(args.input_json).read_text(encoding="utf-8")
        product = ProductInput.model_validate_json(raw)
        product = product.model_copy(update={"project_slug": args.slug})
    else:
        product = ProductInput(project_slug=args.slug, product_title=args.title or args.slug)

    projects_root = Path(args.projects_root) if args.projects_root else None
    pipeline = Phase2Pipeline(projects_root=projects_root)
    result = pipeline.run(
        product,
        selected_angle_id=args.angle,
        requested_mode=args.mode,
        force=args.force,
    )
    print(result.model_dump_json(indent=2))
    return 0


def _cmd_approve(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    pipeline = Phase2Pipeline(projects_root=projects_root)
    record = pipeline.decide_approval(
        args.slug,
        WorkflowStage(args.stage),
        ApprovalStatus(args.decision),
        reviewer=args.reviewer,
        comment=args.comment,
    )
    print(record.model_dump_json(indent=2))
    return 0


def _cmd_voices(_args: argparse.Namespace) -> int:
    profiles = load_voice_profiles()
    providers = [
        GeminiTTSProvider(),
        ElevenLabsProvider(),
        VoiceStudioProvider(),
        OfflineDraftTTSProvider(),
    ]
    payload = {
        "profiles": {pid: p.model_dump(mode="json") for pid, p in profiles.items()},
        "providers": {p.capability.provider_id: p.check_health().model_dump(mode="json") for p in providers},
    }
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_check_audio(args: argparse.Namespace) -> int:
    report = analyze_audio_quality(
        Path(args.wav_path),
        clip_threshold_dbfs=args.clip_threshold,
        max_silence_sec=args.max_silence,
    )
    print(report.model_dump_json(indent=2))
    return 0


def _cmd_run_phase3(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    pipeline = Phase3Pipeline(projects_root=projects_root)
    result = pipeline.run(
        args.slug,
        profile_id=args.profile,
        provider_mode=args.mode,
        allow_non_commercial=args.allow_non_commercial,
        force=args.force,
    )
    print(result.model_dump_json(indent=2))
    return 0


def _cmd_inspect_clip(args: argparse.Namespace) -> int:
    path = Path(args.video_path)
    meta = probe_video_clip(path, clip_id=path.stem)
    scenes = detect_scenes(path, meta.clip_id, duration_sec=meta.duration_sec, threshold=args.scene_threshold)
    angles = classify_camera_angles(meta, scenes)
    payload = {
        "clip": meta.model_dump(mode="json"),
        "scenes": [s.model_dump(mode="json") for s in scenes],
        "angles": [a.model_dump(mode="json") for a in angles],
    }
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_analyze_footage(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    pipeline = Phase4Pipeline(projects_root=projects_root)
    result = pipeline.run(
        args.slug,
        footage_paths=args.footage,
        scene_threshold=args.scene_threshold,
        force=args.force,
    )
    print(result.model_dump_json(indent=2))
    return 0


def _cmd_prepare_storyboard(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    res = Phase5Pipeline(projects_root=projects_root).prepare_storyboard(
        args.slug, force=args.force
    )
    print(res.model_dump_json(indent=2))
    return 0


def _cmd_edit_video(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    res = Phase5Pipeline(projects_root=projects_root).edit_video(
        args.slug,
        width=args.width,
        height=args.height,
        fps=args.fps,
        force=args.force,
    )
    print(res.model_dump_json(indent=2))
    return 0


def _cmd_ingest_folder(args: argparse.Namespace) -> int:
    product = load_product_folder(
        Path(args.folder_path),
        slug=args.slug,
        shopee_url=args.url,
        price_display=args.price,
        language=args.language,
    )
    if args.run_phase2:
        projects_root = Path(args.projects_root) if args.projects_root else None
        res = Phase2Pipeline(projects_root=projects_root).run(
            product, requested_mode=args.mode, force=args.force
        )
        print(res.model_dump_json(indent=2))
    else:
        print(product.model_dump_json(indent=2))
    return 0


def _cmd_run_phase7(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    res = Phase7Pipeline(projects_root=projects_root).run_post_production(
        args.slug,
        width=args.width,
        height=args.height,
        fps=args.fps,
    )
    print(res.model_dump_json(indent=2))
    return 0


def _cmd_finalize_export(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else None
    res = Phase7Pipeline(projects_root=projects_root).finalize_export(args.slug)
    print(res.model_dump_json(indent=2))
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    engine = ProductionWorkflowEngine()
    state = engine.load_state(args.slug)
    print(state.model_dump_json(indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shopee-studio",
        description="Shopee Affiliate AI Studio — CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Inspect local environment safely (no secrets printed)")
    p_audit.set_defaults(func=_cmd_audit)

    p_graph = sub.add_parser("graph", help="Generate local AST + registry knowledge graph artifacts")
    p_graph.set_defaults(func=_cmd_graph)

    p_agents = sub.add_parser("agents", help="List all 12 registered agent contracts")
    p_agents.set_defaults(func=_cmd_agents)

    p_skills = sub.add_parser("skills", help="List verified vendored marketingskills (MIT)")
    p_skills.set_defaults(func=_cmd_skills)

    p_route = sub.add_parser("route", help="Resolve model routing for a task profile")
    p_route.add_argument("task_profile", help="Task profile name from config/models.json")
    p_route.add_argument("--preferred", default=None, help="Optional candidate model name")
    p_route.set_defaults(func=_cmd_route)

    p_init = sub.add_parser("init-project", help="Initialize a new resumable production project")
    p_init.add_argument("slug", help="Project slug (folder name under projects/)")
    p_init.add_argument("--title", required=True, help="Product title")
    p_init.add_argument("--url", default=None, help="Shopee affiliate product URL")
    p_init.set_defaults(func=_cmd_init_project)

    p_p2 = sub.add_parser("run-phase2", help="Run Phase 2 pipeline up to SCRIPT_APPROVAL")
    p_p2.add_argument("slug", help="Project slug")
    p_p2.add_argument("--input-json", default=None, help="Path to ProductInput JSON file")
    p_p2.add_argument("--title", default=None, help="Product title if --input-json omitted")
    p_p2.add_argument("--angle", default=None, help="Optional selected_angle_id")
    p_p2.add_argument("--mode", default="auto", choices=["auto", "offline", "gemini"])
    p_p2.add_argument("--force", action="store_true", help="Re-run completed Phase 2 stages")
    p_p2.add_argument("--projects-root", default=None, help="Override projects root directory")
    p_p2.set_defaults(func=_cmd_run_phase2)

    p_app = sub.add_parser("approve", help="Record a human approval gate decision")
    p_app.add_argument("slug", help="Project slug")
    p_app.add_argument(
        "--stage",
        required=True,
        choices=["SCRIPT_APPROVAL", "STORYBOARD_APPROVAL", "FINAL_APPROVAL"],
    )
    p_app.add_argument(
        "--decision",
        required=True,
        choices=["approved", "rejected", "revision_requested"],
    )
    p_app.add_argument("--reviewer", default="human_operator")
    p_app.add_argument("--comment", default="")
    p_app.add_argument("--projects-root", default=None, help="Override projects root directory")
    p_app.set_defaults(func=_cmd_approve)

    p_voices = sub.add_parser("voices", help="List voice profiles and live VoiceProvider health")
    p_voices.set_defaults(func=_cmd_voices)

    p_check = sub.add_parser("check-audio", help="Run FFmpeg/FFprobe QA checks on a WAV file")
    p_check.add_argument("wav_path", help="Path to WAV file")
    p_check.add_argument("--clip-threshold", type=float, default=-0.5)
    p_check.add_argument("--max-silence", type=float, default=1.5)
    p_check.set_defaults(func=_cmd_check_audio)

    p_p3 = sub.add_parser("run-phase3", help="Run Phase 3 voice production after SCRIPT_APPROVAL")
    p_p3.add_argument("slug", help="Project slug")
    p_p3.add_argument("--profile", default="id_warm_narrator", help="Voice profile ID from config/voices.json")
    p_p3.add_argument(
        "--mode",
        default="auto",
        choices=["auto", "gemini", "elevenlabs", "voicestudio", "offline_draft"],
    )
    p_p3.add_argument("--allow-non-commercial", action="store_true")
    p_p3.add_argument("--force", action="store_true")
    p_p3.add_argument("--projects-root", default=None)
    p_p3.set_defaults(func=_cmd_run_phase3)

    p_insp = sub.add_parser("inspect-clip", help="Probe a video clip with ffprobe and FFmpeg scdet")
    p_insp.add_argument("video_path", help="Path to video clip")
    p_insp.add_argument("--scene-threshold", type=float, default=10.0)
    p_insp.set_defaults(func=_cmd_inspect_clip)

    p_p4 = sub.add_parser("analyze-footage", help="Run Phase 4 footage intelligence & multi-angle director")
    p_p4.add_argument("slug", help="Project slug")
    p_p4.add_argument("--footage", nargs="+", default=None, help="Raw video footage paths")
    p_p4.add_argument("--scene-threshold", type=float, default=10.0)
    p_p4.add_argument("--force", action="store_true")
    p_p4.add_argument("--projects-root", default=None)
    p_p4.set_defaults(func=_cmd_analyze_footage)

    p_sb = sub.add_parser("prepare-storyboard", help="Run Visual Production and stop at STORYBOARD_APPROVAL")
    p_sb.add_argument("slug", help="Project slug")
    p_sb.add_argument("--force", action="store_true")
    p_sb.add_argument("--projects-root", default=None)
    p_sb.set_defaults(func=_cmd_prepare_storyboard)

    p_ed = sub.add_parser("edit-video", help="Assemble multi-angle 1080x1920 MP4 after STORYBOARD_APPROVAL")
    p_ed.add_argument("slug", help="Project slug")
    p_ed.add_argument("--width", type=int, default=1080)
    p_ed.add_argument("--height", type=int, default=1920)
    p_ed.add_argument("--fps", type=int, default=30)
    p_ed.add_argument("--force", action="store_true")
    p_ed.add_argument("--projects-root", default=None)
    p_ed.set_defaults(func=_cmd_edit_video)

    p_ing = sub.add_parser("ingest-folder", help="Ingest a local product folder (deskripsi.txt, images, videos)")
    p_ing.add_argument("folder_path", help="Path to local product folder")
    p_ing.add_argument("--slug", default=None)
    p_ing.add_argument("--url", default=None, help="Shopee affiliate product URL")
    p_ing.add_argument("--price", default=None, help="Display price (e.g. Rp129.000)")
    p_ing.add_argument("--language", default="id")
    p_ing.add_argument("--mode", default="auto", choices=["auto", "offline", "gemini"])
    p_ing.add_argument("--run-phase2", action="store_true")
    p_ing.add_argument("--force", action="store_true")
    p_ing.add_argument("--projects-root", default=None)
    p_ing.set_defaults(func=_cmd_ingest_folder)

    p_p7 = sub.add_parser("run-phase7", help="Run captions, burned-in render, social packaging, and QA")
    p_p7.add_argument("slug", help="Project slug")
    p_p7.add_argument("--width", type=int, default=1080)
    p_p7.add_argument("--height", type=int, default=1920)
    p_p7.add_argument("--fps", type=int, default=30)
    p_p7.add_argument("--projects-root", default=None)
    p_p7.set_defaults(func=_cmd_run_phase7)

    p_exp = sub.add_parser("finalize-export", help="Finalize EXPORT_READY package after FINAL_APPROVAL")
    p_exp.add_argument("slug", help="Project slug")
    p_exp.add_argument("--projects-root", default=None)
    p_exp.set_defaults(func=_cmd_finalize_export)

    p_status = sub.add_parser("status", help="Show workflow status for an existing project")
    p_status.add_argument("slug", help="Project slug")
    p_status.set_defaults(func=_cmd_status)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    load_studio_env()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
