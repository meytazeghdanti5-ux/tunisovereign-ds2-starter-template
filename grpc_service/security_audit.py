(
    '\n'
    "Constats de sécurité d'un dépôt Python via Bandit.\n"
    'Renvoie des constats {rule_id, severity, message, line}.\n'
    'Severity : LOW, MEDIUM ou HIGH (seul HIGH est grave).\n'
    '\n'
    "Toute situation où l'analyse n'a pas réellement eu lieu (Bandit absent, sortie\n"
    'vide ou illisible, fichiers non analysés) lève une RuntimeError : le service\n'
    'répond alors par une erreur, jamais par « 0 constat » trompeur.\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json
import subprocess
import sys
from pathlib import Path


def run_bandit(repo_dir, module: str = "bandit") -> list:
    """Lance Bandit sur un dossier approuvé et renvoie les constats.

    `module` n'est modifié que par les tests (pour simuler un Bandit absent).
    """
    cmd = [sys.executable, "-m", module, "-r", str(Path(repo_dir)), "-f", "json", "-q"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Bandit n'a pas pu être lancé : {exc}") from exc

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()

    # Bandit renvoie 1 quand il trouve des constats, mais Python renvoie aussi 1
    # quand le module est absent : on ne peut pas se fier au code seul.
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"Bandit a échoué (code {proc.returncode}) : {stderr[:200]}")
    if not stdout:
        raise RuntimeError(
            f"Bandit n'a produit aucune sortie (absent ou en échec) : {stderr[:200]}")

    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Sortie Bandit invalide : JSON illisible") from exc
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise RuntimeError("Sortie Bandit invalide : champ 'results' absent")
    if data.get("errors"):
        raise RuntimeError(
            f"Analyse Bandit incomplète : {len(data['errors'])} fichier(s) non analysé(s)")

    findings = []
    try:
        for item in data["results"]:
            findings.append({
                "rule_id": item["test_id"],
                "severity": item["issue_severity"],
                "message": item["issue_text"],
                "line": item["line_number"],
            })
    except (KeyError, TypeError) as exc:
        raise RuntimeError(f"Sortie Bandit invalide : champ manquant ({exc})") from exc
    findings.sort(key=lambda f: f["line"])
    return findings


def high_severity_count(findings) -> int:
    return sum(1 for f in findings if f["severity"] == "HIGH")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "fixtures/demo_repo"
    result = run_bandit(target)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print("constats graves (HIGH) :", high_severity_count(result))