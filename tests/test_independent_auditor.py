import tempfile
import unittest
from pathlib import Path

from independent_auditor import REQUIRED_TECHNICAL_CHECKS, audit_reviews


class IndependentAuditorTests(unittest.TestCase):
    def make_inputs(self, root: Path):
        render = root / "render"
        render.mkdir()
        (render / "contact-sheet.jpg").write_bytes(b"contact-sheet")
        (render / "keyframes.jpg").write_bytes(b"keyframes")
        video = root / "final.mp4"
        video.write_bytes(b"mp4")
        required = {
            "story_editor", "visual_director", "motion_reviewer",
            "audio_caption_reviewer", "rendered_visual_inspector",
            "technical_render_qa",
        }
        reports = {
            role: {"agent": role, "status": "pass", "critical_issues": []}
            for role in required
        }
        reports["rendered_visual_inspector"].update({
            "pixel_inspection": True,
            "evidence_files": ["render/contact-sheet.jpg", "render/keyframes.jpg"],
        })
        reports["technical_render_qa"]["checks"] = {
            name: True for name in REQUIRED_TECHNICAL_CHECKS
        }
        return reports, required, video

    def test_passes_only_when_all_independent_evidence_is_present(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports, required, video = self.make_inputs(root)
            result = audit_reviews(reports, required, root, video)
        self.assertEqual(result["status"], "pass")
        self.assertTrue(result["independent"])

    def test_blocks_a_coordinator_or_reviewer_false_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports, required, video = self.make_inputs(root)
            reports["motion_reviewer"]["status"] = "needs_work"
            result = audit_reviews(reports, required, root, video)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("motion_reviewer did not pass" in item for item in result["critical_issues"]))

    def test_blocks_missing_visual_proof_and_failed_technical_check(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports, required, video = self.make_inputs(root)
            reports["rendered_visual_inspector"]["pixel_inspection"] = False
            reports["technical_render_qa"]["checks"]["full_decode"] = False
            result = audit_reviews(reports, required, root, video)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("pixel inspection" in item for item in result["critical_issues"]))
        self.assertTrue(any("full_decode" in item for item in result["critical_issues"]))

    def test_rejects_stale_24fps_check_even_when_all_reported_checks_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports, required, video = self.make_inputs(root)
            reports["technical_render_qa"]["checks"].pop("fps_30")
            reports["technical_render_qa"]["checks"]["fps_24"] = True
            result = audit_reviews(reports, required, root, video)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("fps_30" in item for item in result["critical_issues"]))

    def test_rejects_missing_required_check_even_if_remaining_checks_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports, required, video = self.make_inputs(root)
            reports["technical_render_qa"]["checks"].pop("resolution_1080x1920")
            result = audit_reviews(reports, required, root, video)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("resolution_1080x1920" in item for item in result["critical_issues"]))

    def test_blocks_visual_evidence_path_outside_job_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports, required, video = self.make_inputs(root)
            reports["rendered_visual_inspector"]["evidence_files"] = ["../outside.jpg"]
            result = audit_reviews(reports, required, root, video)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("escapes the job workspace" in item for item in result["critical_issues"]))


if __name__ == "__main__":
    unittest.main()
