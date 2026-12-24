import unittest

from shopee_studio.routing import ModelRouter


class TestModelRouter(unittest.TestCase):
    def setUp(self) -> None:
        self.router = ModelRouter()

    def test_gemini_omni_2_1_flash_logs_explicit_substitution(self):
        decision = self.router.route("video_generation", preferred_model="Gemini Omni 2.1 Flash")
        self.assertEqual(decision.resolved_model, "gemini-omni-1.2-flash")
        self.assertTrue(decision.substituted)
        self.assertIn("gemini-omni-1.2-flash", decision.substitution_reason or "")
        self.assertEqual(len(self.router.substitution_log), 1)

    def test_gemini_neon_high_maps_to_api_equivalent(self):
        decision = self.router.route("reasoning", preferred_model="Gemini Neon High")
        self.assertEqual(decision.resolved_model, "gemini-4-neon")
        self.assertTrue(decision.substituted)
        self.assertIn("Antigravity IDE tier alias", decision.substitution_reason or "")

    def test_deprecated_model_never_passed_through(self):
        decision = self.router.route("reasoning", preferred_model="gemini-2.5-flash")
        self.assertEqual(decision.resolved_model, "gemini-helium")
        self.assertTrue(decision.substituted)
        self.assertIn("Deprecated", decision.substitution_reason or "")

    def test_deprecated_tts_model_maps_to_3_8_flash_tts(self):
        decision = self.router.route("tts", preferred_model="gemini-2.5-flash-preview-tts")
        self.assertEqual(decision.resolved_model, "gemini-3.8-flash-tts")
        self.assertTrue(decision.substituted)

    def test_verified_exact_model_no_substitution(self):
        decision = self.router.route("tts", preferred_model="gemini-3.8-flash-tts")
        self.assertEqual(decision.resolved_model, "gemini-3.8-flash-tts")
        self.assertFalse(decision.substituted)
        self.assertEqual(len(self.router.substitution_log), 0)


if __name__ == "__main__":
    unittest.main()
