(
    '\n'
    "Tests de run_bandit : une analyse qui n'a pas eu lieu doit lever une erreur.\n"
    'Usage :  python grpc_service/test_security_audit.py -v\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from security_audit import run_bandit  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def fake_process(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode,
                                       stdout=stdout, stderr=stderr)


class TestRunBandit(unittest.TestCase):

    def test_bandit_present_risky_repo_returns_four_findings(self):
        findings = run_bandit(FIXTURES / "demo_repo_risky")
        self.assertEqual(len(findings), 4)
        self.assertEqual(sum(f["severity"] == "HIGH" for f in findings), 1)

    def test_bandit_present_clean_repo_returns_zero_findings(self):
        self.assertEqual(run_bandit(FIXTURES / "demo_repo"), [])

    def test_bandit_absent_raises(self):
        # Vrai module inexistant : Python renvoie le code 1 et une sortie vide.
        with self.assertRaises(RuntimeError) as ctx:
            run_bandit(FIXTURES / "demo_repo", module="bandit_inexistant")
        self.assertIn("aucune sortie", str(ctx.exception))

    def test_empty_output_raises(self):
        with mock.patch("subprocess.run", return_value=fake_process(0, "")):
            with self.assertRaises(RuntimeError):
                run_bandit(FIXTURES / "demo_repo")

    def test_invalid_json_raises(self):
        with mock.patch("subprocess.run", return_value=fake_process(0, "pas du json")):
            with self.assertRaises(RuntimeError):
                run_bandit(FIXTURES / "demo_repo")

    def test_missing_results_field_raises(self):
        with mock.patch("subprocess.run", return_value=fake_process(0, "{}")):
            with self.assertRaises(RuntimeError):
                run_bandit(FIXTURES / "demo_repo")

    def test_unanalysed_files_raise(self):
        out = '{"results": [], "errors": [{"filename": "x.py", "reason": "syntax"}]}'
        with mock.patch("subprocess.run", return_value=fake_process(1, out)):
            with self.assertRaises(RuntimeError):
                run_bandit(FIXTURES / "demo_repo")

    def test_crash_code_raises(self):
        with mock.patch("subprocess.run", return_value=fake_process(2, "", "boom")):
            with self.assertRaises(RuntimeError):
                run_bandit(FIXTURES / "demo_repo")

    def test_timeout_raises(self):
        with mock.patch("subprocess.run",
                        side_effect=subprocess.TimeoutExpired(cmd="bandit", timeout=60)):
            with self.assertRaises(RuntimeError):
                run_bandit(FIXTURES / "demo_repo")


if __name__ == "__main__":
    unittest.main()