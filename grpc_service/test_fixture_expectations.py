(
    '\n'
    'Résultat attendu des dépôts de démonstration, versionné dans\n'
    'fixtures/expected_audits.json.\n'
    '\n'
    "Le test relance l'analyse AST et Bandit (les fonctions réellement utilisées par\n"
    'le serveur) sur chaque dépôt et la compare au fichier attendu. Si on modifie\n'
    'une fixture sans mettre à jour le fichier attendu, le test échoue.\n'
    '\n'
    'On compare rule_id, severity et ligne, pas le texte du message : le libellé\n'
    "des messages de Bandit change d'une version à l'autre.\n"
    '\n'
    'Usage :  python grpc_service/test_fixture_expectations.py -v\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from security_audit import run_bandit  # noqa: E402
from server import audit_repo  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
EXPECTED = json.loads((FIXTURES / "expected_audits.json").read_text(encoding="utf-8"))


class TestFixtureExpectations(unittest.TestCase):

    def check(self, name):
        expected = EXPECTED[name]
        findings, skills = audit_repo(FIXTURES / name)
        security = run_bandit(FIXTURES / name)

        ast_actual = [{k: f[k] for k in ("kind", "name", "line", "complexity")}
                      for f in findings]
        security_actual = [{k: f[k] for k in ("rule_id", "severity", "line")}
                           for f in security]
        self.assertEqual(ast_actual, expected["ast_findings"])
        self.assertEqual(skills, expected["skills_with_evidence"])
        self.assertEqual(security_actual, expected["security_findings"])

    def test_demo_repo_matches_expected_result(self):
        self.check("demo_repo")

    def test_demo_repo_risky_matches_expected_result(self):
        self.check("demo_repo_risky")

    def test_risky_repo_has_exactly_one_high_finding(self):
        highs = [f for f in EXPECTED["demo_repo_risky"]["security_findings"]
                 if f["severity"] == "HIGH"]
        self.assertEqual(len(highs), 1)

    def test_clean_repo_has_no_security_finding(self):
        self.assertEqual(EXPECTED["demo_repo"]["security_findings"], [])

    def test_expected_file_detects_a_change(self):
        """Garde-fou : le test doit échouer si une valeur attendue est fausse."""
        wrong = json.loads(json.dumps(EXPECTED["demo_repo"]))
        wrong["ast_findings"][1]["complexity"] += 1
        findings, _ = audit_repo(FIXTURES / "demo_repo")
        actual = [{k: f[k] for k in ("kind", "name", "line", "complexity")} for f in findings]
        self.assertNotEqual(actual, wrong["ast_findings"])


if __name__ == "__main__":
    unittest.main()