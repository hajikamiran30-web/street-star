import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DashboardParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.ids.extend(value for key, value in attrs if key == "id")


class AgentVillageDashboardTests(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")

    def test_dashboard_contains_isometric_town_and_all_production_stations(self):
        for required in (
            "KI-Town",
            "Die Stadt von oben",
            "Story Lab",
            "Storyboard-Studio",
            "Voxel-Bau",
            "Motion-Regie",
            "Voice & Captions",
            "Schnittstudio",
            "Vision-Check",
            "Wächter-Turm",
            "Memory Library",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.html)
        self.assertIn('<svg class="town-map"', self.html)
        self.assertIn('data-id="story"', self.html)
        self.assertIn('data-id="gate"', self.html)

    def test_dashboard_reads_real_github_workflow_and_job_status(self):
        self.assertIn("/actions/runs?per_page=30", self.html)
        self.assertIn('"/actions/runs/"+latest.id+"/jobs?per_page=50"', self.html)
        self.assertIn("job.steps", self.html)
        self.assertIn("latest.head_sha", self.html)
        self.assertIn("ki-town/agent/quality-guardian", self.html)
        self.assertIn("Story Editor", self.html)
        self.assertIn("Interne Agenten gelten erst", self.html)
        self.assertIn("setInterval(refresh,180000)", self.html)
        self.assertIn("loadSystems()", self.html)
        self.assertIn('API+"/pulls/"+number', self.html)
        self.assertIn("System A · Kontrollsystem", self.html)
        self.assertIn("System B · Kamera-Experiment", self.html)
        self.assertIn("Notion-Projektwissen", self.html)

    def test_feedback_is_local_and_github_issue_is_user_confirmed(self):
        self.assertIn("in-this-town-feedback-v1", self.html)
        self.assertIn("localStorage.setItem", self.html)
        self.assertIn("/issues/new?title=", self.html)
        self.assertIn("noch keine Änderung an den KI-Regeln", self.html)

    def test_dashboard_is_mobile_friendly_and_does_not_expose_secrets_or_publish_controls(self):
        self.assertIn("@media(max-width:780px)", self.html)
        self.assertIn("@media(max-width:470px)", self.html)
        self.assertNotIn("OPENAI_API_KEY", self.html)
        self.assertNotIn("BUFFER_API_KEY", self.html)
        self.assertNotIn("ENABLE_PUBLISH", self.html)

    def test_html_has_unique_ids_and_expected_interactive_elements(self):
        parser = DashboardParser()
        parser.feed(self.html)
        self.assertEqual(len(parser.ids), len(set(parser.ids)), "HTML ids must be unique")
        self.assertIn("svg", parser.tags)
        self.assertIn("textarea", parser.tags)
        self.assertIn("button", parser.tags)


if __name__ == "__main__":
    unittest.main()
