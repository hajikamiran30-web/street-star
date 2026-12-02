import json
import tempfile
import unittest
from pathlib import Path

from agent_team import ROLES, _load_inputs, _parse_json


class AgentTeamContractTests(unittest.TestCase):
    def test_all_specialist_roles_have_isolated_inputs(self):
        self.assertEqual(
            set(ROLES),
            {"story_editor", "visual_director", "motion_reviewer", "audio_caption_reviewer"},
        )
        for spec in ROLES.values():
            self.assertTrue(spec["files"])

    def test_parse_json_accepts_fenced_json(self):
        result = _parse_json(' ```json\n{"status":"pass"}\n``` ')
        self.assertEqual(result["status"], "pass")

    def test_parse_json_rejects_non_object(self):
        with self.assertRaises(ValueError):
            _parse_json("no structured review returned")

    def test_load_inputs_marks_missing_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            data = _load_inputs(Path(temp), ["story.json"])
        self.assertEqual(data["story.json"], {"missing": True})

    def test_load_inputs_reads_json_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "story.json"
            path.write_text(json.dumps({"title": "Test"}), encoding="utf-8")
            data = _load_inputs(Path(temp), ["story.json"])
        self.assertEqual(data["story.json"]["title"], "Test")


if __name__ == "__main__":
    unittest.main()
