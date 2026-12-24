import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from shopee_studio.cli import main as cli_main
from shopee_studio.graph import build_knowledge_graph


class TestGraphAndCLI(unittest.TestCase):
    def test_graph_builder_generates_all_artifacts_with_provenance(self):
        repo_root = Path(__file__).resolve().parents[1]
        payload = build_knowledge_graph(repo_root)
        summary = payload["summary"]

        self.assertEqual(summary["agents"], 12)
        self.assertEqual(summary["workflow_stages"], 16)
        self.assertEqual(summary["duplicate_stage_owners"], {})
        self.assertEqual(summary["stage_owner_mismatches"], [])
        self.assertGreater(summary["extracted_import_edges"], 0)
        self.assertGreater(summary["inferred_edges"], 0)

        docs_graph = repo_root / "docs" / "graph"
        for filename in (
            "GRAPH_REPORT.md",
            "ARCHITECTURE_MAP.mmd",
            "DEPENDENCY_MAP.json",
            "AGENT_RELATIONSHIPS.mmd",
            "MCP_RELATIONSHIPS.mmd",
        ):
            target = docs_graph / filename
            self.assertTrue(target.exists(), f"Missing {target}")
            self.assertGreater(target.stat().st_size, 0)

    def test_cli_route_command(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["route", "video_generation", "--preferred", "Gemini Omni 2.1 Flash"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["resolved_model"], "gemini-omni-1.2-flash")
        self.assertTrue(data["substituted"])

    def test_cli_audit_omits_secret_values(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["audit"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertIn("env_var_presence", data)
        for val in data["env_var_presence"].values():
            self.assertIsInstance(val, bool)


if __name__ == "__main__":
    unittest.main()
