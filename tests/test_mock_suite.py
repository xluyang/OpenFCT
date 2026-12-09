import hashlib
import io
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from examples.mock_suite.run import main

ROOT = Path(__file__).resolve().parents[1]
MOCK_SUITE = ROOT / "examples" / "mock_suite"

# SHA-256 fingerprints of private hardware identifiers that must never appear
# in the public mock suite. Plaintext identifiers are intentionally not stored.
PRIVATE_TOKEN_HASHES = frozenset(
    (
        "3911bc46f1b0fa3fdd0b3696816ce2aaa7a7c59cb276c1b8257ddffa91391ba7",
        "24982afe649757d42219aa95afbf560a7dc0b465f24d1ed6709222799458e4d0",
        "346cd2b49312f2f785fe6277e366cf4f30e529a7329473dd7a9f884a2f149e0d",
        "6f50a23cee95b772b81efb7b8a4352fe0874dbab9e75b04a2c8313fe27e9d1a2",
        "3bb6255d83a17a7484381adc059f2f55b5af1f5f3fba92bbe9340dd01e40d89f",
        "dbb90b711bbc2376ff45102cd2aaaa463aa4e5908b2f60e1bcba229f5b38b41c",
        "cea83c693f9b912ca04e958b364c62d4d1c3dc07c744571e916e53d58c3f2199",
        "34852bfaed8b1064c942c7c4add1cbe89ae43edb7c181184950665522c4945c2",
        "9ced19d9633abefb4324f25b034762aec08d5701e6cde7bb4a39424234792129",
        "83e65c906309f244fa9d9a0384ce8299b5ca31bc516f80cab09f477a0c7c1064",
        "b58a1074ba65876d901ae348a2466d79e639aa433925a634272a3d5a3cab3df1",
        "1e3f1e58e1a5da942dae93fad245423fd9e28c576163b3a2397cbbcd962ef15f",
        "827320e3c4b0df1beeb3d80bee62f39abc74ee97be4e502b6b09885ed205a2b9",
        "63b8b56f8a02ad34231891ea4d76b401e35fbabfb8502a15c08cb090eb968dae",
        "6d81d37e3101f470b7e42946ea13050eee52765f3d00851fd2e4284a08307b02",
        "8e52575aa0395a4a571f8f8c79040950e3990105c1d83966c20d3394dd385a65",
    )
)


class MockSuiteTest(unittest.TestCase):
    def test_full_mock_suite_passes(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main([])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("MOCK-PWR-001", text)
        self.assertIn("MOCK-CAN-002", text)
        self.assertIn("MOCK-THERMAL-001", text)
        self.assertIn("PASS 19", text)

    def test_grouped_batch_passes(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main(["--batch"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().count("PASS"), 5)

    def test_mock_suite_is_desensitized(self):
        files = [
            path
            for path in MOCK_SUITE.rglob("*")
            if path.is_file()
            and path.suffix in {".py", ".md", ".json", ".sh"}
        ]
        self.assertGreater(len(files), 10)
        for path in files:
            text = path.read_text(encoding="utf-8").lower()
            self.assertNotRegex(text, r"password\s*[:=]")
            self.assertNotIn("private key", text)
            for token in re.findall(r"[a-z0-9_.]+", text):
                digest = hashlib.sha256(token.encode()).hexdigest()
                with self.subTest(path=path, digest=digest):
                    self.assertNotIn(digest, PRIVATE_TOKEN_HASHES)


if __name__ == "__main__":
    unittest.main()
