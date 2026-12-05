import unittest
from pathlib import Path

from scripts.independent_code_audit import SECRET_PATTERNS, render_job_is_feature_branch_only, workflow_preserves_active_render


class IndependentCodeAuditTests(unittest.TestCase):

    def test_expensive_render_is_gated_to_feature_branch_and_explicit_opt_in(self):
        workflow = """  full-preview-render:
    if: >-
      needs.independent-code-audit.result == 'success' &&
      github.ref == 'refs/heads/feature/fluid-character-animation' &&
      (
        (github.event_name == 'workflow_dispatch' && inputs.full_preview == true) ||
        (github.event_name == 'push' && contains(github.event.head_commit.message, '[render-video]'))
      )
    runs-on: ubuntu-latest
"""
        self.assertTrue(render_job_is_feature_branch_only(workflow))

    def test_active_render_is_not_cancelled_by_a_new_push(self):
        self.assertTrue(workflow_preserves_active_render("concurrency:\n  cancel-in-progress: false\n"))

    def test_active_render_cancellation_is_rejected(self):
        self.assertFalse(workflow_preserves_active_render("concurrency:\n  cancel-in-progress: true\n"))

    def test_expensive_render_cannot_run_from_main(self):
        workflow = """  full-preview-render:
    if: (github.event_name == 'push' && contains(github.event.head_commit.message, '[render-video]'))
    runs-on: ubuntu-latest
"""
        self.assertFalse(render_job_is_feature_branch_only(workflow))

    def test_detects_common_secret_shapes(self):
        examples = [
            "sk-" + "a" * 24,
            "ghp_" + "b" * 30,
            "AKIA" + "0" * 16,
            "-----BEGIN " + "PRIVATE KEY-----",
        ]
        for value, pattern in zip(examples, SECRET_PATTERNS):
            with self.subTest(value=value[:8]):
                self.assertIsNotNone(pattern.search(value))


if __name__ == "__main__":
    unittest.main()
