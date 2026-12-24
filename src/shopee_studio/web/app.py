"""FastAPI backend for Shopee Affiliate AI Studio Web UI (localhost:3100)."""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from urllib.parse import quote

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from shopee_studio.agents.master_orchestrator import (
    MasterOrchestratorAgent,
    MasterOrchestratorInput,
)
from shopee_studio.agents.quality_assurance import QualityAssuranceAgent, QualityAssuranceInput
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.env import load_studio_env
from shopee_studio.ingest.folder import load_product_folder
from shopee_studio.models.common import ApprovalStatus, MediaOrigin
from shopee_studio.models.footage import CameraAngleType, ShotSelectionItem, ShotSelectionPlan
from shopee_studio.models.product import ProductInput, ProductIntelligence
from shopee_studio.models.production import OnScreenCaptionTrack, SocialPackagingBundle
from shopee_studio.models.workflow import WORKFLOW_ORDER, WorkflowStage
from shopee_studio.pipeline.phase2 import Phase2Pipeline
from shopee_studio.pipeline.phase7 import Phase7Pipeline
from shopee_studio.providers.media import (
    MediaGenerationRequest,
    MediaProviderOrchestrator,
    ProviderRegistry,
    verify_provider_live,
)
from shopee_studio.routing.router import ModelRouter
from shopee_studio.skills.marketing import MarketingSkillsLoader
from shopee_studio.video.slideshow import render_hd_photo_slideshow
from shopee_studio.workflow.engine import DEFAULT_PROJECTS_ROOT, ProductionWorkflowEngine

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PRODUCTS_ROOT = REPO_ROOT / "products"
STATIC_DIR = Path(__file__).resolve().parent / "static"
DEPENDENCY_MAP_PATH = REPO_ROOT / "docs" / "graph" / "DEPENDENCY_MAP.json"

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
_ALLOWED_UPLOAD_EXTS = _IMAGE_EXTS | _VIDEO_EXTS


def _validate_slug(slug: str) -> str:
    cleaned = (slug or "").strip().lower()
    if not _SLUG_RE.match(cleaned):
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid project slug. Use 1-64 lowercase letters, digits, "
                "hyphens, or underscores (must start with a letter or digit)."
            ),
        )
    return cleaned


