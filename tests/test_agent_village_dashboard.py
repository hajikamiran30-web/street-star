import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AgentVillageDashboardTests(unittest.TestCase):
    def test_dashboard_explains_the_team_and_second_brain(self):
        html = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
        for required in (
            "Das Agenten-Dorf",
            "Drei Gehirne – ein gemeinsames Gedächtnis",
            "Kreativ-Gehirn · Ollama",
            "Strategie-Gehirn · OpenAI",
            "Kontroll-Gehirn · QA",
            "Geschichten-Haus",
            "Regie-Haus",
            "Bewegungs-Haus",
            "Wissens-Bibliothek",
            "Wächter-Turm",
            "Unabhängig",
            "api.github.com/repos/hajikamiran30-web/street-star/actions/runs",
        ):
            with self.subTest(required=required):
                self.assertIn(required, html)

    def test_dashboard_does_not_contain_api_secrets_or_publish_controls(self):
        html = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("OPENAI_API_KEY", html)
        self.assertNotIn("BUFFER_API_KEY", html)
        self.assertNotIn("ENABLE_PUBLISH", html)


if __name__ == "__main__":
    unittest.main()
