import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_team import ROLES, _load_inputs, _parse_json, _vision_review, run_agent_team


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

    def test_four_text_reviewers_and_vision_reviewer_run_concurrently(self):
        barrier = threading.Barrier(5)

        def text_review(*args):
            barrier.wait(timeout=8)
            return {"status": "pass", "critical_issues": []}

        def vision_review(*args):
            barrier.wait(timeout=8)
            return {
                "agent": "rendered_visual_inspector",
                "status": "pass",
                "critical_issues": [],
                "pixel_inspection": True,
            }

        technical = {
            "agent": "technical_render_qa",
            "status": "pass",
            "critical_issues": [],
        }
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "OLLAMA_MODEL": "test-text-model",
                "OLLAMA_VISION_MODEL": "test-vision-model",
            }), patch("agent_team._review", side_effect=text_review), \
                 patch("agent_team._vision_review", side_effect=vision_review), \
                 patch("agent_team._technical_report", return_value=technical), \
                 patch("agent_team.audit_reviews", return_value={
                     "agent": "independent_quality_guardian",
                     "status": "pass",
                     "independent": True,
                     "critical_issues": [],
                 }):
                gate = run_agent_team(Path(temp), Path(temp) / "final.mp4")

        self.assertTrue(gate["release_allowed"])
        self.assertEqual(len(gate["reviewers"]), 7)
        self.assertEqual(gate["reviewers"]["rendered_visual_inspector"], "pass")
        self.assertEqual(gate["reviewers"]["independent_quality_guardian"], "pass")

    def test_three_brains_are_submitted_in_parallel(self):
        barrier = threading.Barrier(6)

        def local_review(*args):
            barrier.wait(timeout=8)
            return {"status": "pass", "critical_issues": []}

        def vision_review(*args):
            barrier.wait(timeout=8)
            return {
                "agent": "rendered_visual_inspector", "status": "pass",
                "critical_issues": [], "pixel_inspection": True,
            }

        def openai_review(*args):
            barrier.wait(timeout=8)
            return {
                "agent": "openai_executive_producer", "status": "pass",
                "critical_issues": [],
                "independent_ai_auditor": {
                    "agent": "openai_independent_auditor",
                    "status": "pass", "critical_issues": [],
                },
            }

        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "OLLAMA_MODEL": "test-text-model",
                "OLLAMA_VISION_MODEL": "test-vision-model",
                "OPENAI_AGENT_TEAM": "1",
            }), patch("agent_team._review", side_effect=local_review), \\
                 patch("agent_team._vision_review", side_effect=vision_review), \\
                 patch("agent_team._run_openai_team", side_effect=openai_review), \\
                 patch("agent_team._technical_report", return_value={
                     "agent": "technical_render_qa", "status": "pass",
                     "critical_issues": [],
                 }), patch("agent_team.audit_reviews", return_value={
                     "agent": "independent_quality_guardian",
                     "status": "pass", "independent": True, "critical_issues": [],
                 }):
                gate = run_agent_team(Path(temp), Path(temp) / "final.mp4")

        self.assertTrue(gate["release_allowed"])
        self.assertTrue(gate["brain_triad"]["brain_1_local_ollama"]["enabled"])
        self.assertTrue(gate["brain_triad"]["brain_2_openai_agents"]["enabled"])
        self.assertTrue(gate["brain_triad"]["brain_3_independent_quality"]["independent"])

    def test_visual_inspector_blocks_missing_keyframe_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            render = Path(temp) / "render"
            render.mkdir()
            (render / "contact-sheet.jpg").write_bytes(b"contact")
            report = _vision_review(Path(temp), "vision-model", "http://127.0.0.1:11434")
        self.assertEqual(report["status"], "blocked")
        self.assertIn("keyframe sheet is missing", report["critical_issues"][0])


if __name__ == "__main__":
    unittest.main()
