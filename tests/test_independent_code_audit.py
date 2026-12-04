import unittest
from pathlib import Path

from scripts.independent_code_audit import SECRET_PATTERNS


class IndependentCodeAuditTests(unittest.TestCase):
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
