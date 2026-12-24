"""Command-line interface for Shopee Affiliate AI Studio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from shopee_studio.agents.master_orchestrator import (
    MasterOrchestratorAgent,
    MasterOrchestratorInput,
)
from shopee_studio.agents.quality_assurance import QualityAssuranceAgent, QualityAssuranceInput
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.agents.voice_production import load_voice_profiles
from shopee_studio.audio.processor import analyze_audio_quality
from shopee_studio.audit.inspector import inspect_environment
from shopee_studio.env import load_studio_env
from shopee_studio.footage.analyzer import classify_camera_angles, detect_scenes, probe_video_clip
from shopee_studio.graph.builder import build_knowledge_graph
from shopee_studio.ingest.folder import load_product_folder
from shopee_studio.models.common import ApprovalStatus, MediaOrigin
from shopee_studio.models.footage import CameraAngleType, ShotSelectionItem, ShotSelectionPlan
from shopee_studio.models.product import ProductInput, ProductIntelligence
from shopee_studio.models.production import OnScreenCaptionTrack, SocialPackagingBundle
from shopee_studio.models.workflow import WorkflowStage
from shopee_studio.pipeline.phase2 import Phase2Pipeline
from shopee_studio.pipeline.phase3 import Phase3Pipeline
from shopee_studio.pipeline.phase4 import Phase4Pipeline
from shopee_studio.pipeline.phase5 import Phase5Pipeline
from shopee_studio.pipeline.phase7 import Phase7Pipeline
from shopee_studio.providers.media import (
    MediaGenerationRequest,
    MediaProviderOrchestrator,
    ProviderRegistry,
)
from shopee_studio.providers.voice import (
    ElevenLabsProvider,
    GeminiTTSProvider,
    OfflineDraftTTSProvider,
    VoiceStudioProvider,
)
from shopee_studio.routing.router import ModelRouter
from shopee_studio.skills.marketing import MarketingSkillsLoader
from shopee_studio.video.slideshow import render_hd_photo_slideshow
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine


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


def _cmd_render_slideshow(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else DEFAULT_PROJECTS_ROOT
    artifacts_dir = projects_root / args.slug / "artifacts"
    prod_in = ProductInput.model_validate_json(
        (artifacts_dir / "product_input.json").read_text(encoding="utf-8")
    )
    vo_wav = artifacts_dir / "audio" / "voiceover.wav"
    ass_path = None if args.no_captions else (artifacts_dir / "captions" / "captions.ass")
    out_mp4 = artifacts_dir / "render" / "final_slideshow_hd_1080x1920.mp4"

    photo_paths = [Path(p) for p in prod_in.photo_paths if Path(p).is_file()]
    manifest = render_hd_photo_slideshow(
        photo_paths=photo_paths,
        voiceover_wav=vo_wav,
        output_mp4=out_mp4,
        width=args.width,
        height=args.height,
        fps=args.fps,
        subtitle_ass_path=ass_path,
    )

    qa_payload = None
    intel_path = artifacts_dir / "product_intelligence.json"
    cap_path = artifacts_dir / "captions" / "on_screen_captions.json"
    social_path = artifacts_dir / "social" / "social_packaging.json"
    if intel_path.is_file() and cap_path.is_file() and social_path.is_file():
        intel = ProductIntelligence.model_validate_json(intel_path.read_text(encoding="utf-8"))
        caption_track = OnScreenCaptionTrack.model_validate_json(
            cap_path.read_text(encoding="utf-8")
        )
        social_bundle = SocialPackagingBundle.model_validate_json(
            social_path.read_text(encoding="utf-8")
        )
        per_dur = max(0.5, round(manifest.duration_sec / max(1, len(photo_paths)), 3))
        photo_plan = ShotSelectionPlan(
            shots=[
                ShotSelectionItem(
                    sequence_index=idx + 1,
                    scene_number=1,
                    clip_id=f"photo_{idx + 1:02d}",
                    source_start_sec=0.0,
                    source_end_sec=per_dur,
                    target_duration_sec=per_dur,
                    angle=CameraAngleType.UNKNOWN,
                    origin=MediaOrigin.AUTHENTIC_USER_FOOTAGE,
                    editing_technique="photo_slideshow_zoompan",
                    narration_excerpt=f"Authentic product photo: {p.name}",
                )
                for idx, p in enumerate(photo_paths)
            ],
            total_duration_sec=round(manifest.duration_sec, 3),
        )
        qa_out = QualityAssuranceAgent().run(
            QualityAssuranceInput(
                rendered_mp4_path=str(out_mp4),
                product_intelligence=intel,
                storyboard_plan=photo_plan,
                caption_track=caption_track,
                social_bundle=social_bundle,
                output_dir=str(artifacts_dir / "qa_slideshow"),
                expected_width=args.width,
                expected_height=args.height,
            )
        )
        qa_payload = {
            "quality_report_path": qa_out.quality_report_path,
            "export_ready": qa_out.report.export_ready,
            "critical_failures": qa_out.report.critical_failures,
            "warnings": qa_out.report.warnings,
            "video": qa_out.report.video.model_dump(mode="json"),
            "audio": qa_out.report.audio.model_dump(mode="json"),
        }

    print(
        json.dumps(
            {
                "project_slug": args.slug,
                "photos_used": len(photo_paths),
                "manifest": manifest.model_dump(mode="json"),
                "qa": qa_payload,
            },
            indent=2,
        )
    )
    return 0


def _cmd_providers(_args: argparse.Namespace) -> int:
    registry = ProviderRegistry()
    payload = []
    for p in registry.list_providers():
        health = p.check_health()
        payload.append(
            {
                "provider_id": p.capability.provider_id,
                "display_name": p.capability.display_name,
                "category": p.capability.category,
                "license": p.capability.license,
                "isolated_out_of_process": p.capability.isolated_out_of_process,
                "commercial_safe": p.capability.commercial_safe,
                "requires_spend_approval": p.capability.requires_spend_approval,
                "mcp_server": p.capability.mcp_server,
                "status": health.status.value,
                "ready": health.ready,
                "detail": health.detail,
            }
        )
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_plan_broll(args: argparse.Namespace) -> int:
    projects_root = Path(args.projects_root) if args.projects_root else DEFAULT_PROJECTS_ROOT
    project_dir = projects_root / args.slug
    output_dir = (project_dir / "artifacts" / "visual") if project_dir.is_dir() else None
    req = MediaGenerationRequest(
        project_slug=args.slug,
        prompt=args.prompt,
        modality=args.modality,
        duration_sec=args.duration,
        preferred_provider=args.provider,
        depicts_product=args.depicts_product,
        spend_approved=args.spend_approved,
        storyboard_approved=args.storyboard_approved,
    )
    record = MediaProviderOrchestrator().plan_generation(req, output_dir=output_dir)
    print(record.model_dump_json(indent=2))
    return 0


def _cmd_run_e2e(args: argparse.Namespace) -> int:
    result = MasterOrchestratorAgent().run(
        MasterOrchestratorInput(
            project_slug=args.slug,
            folder_path=args.folder,
            llm_mode=args.mode,
            voice_profile_id=args.voice_profile,
            voice_mode=args.voice_mode,
            width=args.width,
            height=args.height,
            fps=args.fps,
            render_slideshow=args.with_slideshow,
            force=args.force,
            projects_root=args.projects_root,
        )
    )
    print(result.model_dump_json(indent=2))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from shopee_studio.web.app import run_server

    projects_root = Path(args.projects_root) if args.projects_root else None
    products_root = Path(args.products_root) if args.products_root else None
    run_server(
        host=args.host,
        port=args.port,
        reload=args.reload,
        projects_root=projects_root,
        products_root=products_root,
    )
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

    p_ss = sub.add_parser(
        "render-slideshow",
        help="Render HD vertical photo-to-motion slideshow from authentic product photos",
    )
    p_ss.add_argument("slug", help="Project slug")
    p_ss.add_argument("--width", type=int, default=1080)
    p_ss.add_argument("--height", type=int, default=1920)
    p_ss.add_argument("--fps", type=int, default=30)
    p_ss.add_argument("--no-captions", action="store_true")
    p_ss.add_argument("--projects-root", default=None)
    p_ss.set_defaults(func=_cmd_render_slideshow)

    p_prov = sub.add_parser("providers", help="List all 14 providers with live health and capabilities")
    p_prov.set_defaults(func=_cmd_providers)

    p_broll = sub.add_parser(
        "plan-broll",
        help="Plan optional synthetic_ai_media B-roll generation with fallback and approval gates",
    )
    p_broll.add_argument("slug", help="Project slug")
    p_broll.add_argument("--prompt", required=True, help="Visual prompt for B-roll generation")
    p_broll.add_argument("--modality", default="video", choices=["video", "image"])
    p_broll.add_argument("--provider", default=None, help="Preferred provider ID")
    p_broll.add_argument("--duration", type=float, default=5.0)
    p_broll.add_argument("--depicts-product", action="store_true")
    p_broll.add_argument("--spend-approved", action="store_true")
    p_broll.add_argument("--storyboard-approved", action="store_true")
    p_broll.add_argument("--projects-root", default=None)
    p_broll.set_defaults(func=_cmd_plan_broll)

    p_e2e = sub.add_parser(
        "run-e2e",
        help="Run resumable MasterOrchestratorAgent across phases, pausing at human approval gates",
    )
    p_e2e.add_argument("slug", help="Project slug")
    p_e2e.add_argument("--folder", default=None, help="Product folder path for initial ingestion")
    p_e2e.add_argument("--mode", default="auto", choices=["auto", "offline", "gemini"])
    p_e2e.add_argument("--voice-profile", default="id_warm_narrator")
    p_e2e.add_argument(
        "--voice-mode",
        default="auto",
        choices=["auto", "gemini", "elevenlabs", "voicestudio", "offline_draft"],
    )
    p_e2e.add_argument("--width", type=int, default=1080)
    p_e2e.add_argument("--height", type=int, default=1920)
    p_e2e.add_argument("--fps", type=int, default=30)
    p_e2e.add_argument("--with-slideshow", action="store_true")
    p_e2e.add_argument("--force", action="store_true")
    p_e2e.add_argument("--projects-root", default=None)
    p_e2e.set_defaults(func=_cmd_run_e2e)

    p_serve = sub.add_parser("serve", help="Start the local Web Studio on http://localhost:3100")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=3100)
    p_serve.add_argument("--reload", action="store_true")
    p_serve.add_argument("--projects-root", default=None)
    p_serve.add_argument("--products-root", default=None)
    p_serve.set_defaults(func=_cmd_serve)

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
