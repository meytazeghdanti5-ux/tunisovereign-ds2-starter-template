(
    'Les trois skills du Track 6. Les dépendances externes sont injectées (fictives par défaut).\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
from typing import Callable

from agent.mcp_client import match_via_mcp


class SkillError(Exception):
    """Erreur de base des skills."""


class SkillInputError(SkillError, ValueError):
    """Entrée invalide."""


class SkillUnavailableError(SkillError):
    """Service dont dépend le skill indisponible ou réponse invalide."""


class SkillNotAuthorizedError(SkillError):
    """Émission demandée sans validation suffisante."""


# ---------- 1. Audit Python / AST (consomme le résultat de M2) ----------
class PythonASTArchitectureAuditorSkill:
    REQUIRED = ("assessment_id", "tests_passed", "tests_total", "ast_findings", "high_severity_count")

    def run(self, assessment: dict) -> dict:
        if not isinstance(assessment, dict):
            raise SkillInputError("L'évaluation doit être un dictionnaire.")
        missing = [k for k in self.REQUIRED if k not in assessment]
        if missing:
            raise SkillInputError(f"Champs manquants dans l'évaluation : {missing}")
        total = assessment["tests_total"]
        if not isinstance(total, int) or total <= 0:
            raise SkillInputError("tests_total doit être un entier positif.")
        rate = assessment["tests_passed"] / total
        return {
            "assessment_id": assessment["assessment_id"],
            "pass_rate": rate,
            "findings": list(assessment["ast_findings"]),
            "high_severity_count": assessment["high_severity_count"],
            "blocking": assessment["high_severity_count"] > 0,
        }


# ---------- 2. Écart de compétences (utilise le rapprochement MCP) ----------
class JobMarketSkillGapAnalyzerSkill:
    def __init__(self, matcher: Callable = match_via_mcp):
        self._matcher = matcher

    def run(self, job_id: str, skills_with_evidence: list) -> dict:
        if not job_id or not isinstance(job_id, str):
            raise SkillInputError("job_id obligatoire.")
        if not isinstance(skills_with_evidence, list):
            raise SkillInputError("skills_with_evidence doit être une liste.")
        try:
            job, gap = self._matcher(job_id, skills_with_evidence)
        except Exception as exc:
            raise SkillUnavailableError(f"Rapprochement MCP indisponible : {exc}") from exc
        return {
            "job_id": job_id,
            "required_skills": job["required_skills"],
            "covered": gap["covered"],
            "missing": gap["missing"],
        }


# ---------- 3. Émission de la VC (appelle le service de M4) ----------
def fixture_issuer(payload: dict) -> dict:
    """Émetteur FICTIF. À remplacer par l'appel au service de M4 quand l'interface est publiée."""
    return {"credential_id": "VC-001", "status": "issued", "skill": payload["skill"]}


class W3CVerifiableCredentialMinterSkill:
    def __init__(self, issuer: Callable = fixture_issuer):
        self._issuer = issuer

    def run(self, submission_id: str, review: dict | None, holder_did: str,
            skill: str = "sql", issued_at: str | None = None) -> dict:
        if not submission_id:
            raise SkillInputError("submission_id obligatoire.")
        if not holder_did or not holder_did.startswith("did:"):
            raise SkillInputError("holder_did doit être un DID (did:...).")
        # Garde-fou : le skill refuse aussi sans revue approuvée, même si on l'appelle directement.
        if not review or review.get("decision") != "approved" or review.get("skill") != skill:
            raise SkillNotAuthorizedError(f"Pas de revue approuvée pour la compétence {skill}.")
        payload = {
            "submission_id": submission_id,
            "review_id": review.get("review_id"),
            "decision": review.get("decision"),
            "skill": skill,
            "holder_did": holder_did,
            "issued_at": issued_at,
        }
        try:
            result = self._issuer(payload)
        except PermissionError as exc:
            raise SkillNotAuthorizedError(str(exc)) from exc
        except Exception as exc:
            raise SkillUnavailableError(f"Service d'émission indisponible : {exc}") from exc
        if "credential_id" not in result:
            raise SkillUnavailableError("Réponse du service d'émission invalide.")
        return result