(
    '\n'
    "Exécution isolée des tests d'évaluation.\n"
    '\n'
    "Mesures d'isolement :\n"
    "  1. processus séparé, lancé avec `python -I` (variables d'environnement et\n"
    '     répertoire utilisateur ignorés) ;\n'
    "  2. copie temporaire du code (le dépôt approuvé n'est jamais modifié) et\n"
    '     suppression du dossier temporaire à la fin ;\n'
    "  3. environnement vidé : aucun secret du serveur n'est transmis ;\n"
    '  4. délai maximum strict : le processus est tué au-delà ;\n'
    '  5. réseau bloqué par un garde-fou logiciel + limites CPU/fichier (Linux).\n'
    'La barrière réseau réelle est assurée par le conteneur (réseau désactivé).\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHILD = Path(__file__).resolve().parent / "isolated_child.py"
DEFAULT_TIMEOUT = 10  # secondes


def minimal_env() -> dict:
    """Environnement vide, sauf ce dont Python a besoin pour démarrer sous Windows."""
    env = {"PYTHONIOENCODING": "utf-8"}
    if os.environ.get("SYSTEMROOT"):
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return env


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def run_isolated_tests(repo_dir, tests_dir, timeout: int = DEFAULT_TIMEOUT) -> dict:
    """Renvoie {status, total, passed, duration_s, output} ; status = completed | timeout | error."""
    work = Path(tempfile.mkdtemp(prefix="eval_"))
    started = time.time()
    try:
        shutil.copytree(repo_dir, work / "code",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(tests_dir, work / "tests",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        cmd = [sys.executable, "-I", str(CHILD), str(work), str(timeout + 1)]
        try:
            proc = subprocess.run(cmd, cwd=work / "code", env=minimal_env(),
                                  capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            return {"status": "timeout", "total": 0, "passed": 0,
                    "duration_s": round(time.time() - started, 2),
                    "output": _text(exc.stdout)}

        output = _text(proc.stdout)
        for line in reversed(output.splitlines()):
            if line.startswith("RESULT:"):
                data = json.loads(line[len("RESULT:"):])
                return {"status": "completed", "total": data["total"],
                        "passed": data["passed"],
                        "duration_s": round(time.time() - started, 2),
                        "output": output}
        return {"status": "error", "total": 0, "passed": 0,
                "duration_s": round(time.time() - started, 2),
                "output": output + _text(proc.stderr)}
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent / "fixtures"
    tests = base / "assessment_tests" / "JOB-BI-001"
    for name in ["demo_repo", "demo_repo_blocked"]:
        r = run_isolated_tests(base / name, tests)
        print(f"{name}: {r['passed']}/{r['total']}  statut={r['status']}  durée={r['duration_s']} s")