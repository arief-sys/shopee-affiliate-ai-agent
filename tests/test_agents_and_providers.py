import unittest

from shopee_studio.agents import AgentRegistry
from shopee_studio.models import IntegrationStatus, WORKFLOW_ORDER
from shopee_studio.providers import ProviderRegistry
from shopee_studio.workflow import STAGE_SPECS


class TestAgentsAndProviders(unittest.TestCase):
    def test_all_12_agents_registered_with_no_duplicate_stage_owners(self):
        registry = AgentRegistry()
        agents = registry.list_agents()
        self.assertEqual(len(agents), 12)
        self.assertEqual(registry.find_duplicate_stage_owners(), {})

        for stage in WORKFLOW_ORDER:
            owner = registry.owner_for_stage(stage)
            self.assertIsNotNone(owner, f"No owner registered for {stage}")
            self.assertEqual(owner.agent_id, STAGE_SPECS[stage].owner_agent)

    def test_agpl_providers_isolated_out_of_process(self):
        registry = ProviderRegistry()
        for provider_id in ("voicestudio", "openmontage"):
            provider = registry.get(provider_id)
            self.assertIn("AGPL", provider.capability.license)
            self.assertTrue(provider.capability.isolated_out_of_process)

    def test_ffmpeg_verified_live(self):
        registry = ProviderRegistry()
        ffmpeg = registry.get("ffmpeg")
        health = ffmpeg.check_health()
        self.assertEqual(health.status, IntegrationStatus.INSTALLED_AND_VERIFIED)
        self.assertTrue(health.ready)

    def test_verified_mcp_providers_status(self):
        registry = ProviderRegistry()
        for provider_id in ("dreamina", "kling_ai", "elevenlabs", "invideo"):
            health = registry.get(provider_id).check_health()
            self.assertEqual(
                health.status,
                IntegrationStatus.INSTALLED_AND_VERIFIED,
                f"{provider_id} should reflect verified OAuth MCP status",
            )
        self.assertTrue(registry.get("dreamina").check_health().ready)
        self.assertTrue(registry.get("kling_ai").check_health().ready)
        self.assertTrue(registry.get("invideo").check_health().ready)

    def test_unverified_providers_do_not_claim_ready(self):
        registry = ProviderRegistry()
        for provider_id in ("flexclip", "voicestudio", "heygen", "wan"):
            health = registry.get(provider_id).check_health()
            self.assertFalse(health.ready, f"{provider_id} must not claim ready without live verification")


if __name__ == "__main__":
    unittest.main()
