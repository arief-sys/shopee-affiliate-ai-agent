import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.agents import (
    CreativeDirectorAgent,
    CreativeDirectorInput,
    MarketingResearchAgent,
    MarketingResearchInput,
    ProductIntelligenceAgent,
    ScriptwriterAgent,
    ScriptwriterInput,
)
from shopee_studio.cli import main as cli_main
from shopee_studio.models import ApprovalStatus, ProductInput, WorkflowStage
from shopee_studio.pipeline import Phase2Pipeline
from shopee_studio.skills import MarketingSkillsLoader
from shopee_studio.workflow import WorkflowError


class TestPhase2(unittest.TestCase):
    def setUp(self) -> None:
        self.sample_id = ProductInput(
            project_slug="test-tumbler-id",
            product_title="Tumbler Stainless Vacuum 500ml",
            shopee_url="https://shopee.co.id/test-tumbler",
            description="Dinding ganda stainless 304. Klaim terlaris dan garansi perlu cek.",
            specifications={"Kapasitas": "500 ml", "Material": "Stainless steel 304"},
            price_display="Rp89.000",
            offers=[],
            language="id",
        )
        self.sample_en = self.sample_id.model_copy(
            update={"project_slug": "test-tumbler-en", "language": "en"}
        )

    def test_marketingskills_loader_discovers_real_mit_skills(self):
        loader = MarketingSkillsLoader()
        self.assertTrue(loader.is_available())
        self.assertTrue(loader.license_present())
        skills = loader.list_skills()
        self.assertEqual(len(skills), 53)
        selected = loader.select_for_agent("marketing_research")
        selected_ids = {s.skill_id for s in selected}
        self.assertIn("product-marketing", selected_ids)
        self.assertIn("copywriting", {s.skill_id for s in loader.select_for_agent("scriptwriter")})

    def test_product_intelligence_separates_facts_and_assumptions(self):
        intel = ProductIntelligenceAgent().run(self.sample_id)
        self.assertEqual(intel.category, "drinkware")
        self.assertTrue(any("500 ml" in f.claim for f in intel.verified_facts))
        self.assertTrue(any("terlaris" in a.lower() for a in intel.assumptions_requiring_confirmation))
        self.assertTrue(any("garansi" in a.lower() for a in intel.assumptions_requiring_confirmation))
        self.assertTrue(any("footage" in lim.lower() for lim in intel.limitations))

    def test_marketing_research_produces_three_plus_grounded_angles(self):
        intel = ProductIntelligenceAgent().run(self.sample_id)
        agent = MarketingResearchAgent()
        strategy = agent.run(
            MarketingResearchInput(product_input=self.sample_id, product_intelligence=intel)
        )
        self.assertGreaterEqual(len(strategy.creative_angles), 3)
        self.assertTrue(strategy.claims_require_human_approval)
        self.assertIn("marketing-psychology", agent.loaded_skill_ids)

    def test_creative_director_rejects_unknown_angle(self):
        intel = ProductIntelligenceAgent().run(self.sample_id)
        strategy = MarketingResearchAgent().run(
            MarketingResearchInput(product_input=self.sample_id, product_intelligence=intel)
        )
        with self.assertRaises(ValueError):
            CreativeDirectorAgent().run(
                CreativeDirectorInput(
                    product_input=self.sample_id,
                    marketing_strategy=strategy,
                    selected_angle_id="does_not_exist",
                )
            )

    def test_scriptwriter_id_and_en_no_fabricated_discounts(self):
        for prod in (self.sample_id, self.sample_en):
            intel = ProductIntelligenceAgent().run(prod)
            strategy = MarketingResearchAgent().run(
                MarketingResearchInput(product_input=prod, product_intelligence=intel)
            )
            brief = CreativeDirectorAgent().run(
                CreativeDirectorInput(product_input=prod, marketing_strategy=strategy)
            )
            script = ScriptwriterAgent().run(
                ScriptwriterInput(
                    product_input=prod,
                    product_intelligence=intel,
                    marketing_strategy=strategy,
                    creative_brief=brief,
                )
            )
            self.assertGreaterEqual(len(script.hooks), 3)
            self.assertGreaterEqual(len(script.scenes), 5)
            self.assertGreaterEqual(len(script.cta_variations), 3)
            self.assertGreater(script.estimated_duration_sec, 0)
            self.assertNotIn("diskon 90%", script.full_voiceover_text.lower())
            self.assertNotIn("flash sale", script.full_voiceover_text.lower())

    def test_phase2_pipeline_halts_at_script_approval_and_resumes_after_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            pipeline = Phase2Pipeline(projects_root=Path(tmp))
            result = pipeline.run(self.sample_id, requested_mode="offline")

            self.assertEqual(result.current_stage, WorkflowStage.SCRIPT_APPROVAL)
            self.assertEqual(result.execution_mode, "deterministic_offline")
            self.assertTrue(result.awaiting_human_approval)
            for p in result.artifacts.values():
                self.assertTrue(Path(p).is_file(), f"Missing artifact {p}")

            state = pipeline.engine.load_state(self.sample_id.project_slug)
            with self.assertRaises(WorkflowError):
                pipeline.engine.advance_stage(state, WorkflowStage.VOICE_GENERATION)

            pipeline.decide_approval(
                self.sample_id.project_slug,
                WorkflowStage.SCRIPT_APPROVAL,
                ApprovalStatus.APPROVED,
                comment="OK disetujui",
            )
            state_approved = pipeline.engine.load_state(self.sample_id.project_slug)
            pipeline.engine.advance_stage(state_approved, WorkflowStage.VOICE_GENERATION)
            self.assertEqual(state_approved.current_stage, WorkflowStage.VOICE_GENERATION)

    def test_cli_skills_run_phase2_and_approve(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli_main(["skills"]), 0)
        skills_data = json.loads(buf.getvalue())
        self.assertEqual(skills_data["count"], 53)
        self.assertTrue(skills_data["license_present"])

        sample_file = Path(__file__).resolve().parents[1] / "examples" / "sample_product_tumbler.json"
        with tempfile.TemporaryDirectory() as tmp:
            out1 = io.StringIO()
            with redirect_stdout(out1):
                code = cli_main(
                    [
                        "run-phase2",
                        "cli-demo",
                        "--input-json",
                        str(sample_file),
                        "--mode",
                        "offline",
                        "--projects-root",
                        tmp,
                    ]
                )
            self.assertEqual(code, 0)
            p2 = json.loads(out1.getvalue())
            self.assertEqual(p2["current_stage"], "SCRIPT_APPROVAL")
            self.assertTrue(p2["awaiting_human_approval"])

            out2 = io.StringIO()
            with redirect_stdout(out2):
                code2 = cli_main(
                    [
                        "approve",
                        "cli-demo",
                        "--stage",
                        "SCRIPT_APPROVAL",
                        "--decision",
                        "approved",
                        "--comment",
                        "Siap lanjut voice",
                        "--projects-root",
                        tmp,
                    ]
                )
            self.assertEqual(code2, 0)
            rec = json.loads(out2.getvalue())
            self.assertEqual(rec["status"], "approved")


if __name__ == "__main__":
    unittest.main()
