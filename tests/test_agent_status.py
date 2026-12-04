import unittest
from unittest.mock import Mock
import requests
from agent_status import CONTEXTS, github_state, publish_agent_status

class AgentStatusTests(unittest.TestCase):
    def test_status_mapping_is_fail_closed(self):
        self.assertEqual(github_state("pending"), "pending")
        self.assertEqual(github_state("pass"), "success")
        self.assertEqual(github_state("needs_work"), "failure")
        self.assertEqual(github_state("blocked"), "error")
        self.assertEqual(github_state("skipped"), "error")

    def test_only_allowlisted_roles_can_publish(self):
        post = Mock()
        env = {"GH_TOKEN":"secret", "GITHUB_REPOSITORY":"owner/repo", "GITHUB_SHA":"abcdef123456"}
        self.assertFalse(publish_agent_status("unknown", "pass", "ok", environ=env, post=post))
        post.assert_not_called()

    def test_missing_credentials_is_a_safe_noop(self):
        post = Mock()
        self.assertFalse(publish_agent_status("story_editor", "pass", "ok", environ={}, post=post))
        post.assert_not_called()

    def test_publish_uses_exact_sha_context_and_run_link(self):
        response = Mock()
        response.raise_for_status.return_value = None
        post = Mock(return_value=response)
        env = {"GH_TOKEN":"do-not-log-this", "GITHUB_REPOSITORY":"owner/repo",
               "GITHUB_SHA":"abcdef1234567890", "GITHUB_RUN_ID":"12345"}
        self.assertTrue(publish_agent_status("story_editor", "pass", "Story geprüft", environ=env, post=post))
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://api.github.com/repos/owner/repo/statuses/abcdef1234567890")
        self.assertEqual(kwargs["json"]["context"], CONTEXTS["story_editor"])
        self.assertEqual(kwargs["json"]["state"], "success")
        self.assertEqual(kwargs["json"]["target_url"], "https://github.com/owner/repo/actions/runs/12345")

    def test_network_failure_does_not_raise(self):
        post = Mock(side_effect=requests.Timeout("offline"))
        env = {"GH_TOKEN":"token", "GITHUB_REPOSITORY":"owner/repo", "GITHUB_SHA":"abcdef123456"}
        self.assertFalse(publish_agent_status("story_editor", "pass", "ok", environ=env, post=post))

if __name__ == "__main__":
    unittest.main()