def _sanitize_filename(name: str) -> str:
    base = Path(name or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "asset"


def _read_json_if_exists(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _media_url(slug: str, rel_path: str) -> str:
    encoded = "/".join(quote(part, safe="") for part in rel_path.replace("\\", "/").split("/"))
    return f"/api/projects/{slug}/media/{encoded}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class FromFolderBody(BaseModel):
    folder_name: str
    slug: Optional[str] = None
    shopee_url: Optional[str] = None
    price_display: Optional[str] = None
    language: str = "id"
    llm_mode: Literal["auto", "offline", "gemini"] = "auto"
    run_phase2: bool = True


class ApprovalBody(BaseModel):
    stage: Literal["SCRIPT_APPROVAL", "STORYBOARD_APPROVAL", "FINAL_APPROVAL"]
    decision: Literal["approved", "rejected", "revision_requested"]
    reviewer: str = "human_operator"
    comment: str = ""


class RunE2EBody(BaseModel):
    llm_mode: Literal["auto", "offline", "gemini"] = "auto"
    voice_profile_id: str = "id_warm_narrator"
    voice_mode: Literal["auto", "gemini", "elevenlabs", "voicestudio", "offline_draft"] = "auto"
    width: int = Field(default=1080, ge=240, le=2160)
    height: int = Field(default=1920, ge=240, le=3840)
    fps: int = Field(default=30, ge=15, le=60)
    render_slideshow: bool = True
    force: bool = False


class SlideshowBody(BaseModel):
    width: int = Field(default=1080, ge=240, le=2160)
    height: int = Field(default=1920, ge=240, le=3840)
    fps: int = Field(default=30, ge=15, le=60)
    no_captions: bool = False


class PlanBrollBody(BaseModel):
    prompt: str
    modality: Literal["video", "image"] = "video"
    preferred_provider: Optional[str] = None
    duration_sec: float = Field(default=5.0, gt=0, le=30)
    depicts_product: bool = False
    spend_approved: bool = False
    storyboard_approved: bool = False


def create_app(
    projects_root: Optional[Path] = None,
    products_root: Optional[Path] = None,
) -> FastAPI:
    """Create the FastAPI application wired directly to Shopee Affiliate AI Studio."""
    load_studio_env()

    proj_root = Path(projects_root) if projects_root else DEFAULT_PROJECTS_ROOT
    prod_root = Path(products_root) if products_root else DEFAULT_PRODUCTS_ROOT

    app = FastAPI(
        title="Shopee Affiliate AI Studio",
        version="1.0.0",
        description="Local web studio for autonomous multi-agent Shopee Affiliate video production.",
    )

    jobs: Dict[str, Dict[str, Any]] = {}
    jobs_lock = threading.Lock()
    executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="studio-job")

    def _start_job(slug: str, action: str, fn) -> Dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        record: Dict[str, Any] = {
            "job_id": job_id,
            "slug": slug,
            "action": action,
            "status": "queued",
            "created_at": _now_iso(),
            "finished_at": None,
            "result": None,
            "error": None,
        }
        with jobs_lock:
            jobs[job_id] = record

        def _runner() -> None:
            with jobs_lock:
                jobs[job_id]["status"] = "running"
            try:
                res = fn()
                with jobs_lock:
                    jobs[job_id]["status"] = "completed"
                    jobs[job_id]["result"] = res
                    jobs[job_id]["finished_at"] = _now_iso()
            except Exception as exc:  # noqa: BLE001
                with jobs_lock:
                    jobs[job_id]["status"] = "failed"
                    jobs[job_id]["error"] = f"{type(exc).__name__}: {exc}"
                    jobs[job_id]["finished_at"] = _now_iso()

        executor.submit(_runner)
        return dict(record)

    def _list_product_folders() -> List[Dict[str, Any]]:
        if not prod_root.is_dir():
            return []
        items: List[Dict[str, Any]] = []
        for entry in sorted(prod_root.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            photos = sum(1 for f in entry.iterdir() if f.is_file() and f.suffix.lower() in _IMAGE_EXTS)
            videos = sum(1 for f in entry.iterdir() if f.is_file() and f.suffix.lower() in _VIDEO_EXTS)
            items.append(
                {
                    "name": entry.name,
                    "folder_path": str(entry),
                    "photo_count": photos,
                    "video_count": videos,
                    "has_deskripsi": (entry / "deskripsi.txt").is_file(),
                }
            )
        return items

    def _list_projects() -> List[Dict[str, Any]]:
        if not proj_root.is_dir():
            return []
        items: List[Dict[str, Any]] = []
        for entry in sorted(proj_root.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            state = _read_json_if_exists(entry / "state" / "workflow_state.json")
            if not isinstance(state, dict):
                continue
            art = entry / "artifacts"
            items.append(
                {
                    "slug": state.get("project_slug", entry.name),
                    "product_title": state.get("product_title", entry.name),
                    "shopee_url": state.get("shopee_url"),
                    "current_stage": state.get("current_stage", "INPUT_RECEIVED"),
                    "approvals": state.get("approvals", {}),
                    "has_final_mp4": (art / "render" / "final_video_1080x1920.mp4").is_file(),
                    "has_slideshow_mp4": (
                        art / "render" / "final_slideshow_hd_1080x1920.mp4"
                    ).is_file(),
                    "has_voiceover": (art / "audio" / "voiceover.wav").is_file(),
                    "updated_at": state.get("updated_at"),
                }
            )
        return items

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=500, detail="Static index.html missing.")
        return FileResponse(index_path)

    @app.get("/api/health")
    def api_health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "service": "shopee-affiliate-ai-studio",
            "port": 3100,
            "ffmpeg_ready": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")),
            "python_version": sys.version.split()[0],
        }

    @app.get("/api/overview")
    def api_overview() -> Dict[str, Any]:
        agents = AgentRegistry().list_agents()
        providers = ProviderRegistry().list_providers()
        skills = MarketingSkillsLoader().list_skills()
        dep_map = _read_json_if_exists(DEPENDENCY_MAP_PATH)
        graph_summary = dep_map.get("summary") if isinstance(dep_map, dict) else None
        return {
            "counts": {
                "agents": len(agents),
                "providers": len(providers),
                "workflow_stages": len(WORKFLOW_ORDER),
                "marketing_skills": len(skills),
                "verified_providers": sum(
                    1 for p in providers if p.check_health().status.value == "Installed and verified"
                ),
            },
            "graph_summary": graph_summary,
            "projects": _list_projects(),
            "product_folders": _list_product_folders(),
        }

    @app.get("/api/agents")
    def api_agents() -> List[Dict[str, Any]]:
        return [a.model_dump(mode="json") for a in AgentRegistry().list_agents()]

    @app.get("/api/providers")
    def api_providers() -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in ProviderRegistry().list_providers():
            h = p.check_health()
            out.append(
                {
                    "provider_id": p.capability.provider_id,
                    "display_name": p.capability.display_name,
                    "category": p.capability.category,
                    "license": p.capability.license,
                    "isolated_out_of_process": p.capability.isolated_out_of_process,
                    "commercial_safe": p.capability.commercial_safe,
                    "requires_spend_approval": p.capability.requires_spend_approval,
                    "mcp_server": p.capability.mcp_server,
                    "status": h.status.value,
                    "ready": h.ready,
                    "detail": h.detail,
                }
            )
        return out

    @app.post("/api/providers/{provider_id}/verify")
    def api_verify_provider(provider_id: str) -> Dict[str, Any]:
        try:
            return verify_provider_live(provider_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/models/route")
    def api_route_model(
        task_profile: str = Query(..., description="Task profile from config/models.json"),
        preferred: Optional[str] = Query(None, description="Optional candidate model name"),
    ) -> Dict[str, Any]:
        try:
            decision = ModelRouter().route(task_profile, preferred_model=preferred or None)
        except KeyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return decision.model_dump(mode="json")

    @app.get("/api/product-folders")
    def api_product_folders() -> List[Dict[str, Any]]:
        return _list_product_folders()

    @app.get("/api/projects")
    def api_projects() -> List[Dict[str, Any]]:
        return _list_projects()

    @app.get("/api/projects/{slug}")
    def api_project_detail(slug: str) -> Dict[str, Any]:
        safe_slug = _validate_slug(slug)
        project_dir = proj_root / safe_slug
        state = _read_json_if_exists(project_dir / "state" / "workflow_state.json")
        if state is None:
            raise HTTPException(status_code=404, detail=f"Project '{safe_slug}' not found.")

        art = project_dir / "artifacts"
        scripts = sorted(art.glob("video_script_v*.json")) if art.is_dir() else []
        video_script = _read_json_if_exists(scripts[-1]) if scripts else None

        media_urls: Dict[str, Any] = {
            "final_slideshow_hd_mp4": None,
            "final_mp4": None,
            "voiceover_wav": None,
            "captions_ass": None,
            "contact_sheet": None,
            "preview_frames": [],
            "photos": [],
        }

        ss_file = art / "render" / "final_slideshow_hd_1080x1920.mp4"
        if ss_file.is_file():
            media_urls["final_slideshow_hd_mp4"] = _media_url(
                safe_slug, "render/final_slideshow_hd_1080x1920.mp4"
            )
        final_file = art / "render" / "final_video_1080x1920.mp4"
        if final_file.is_file():
            media_urls["final_mp4"] = _media_url(safe_slug, "render/final_video_1080x1920.mp4")
        vo_file = art / "audio" / "voiceover.wav"
        if vo_file.is_file():
            media_urls["voiceover_wav"] = _media_url(safe_slug, "audio/voiceover.wav")
        ass_file = art / "captions" / "captions.ass"
        if ass_file.is_file():
            media_urls["captions_ass"] = _media_url(safe_slug, "captions/captions.ass")
        cs_file = art / "footage" / "CONTACT_SHEET.JPG"
        if cs_file.is_file():
            media_urls["contact_sheet"] = _media_url(safe_slug, "footage/CONTACT_SHEET.JPG")

        render_dir = art / "render"
        if render_dir.is_dir():
            for img in sorted(render_dir.glob("*.jpg"), key=lambda p: p.name.lower()):
                media_urls["preview_frames"].append(
                    {
                        "name": img.name,
                        "url": _media_url(safe_slug, f"render/{img.name}"),
                    }
                )

        prod_dir = prod_root / safe_slug
        if prod_dir.is_dir():
            for img in sorted(prod_dir.iterdir(), key=lambda p: p.name.lower()):
                if img.is_file() and img.suffix.lower() in _IMAGE_EXTS:
                    media_urls["photos"].append(
                        {
                            "name": img.name,
                            "url": _media_url(safe_slug, f"source/{img.name}"),
                        }
                    )

        return {
            "slug": safe_slug,
            "state": state,
            "workflow_order": [s.value for s in WORKFLOW_ORDER],
            "product_input": _read_json_if_exists(art / "product_input.json"),
            "product_intelligence": _read_json_if_exists(art / "product_intelligence.json"),
            "marketing_strategy": _read_json_if_exists(art / "marketing_strategy.json"),
            "creative_brief": _read_json_if_exists(art / "creative_brief.json"),
            "video_script": video_script,
            "voiceover_metadata": _read_json_if_exists(art / "audio" / "voiceover_metadata.json"),
            "audio_quality_report": _read_json_if_exists(art / "audio" / "audio_quality_report.json"),
            "shot_selection": _read_json_if_exists(art / "footage" / "SHOT_SELECTION.JSON"),
            "storyboard_manifest": _read_json_if_exists(art / "visual" / "storyboard_manifest.json"),
            "generation_metadata": _read_json_if_exists(art / "visual" / "generation_metadata.json"),
            "on_screen_captions": _read_json_if_exists(art / "captions" / "on_screen_captions.json"),
            "social_packaging": _read_json_if_exists(art / "social" / "social_packaging.json"),
            "quality_report": _read_json_if_exists(art / "qa" / "quality_report.json"),
            "slideshow_quality_report": _read_json_if_exists(
                art / "qa_slideshow" / "quality_report.json"
            ),
            "export_manifest": _read_json_if_exists(
                art / "exports" / "production_package_manifest.json"
            ),
            "media_urls": media_urls,
        }

    @app.post("/api/projects/from-folder")
    def api_from_folder(body: FromFolderBody) -> Dict[str, Any]:
        safe_folder = Path(body.folder_name).name
        if safe_folder != body.folder_name or safe_folder in {"", ".", ".."}:
            raise HTTPException(status_code=400, detail="Invalid folder_name.")
        folder = (prod_root / safe_folder).resolve()
        if not folder.is_relative_to(prod_root.resolve()) or not folder.is_dir():
            raise HTTPException(status_code=404, detail=f"Product folder '{safe_folder}' not found.")

        safe_slug = _validate_slug(body.slug or safe_folder)
        product = load_product_folder(
            folder,
            slug=safe_slug,
            shopee_url=body.shopee_url or None,
            price_display=body.price_display or None,
            language=body.language,
        )
        phase2_out = None
        if body.run_phase2:
            phase2_out = Phase2Pipeline(projects_root=proj_root).run(
                product, requested_mode=body.llm_mode
            ).model_dump(mode="json")

        return {
            "project_slug": safe_slug,
            "folder_path": str(folder),
            "product_input": product.model_dump(mode="json"),
            "phase2_result": phase2_out,
        }

    @app.post("/api/projects/upload")
    async def api_upload_project(
        slug: str = Form(...),
        product_title: str = Form(...),
        shopee_url: str = Form(""),
        price_display: str = Form(""),
        description: str = Form(""),
        specifications: str = Form(""),
        offers: str = Form(""),
        language: str = Form("id"),
        llm_mode: str = Form("auto"),
        run_phase2: bool = Form(True),
        files: List[UploadFile] = File(default=[]),
    ) -> Dict[str, Any]:
        safe_slug = _validate_slug(slug)
        if llm_mode not in {"auto", "offline", "gemini"}:
            raise HTTPException(status_code=400, detail="Invalid llm_mode.")
        title_clean = product_title.strip()
        if not title_clean:
            raise HTTPException(status_code=400, detail="product_title is required.")

        target_dir = (prod_root / safe_slug).resolve()
        if not target_dir.is_relative_to(prod_root.resolve()):
            raise HTTPException(status_code=400, detail="Invalid destination path.")
        target_dir.mkdir(parents=True, exist_ok=True)

        # Save uploaded photos and videos safely
        saved_files: List[str] = []
        for idx, upload in enumerate(files, start=1):
            orig_name = _sanitize_filename(upload.filename or f"asset_{idx}")
            ext = Path(orig_name).suffix.lower()
            if ext not in _ALLOWED_UPLOAD_EXTS:
                continue
            dest = target_dir / orig_name
            if dest.exists():
                dest = target_dir / f"{dest.stem}_{idx}{ext}"
            content = await upload.read()
            dest.write_bytes(content)
            saved_files.append(dest.name)

        # Build deskripsi.txt in the same format load_product_folder parses natively
        desc_lines: List[str] = []
        if shopee_url.strip():
            desc_lines.append(f"link:{shopee_url.strip()}")
        desc_lines.append(title_clean)
        if description.strip():
            desc_lines.append(description.strip())
        if specifications.strip():
            desc_lines.append("Spesifikasi Produk")
            for raw_line in specifications.splitlines():
                ln = raw_line.strip()
                if not ln:
                    continue
                if ":" in ln:
                    k, v = ln.split(":", 1)
                    desc_lines.append(k.strip())
                    desc_lines.append(v.strip())
                else:
                    desc_lines.append(ln)
        if offers.strip():
            for raw_line in offers.splitlines():
                ln = raw_line.strip()
                if ln:
                    desc_lines.append(ln)
        (target_dir / "deskripsi.txt").write_text("\n".join(desc_lines) + "\n", encoding="utf-8")

        product = load_product_folder(
            target_dir,
            slug=safe_slug,
            shopee_url=shopee_url.strip() or None,
            price_display=price_display.strip() or None,
            language=language.strip() or "id",
        )
        phase2_out = None
        if run_phase2:
            phase2_out = Phase2Pipeline(projects_root=proj_root).run(
                product, requested_mode=llm_mode
            ).model_dump(mode="json")

        return {
            "project_slug": safe_slug,
            "folder_path": str(target_dir),
            "saved_files": saved_files,
            "phase2_result": phase2_out,
        }

    @app.post("/api/projects/{slug}/approve")
    def api_approve(slug: str, body: ApprovalBody) -> Dict[str, Any]:
        safe_slug = _validate_slug(slug)
        try:
            record = Phase2Pipeline(projects_root=proj_root).decide_approval(
                safe_slug,
                WorkflowStage(body.stage),
                ApprovalStatus(body.decision),
                reviewer=body.reviewer,
                comment=body.comment,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return record.model_dump(mode="json")

    @app.post("/api/projects/{slug}/run-e2e")
    def api_run_e2e(slug: str, body: RunE2EBody) -> Dict[str, Any]:
        safe_slug = _validate_slug(slug)
        if not (proj_root / safe_slug / "state" / "workflow_state.json").is_file():
            raise HTTPException(status_code=404, detail=f"Project '{safe_slug}' not found.")

        def _task() -> Dict[str, Any]:
            res = MasterOrchestratorAgent().run(
                MasterOrchestratorInput(
                    project_slug=safe_slug,
                    llm_mode=body.llm_mode,
                    voice_profile_id=body.voice_profile_id,
                    voice_mode=body.voice_mode,
                    width=body.width,
                    height=body.height,
                    fps=body.fps,
                    render_slideshow=body.render_slideshow,
                    force=body.force,
                    projects_root=str(proj_root),
                )
            )
            return res.model_dump(mode="json")

        return _start_job(safe_slug, "run-e2e", _task)

    @app.post("/api/projects/{slug}/render-slideshow")
    def api_render_slideshow(slug: str, body: SlideshowBody) -> Dict[str, Any]:
        safe_slug = _validate_slug(slug)
        art = proj_root / safe_slug / "artifacts"
        if not (art / "product_input.json").is_file():
            raise HTTPException(status_code=404, detail=f"Project '{safe_slug}' missing product_input.json.")
        if not (art / "audio" / "voiceover.wav").is_file():
            raise HTTPException(status_code=400, detail="voiceover.wav not generated yet.")

        def _task() -> Dict[str, Any]:
            prod_in = ProductInput.model_validate_json(
                (art / "product_input.json").read_text(encoding="utf-8")
            )
            photos = [Path(p) for p in prod_in.photo_paths if Path(p).is_file()]
            if not photos:
                raise RuntimeError("No authentic product photos found for slideshow.")
            ass_path = None if body.no_captions else (art / "captions" / "captions.ass")
            out_mp4 = art / "render" / "final_slideshow_hd_1080x1920.mp4"
            manifest = render_hd_photo_slideshow(
                photo_paths=photos,
                voiceover_wav=art / "audio" / "voiceover.wav",
                output_mp4=out_mp4,
                width=body.width,
                height=body.height,
                fps=body.fps,
                subtitle_ass_path=ass_path,
            )

            qa_info = None
            intel_p = art / "product_intelligence.json"
            cap_p = art / "captions" / "on_screen_captions.json"
            soc_p = art / "social" / "social_packaging.json"
            if intel_p.is_file() and cap_p.is_file() and soc_p.is_file():
                per_dur = max(0.5, round(manifest.duration_sec / len(photos), 3))
                plan = ShotSelectionPlan(
                    shots=[
                        ShotSelectionItem(
                            sequence_index=i + 1,
                            scene_number=1,
                            clip_id=f"photo_{i + 1:02d}",
                            source_start_sec=0.0,
                            source_end_sec=per_dur,
                            target_duration_sec=per_dur,
                            angle=CameraAngleType.UNKNOWN,
                            origin=MediaOrigin.AUTHENTIC_USER_FOOTAGE,
                            editing_technique="photo_slideshow_zoompan",
                            narration_excerpt=f"Authentic product photo: {p.name}",
                        )
                        for i, p in enumerate(photos)
                    ],
                    total_duration_sec=round(manifest.duration_sec, 3),
                )
                qa_out = QualityAssuranceAgent().run(
                    QualityAssuranceInput(
                        rendered_mp4_path=str(out_mp4),
                        product_intelligence=ProductIntelligence.model_validate_json(
                            intel_p.read_text(encoding="utf-8")
                        ),
                        storyboard_plan=plan,
                        caption_track=OnScreenCaptionTrack.model_validate_json(
                            cap_p.read_text(encoding="utf-8")
                        ),
                        social_bundle=SocialPackagingBundle.model_validate_json(
                            soc_p.read_text(encoding="utf-8")
                        ),
                        output_dir=str(art / "qa_slideshow"),
                        expected_width=body.width,
                        expected_height=body.height,
                    )
                )
                qa_info = qa_out.report.model_dump(mode="json")

            engine = ProductionWorkflowEngine(proj_root)
            state = engine.load_state(safe_slug)
            if state.current_stage == WorkflowStage.EXPORT_READY:
                Phase7Pipeline(projects_root=proj_root).finalize_export(safe_slug)

            return {"manifest": manifest.model_dump(mode="json"), "qa": qa_info}

        return _start_job(safe_slug, "render-slideshow", _task)

    @app.post("/api/projects/{slug}/plan-broll")
    def api_plan_broll(slug: str, body: PlanBrollBody) -> Dict[str, Any]:
        safe_slug = _validate_slug(slug)
        project_dir = proj_root / safe_slug
        output_dir = (project_dir / "artifacts" / "visual") if project_dir.is_dir() else None
        req = MediaGenerationRequest(
            project_slug=safe_slug,
            prompt=body.prompt,
            modality=body.modality,
            duration_sec=body.duration_sec,
            preferred_provider=body.preferred_provider or None,
            depicts_product=body.depicts_product,
            spend_approved=body.spend_approved,
            storyboard_approved=body.storyboard_approved,
        )
        record = MediaProviderOrchestrator().plan_generation(req, output_dir=output_dir)
        return record.model_dump(mode="json")

    @app.get("/api/jobs/{job_id}")
    def api_job_status(job_id: str) -> Dict[str, Any]:
        with jobs_lock:
            rec = jobs.get(job_id)
            if not rec:
                raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
            return dict(rec)

    @app.get("/api/projects/{slug}/media/{rel_path:path}")
    def api_serve_media(slug: str, rel_path: str) -> FileResponse:
        safe_slug = _validate_slug(slug)
        if "\x00" in rel_path or "\\" in rel_path:
            raise HTTPException(status_code=400, detail="Invalid media path.")
        parts = rel_path.split("/")
        if any(p in {"", ".", ".."} for p in parts):
            raise HTTPException(status_code=400, detail="Invalid media path.")

        if parts[0] == "source":
            if len(parts) < 2:
                raise HTTPException(status_code=400, detail="Invalid source media path.")
            base_dir = (prod_root / safe_slug).resolve()
            sub_rel = "/".join(parts[1:])
        else:
            base_dir = (proj_root / safe_slug / "artifacts").resolve()
            sub_rel = "/".join(parts)

        target = (base_dir / sub_rel).resolve()
        if not target.is_relative_to(base_dir):
            raise HTTPException(status_code=403, detail="Access denied.")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Media file not found.")

        media_type, _ = mimetypes.guess_type(str(target))
        if target.suffix.lower() == ".ass":
            media_type = "text/plain; charset=utf-8"
        return FileResponse(target, media_type=media_type or "application/octet-stream")

    return app


def run_server(
    host: str = "127.0.0.1",
    port: int = 3100,
    reload: bool = False,
    projects_root: Optional[Path] = None,
    products_root: Optional[Path] = None,
) -> None:
    """Start the local Uvicorn HTTP server."""
    if reload:
        uvicorn.run(
            "shopee_studio.web.app:create_app",
            factory=True,
            host=host,
            port=port,
            reload=True,
        )
        return
    app = create_app(projects_root=projects_root, products_root=products_root)
    uvicorn.run(app, host=host, port=port, log_level="info")
