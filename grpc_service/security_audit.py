"""
Constats de sécurité d'un dépôt Python via Bandit.
Renvoie des constats {rule_id, severity, message, line}.
Severity : LOW, MEDIUM ou HIGH (seul HIGH est grave).
"""
import json
import subprocess
import sys
from pathlib import Path


def run_bandit(repo_dir) -> list:
    """Lance Bandit sur un dossier approuvé et renvoie les constats."""
    cmd = [sys.executable, "-m", "bandit", "-r", str(Path(repo_dir)), "-f", "json", "-q"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    # Bandit renvoie le code 1 quand il trouve des constats : ce n'est pas une erreur.
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"Bandit a échoué : {proc.stderr.strip()[:200]}")
    data = json.loads(proc.stdout or "{}")
    findings = []
    for item in data.get("results", []):
        findings.append({
            "rule_id": item["test_id"],
            "severity": item["issue_severity"],
            "message": item["issue_text"],
            "line": item["line_number"],
        })
    findings.sort(key=lambda f: f["line"])
    return findings


def high_severity_count(findings) -> int:
    return sum(1 for f in findings if f["severity"] == "HIGH")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "fixtures/demo_repo"
    result = run_bandit(target)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print("constats graves (HIGH) :", high_severity_count(result))