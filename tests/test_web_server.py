"""Unit & integration tests for Shopee Affiliate AI Studio Web App (FastAPI)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from shopee_studio.web import create_app


def _make_jpeg(ffmpeg: str, path: Path) -> bytes:
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x2E86AB:s=400x400:d=1",
            "-frames:v",
            "1",
            str(path),
        ],
        capture_output=True,
        check=True,
    )
    return path.read_bytes()


class TestWebStudioServer(unittest.TestCase):
    def test_web_studio_routes_upload_approval_and_security(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            proj_root = tmp_dir / "projects"
            prod_root = tmp_dir / "products"
            proj_root.mkdir()
            prod_root.mkdir()

            jpeg_bytes = _make_jpeg(ffmpeg, tmp_dir / "sample.jpg")
            app = create_app(projects_root=proj_root, products_root=prod_root)
            client = TestClient(app)

            # 1. Index HTML
            r_index = client.get("/")
            self.assertEqual(r_index.status_code, 200)
            self.assertIn("Shopee Affiliate AI Studio", r_index.text)

            # 2. Health, overview, agents, providers, router
            r_health = client.get("/api/health")
            self.assertEqual(r_health.status_code, 200)
            self.assertEqual(r_health.json()["status"], "ok")
            self.assertEqual(r_health.json()["port"], 3100)

            r_ov = client.get("/api/overview")
            self.assertEqual(r_ov.status_code, 200)
            self.assertEqual(r_ov.json()["counts"]["agents"], 12)
            self.assertEqual(r_ov.json()["counts"]["providers"], 14)

            self.assertEqual(len(client.get("/api/agents").json()), 12)
            self.assertEqual(len(client.get("/api/providers").json()), 14)

            r_route = client.get(
                "/api/models/route",
                params={"task_profile": "video_generation", "preferred": "Gemini Omni 2.1 Flash"},
            )
            self.assertEqual(r_route.status_code, 200)
            self.assertTrue(r_route.json()["substituted"])
            self.assertEqual(r_route.json()["resolved_model"], "gemini-omni-1.2-flash")

            # 3. Multipart upload creates project and pauses at SCRIPT_APPROVAL
            r_up = client.post(
                "/api/projects/upload",
                data={
                    "slug": "web-demo",
                    "product_title": "Tumbler Travel Stainless 500ml",
                    "shopee_url": "https://s.shopee.co.id/webdemo",
                    "price_display": "Rp95.000",
                    "description": "Tumbler tahan panas dan dingin untuk aktivitas harian.",
                    "specifications": "Bahan: Stainless steel 304\nKapasitas: 500 ml",
                    "offers": "",
                    "language": "id",
                    "llm_mode": "offline",
                    "run_phase2": "true",
                },
                files=[("files", ("front.jpg", jpeg_bytes, "image/jpeg"))],
            )
            self.assertEqual(r_up.status_code, 200)
            up_data = r_up.json()
            self.assertEqual(up_data["project_slug"], "web-demo")
            self.assertIn("front.jpg", up_data["saved_files"])
            self.assertEqual(up_data["phase2_result"]["current_stage"], "SCRIPT_APPROVAL")

            # 4. Project detail & safe media serving
            r_det = client.get("/api/projects/web-demo")
            self.assertEqual(r_det.status_code, 200)
            det = r_det.json()
            self.assertEqual(det["state"]["current_stage"], "SCRIPT_APPROVAL")
            self.assertEqual(len(det["media_urls"]["photos"]), 1)

            photo_url = det["media_urls"]["photos"][0]["url"]
            r_img = client.get(photo_url)
            self.assertEqual(r_img.status_code, 200)
            self.assertTrue(r_img.headers["content-type"].startswith("image/jpeg"))

            # 5. Approve SCRIPT_APPROVAL
            r_app = client.post(
                "/api/projects/web-demo/approve",
                json={"stage": "SCRIPT_APPROVAL", "decision": "approved"},
            )
            self.assertEqual(r_app.status_code, 200)
            self.assertEqual(r_app.json()["status"], "approved")

            # 6. Plan B-roll enforces spend approval gate
            r_blocked = client.post(
                "/api/projects/web-demo/plan-broll",
                json={"prompt": "Misty outdoor B-roll", "spend_approved": False},
            )
            self.assertEqual(r_blocked.status_code, 200)
            self.assertEqual(r_blocked.json()["status"], "blocked_approval")

            r_ok = client.post(
                "/api/projects/web-demo/plan-broll",
                json={
                    "prompt": "Misty outdoor B-roll",
                    "preferred_provider": "invideo",
                    "spend_approved": True,
                },
            )
            self.assertEqual(r_ok.status_code, 200)
            self.assertEqual(r_ok.json()["status"], "planned_mcp")
            self.assertEqual(r_ok.json()["provider_id"], "dreamina")

            # 7. Live provider verification endpoints
            r_vff = client.post("/api/providers/ffmpeg/verify")
            self.assertEqual(r_vff.status_code, 200)
            self.assertTrue(r_vff.json()["verified_live"])

            r_vhf = client.post("/api/providers/hyperframes/verify")
            self.assertEqual(r_vhf.status_code, 200)
            self.assertIn("probe_summary", r_vhf.json())

            r_vvs = client.post("/api/providers/voicestudio/verify")
            self.assertEqual(r_vvs.status_code, 200)
            self.assertIn("probe_summary", r_vvs.json())

            # 8. Path traversal must NEVER leak files outside artifacts/products
            for bad_path in (
                "/api/projects/web-demo/media/../../.env",
                "/api/projects/web-demo/media/%2e%2e/%2e%2e/.env",
                "/api/projects/web-demo/media/source/../../.env",
            ):
                r_bad = client.get(bad_path)
                self.assertIn(r_bad.status_code, (400, 403, 404), bad_path)


if __name__ == "__main__":
    unittest.main()
