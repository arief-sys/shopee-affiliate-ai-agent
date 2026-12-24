"""Unit tests for Phase 6 AI media provider orchestration, fallback, and approval gates."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.cli import main as cli_main
from shopee_studio.models.common import IntegrationStatus, MediaOrigin
from shopee_studio.providers import (
    MediaGenerationRequest,
    MediaProviderOrchestrator,
    ProviderRegistry,
)


class TestPhase6MediaOrchestration(unittest.TestCase):
    def test_registry_live_status_alignment(self) -> None:
        registry = ProviderRegistry()

        for pid in ("dreamina", "kling_ai", "elevenlabs"):
            health = registry.get(pid).check_health()
            self.assertEqual(health.status, IntegrationStatus.INSTALLED_AND_VERIFIED, pid)

        self.assertEqual(
            registry.get("flexclip").check_health().status,
            IntegrationStatus.INSTALLED_NOT_VERIFIED,
        )
        self.assertFalse(registry.get("flexclip").check_health().ready)

        for pid in ("invideo", "heygen", "wan"):
            health = registry.get(pid).check_health()
            self.assertEqual(health.status, IntegrationStatus.AVAILABLE_NOT_INSTALLED, pid)
            self.assertFalse(health.ready, pid)

    def test_spend_approval_gate_blocks_paid_generation(self) -> None:
        orch = MediaProviderOrchestrator()
        req = MediaGenerationRequest(
            project_slug="demo",
            prompt="Subtle rain droplets on dark outdoor jacket fabric, B-roll",
            modality="video",
            spend_approved=False,
        )
        rec = orch.plan_generation(req)
        self.assertEqual(rec.status, "blocked_approval")
        self.assertEqual(rec.provider_id, "dreamina")
        self.assertEqual(rec.media_origin, MediaOrigin.SYNTHETIC_AI_MEDIA)
        self.assertTrue(rec.synthetic_disclosure)
        self.assertIn("Spend approval", rec.fallback_reason or "")

    def test_storyboard_approval_gate_blocks_synthetic_product_depiction(self) -> None:
        orch = MediaProviderOrchestrator()
        req = MediaGenerationRequest(
            project_slug="demo",
            prompt="360 orbit of the vest on a mannequin",
            modality="video",
            depicts_product=True,
            spend_approved=True,
            storyboard_approved=False,
        )
        rec = orch.plan_generation(req)
        self.assertEqual(rec.status, "blocked_approval")
        self.assertEqual(rec.media_origin, MediaOrigin.SYNTHETIC_AI_MEDIA)
        self.assertIn("STORYBOARD_APPROVAL", rec.fallback_reason or "")

    def test_fallback_from_unavailable_provider_and_metadata_persistence(self) -> None:
        orch = MediaProviderOrchestrator()
        req = MediaGenerationRequest(
            project_slug="demo-fallback",
            prompt="Atmospheric misty pine trail background B-roll",
            modality="video",
            preferred_provider="invideo",
            spend_approved=True,
            depicts_product=False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "visual"
            rec = orch.plan_generation(req, output_dir=out_dir)
            self.assertEqual(rec.status, "planned_mcp")
            self.assertEqual(rec.provider_id, "dreamina")
            self.assertEqual(rec.fallback_chain_tried, ["invideo", "dreamina"])
            self.assertIn("invideo", rec.fallback_reason or "")
            self.assertEqual(rec.media_origin, MediaOrigin.SYNTHETIC_AI_MEDIA)
            self.assertTrue(rec.synthetic_disclosure)
            self.assertEqual(rec.mcp_server, "dreamina_dreamina")

            meta_file = out_dir / "generation_metadata.json"
            self.assertTrue(meta_file.is_file())
            saved = json.loads(meta_file.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["provider_id"], "dreamina")

    def test_cli_providers_and_plan_broll(self) -> None:
        buf1 = io.StringIO()
        with redirect_stdout(buf1):
            self.assertEqual(cli_main(["providers"]), 0)
        providers = json.loads(buf1.getvalue())
        self.assertEqual(len(providers), 14)
        ids = {p["provider_id"] for p in providers}
        self.assertIn("dreamina", ids)
        self.assertIn("kling_ai", ids)

        with tempfile.TemporaryDirectory() as tmp:
            proj_dir = Path(tmp) / "p6-cli"
            (proj_dir / "artifacts").mkdir(parents=True)
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc = cli_main(
                    [
                        "plan-broll",
                        "p6-cli",
                        "--prompt",
                        "Soft mist background B-roll",
                        "--provider",
                        "invideo",
                        "--spend-approved",
                        "--projects-root",
                        tmp,
                    ]
                )
            self.assertEqual(rc, 0)
            data = json.loads(buf2.getvalue())
            self.assertEqual(data["status"], "planned_mcp")
            self.assertEqual(data["provider_id"], "dreamina")
            self.assertTrue(
                (proj_dir / "artifacts" / "visual" / "generation_metadata.json").is_file()
            )


if __name__ == "__main__":
    unittest.main()
