(
    '\n'
    "Service gRPC d'évaluation - TuniSkill-DID (Track 6)\n"
    'Implémente AssessmentService défini dans protos/tunisovereign.proto.\n'
    'Version 6 : analyse AST réelle (ast_audit.py), constats de sécurité réels\n'
    '(security_audit.py / Bandit) et tests exécutés pour de vrai dans un processus\n'
    "isolé (isolated_tests.py). Le flux d'événements est analysé par un modèle\n"
    'IsolationForest (anomaly_scoring.py). Seuls anomaly_score / anomaly_flag de\n'
    'EvaluateSubmission viennent encore de demo_scenario.\n'
    'Valeurs de severity : LOW, MEDIUM, HIGH (HIGH = grave).\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import subprocess
import time
from concurrent import futures
from pathlib import Path

import grpc

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc
from anomaly_scoring import AnomalyDetector, analyse_events
from ast_audit import analyze_file
from isolated_tests import run_isolated_tests
from security_audit import run_bandit

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"

# Seules les références approuvées sont acceptées (jamais un chemin libre).
APPROVED_REPOS = {
    "demo-repo": FIXTURES_DIR / "demo_repo",
    "demo-repo-risky": FIXTURES_DIR / "demo_repo_risky",
    "demo-repo-hostile": FIXTURES_DIR / "demo_repo_hostile",
}
DEFAULT_REPO = "demo-repo"

# Le scénario « bloqué » évalue une autre version du code de l'étudiante (8/10 réel).
BLOCKED_VARIANT = FIXTURES_DIR / "demo_repo_blocked"

# Les tests d'évaluation appartiennent à l'évaluateur : un dossier par offre.
TESTS_ROOT = FIXTURES_DIR / "assessment_tests"
EVAL_TIMEOUT_S = 5

# Compétences demandées par chaque offre.
JOB_REQUIREMENTS = {"JOB-BI-001": ["python", "sql", "power_bi"]}
DEFAULT_JOB = "JOB-BI-001"

DEFAULT_SCENARIO = "success_9_10"
SCENARIOS = {
    "success_9_10": {"anomaly_score": 0.12, "anomaly_flag": False},
    "blocked_8_10": {"anomaly_score": 0.71, "anomaly_flag": True},
}


def audit_repo(repo_dir: Path):
    """Analyse tous les fichiers .py du dépôt et fusionne les résultats."""
    findings = []
    skills = []
    for py_file in sorted(repo_dir.rglob("*.py")):
        result = analyze_file(str(py_file))
        findings.extend(result["ast_findings"])
        for skill in result["skills_with_evidence"]:
            if skill not in skills:
                skills.append(skill)
    return findings, skills


class AssessmentServicer(pb_grpc.AssessmentServiceServicer):

    def __init__(self, detector):
        self.detector = detector

    def EvaluateSubmission(self, request, context):
        if not request.submission_id:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          "submission_id est obligatoire")

        scenario_name = request.demo_scenario or DEFAULT_SCENARIO
        data = SCENARIOS.get(scenario_name)
        if data is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          f"Scénario inconnu : {scenario_name}")

        repo_ref = request.repo_ref or DEFAULT_REPO
        repo_dir = APPROVED_REPOS.get(repo_ref)
        if repo_dir is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          f"Dépôt non approuvé : {repo_ref}")

        job_id = request.job_id or DEFAULT_JOB
        required = JOB_REQUIREMENTS.get(job_id)
        if required is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          f"Offre inconnue : {job_id}")

        # Scénario « bloqué » : on évalue la version du code qui échoue à 8/10.
        if repo_ref == DEFAULT_REPO and scenario_name == "blocked_8_10":
            repo_dir = BLOCKED_VARIANT

        try:
            findings, skills = audit_repo(repo_dir)
            security = run_bandit(repo_dir)
        except (OSError, SyntaxError, RuntimeError, subprocess.TimeoutExpired) as exc:
            context.abort(grpc.StatusCode.INTERNAL,
                          f"Analyse impossible : {exc}")

        tests = run_isolated_tests(repo_dir, TESTS_ROOT / job_id, EVAL_TIMEOUT_S)
        if tests["status"] == "timeout":
            context.abort(grpc.StatusCode.DEADLINE_EXCEEDED,
                          f"Délai d'évaluation dépassé ({EVAL_TIMEOUT_S} s) : processus arrêté")
        if tests["status"] != "completed":
            context.abort(grpc.StatusCode.INTERNAL,
                          "Exécution isolée des tests impossible")

        to_demonstrate = [s for s in required if s not in skills]
        suffix = request.submission_id.removeprefix("SUB-")

        return pb.EvaluationResponse(
            assessment_id=f"ASSESS-{suffix}",
            submission_id=request.submission_id,
            job_id=job_id,
            tests_passed=tests["passed"],
            tests_total=tests["total"],
            ast_findings=[pb.AstFinding(**f) for f in findings],
            security_findings=[pb.SecurityFinding(**f) for f in security],
            skills_with_evidence=skills,
            skills_to_demonstrate=to_demonstrate,
            anomaly_score=data["anomaly_score"],
            anomaly_flag=data["anomaly_flag"],
            status="completed",
        )

    def StreamAssessmentEvents(self, request_iterator, context):
        accepted, triggered, thread_id = analyse_events(request_iterator, self.detector)
        return pb.IngestAck(
            accepted_count=accepted,
            anomaly_triggered=triggered,
            agent_thread_id=thread_id,
        )


def serve(port: int = 50051):
    detector = AnomalyDetector.trained()
    print("[TuniSkill-DID gRPC] Détecteur d'anomalies prêt (IsolationForest, graine 42).")
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    pb_grpc.add_AssessmentServiceServicer_to_server(AssessmentServicer(detector), server)
    server.add_insecure_port(f"[::]:{port}")
    print(f"[TuniSkill-DID gRPC] Service d'évaluation sur le port {port}...")
    server.start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()