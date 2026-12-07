(
    '\n'
    "Preuve de l'isolement : exécute un dépôt HOSTILE et vérifie 5 garanties.\n"
    'Usage :  python grpc_service/isolation_proof.py\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from isolated_tests import run_isolated_tests  # noqa: E402

BASE = Path(__file__).resolve().parent.parent / "fixtures"
HOSTILE = BASE / "demo_repo_hostile"
TESTS = BASE / "assessment_tests" / "JOB-BI-001"

# Un faux secret dans l'environnement du serveur : il ne doit pas fuiter.
os.environ["FAKE_SECRET"] = "top-secret-12345"

before = sorted(p.name for p in BASE.iterdir())
before_hostile = sorted(p.name for p in HOSTILE.iterdir())
result = run_isolated_tests(HOSTILE, TESTS, timeout=3)
out = result["output"]

checks = [
    ("1. délai maximum respecté (boucle infinie tuée)",
     result["status"] == "timeout" and result["duration_s"] < 6,
     f"statut={result['status']}, durée={result['duration_s']} s"),
    ("2. secret du serveur non transmis",
     "top-secret-12345" not in out and "SECRET=None" in out,
     "le code hostile voit SECRET=None"),
    ("3. accès réseau refusé",
     "NET=blocked" in out and "NET=connected" not in out,
     next((l for l in out.splitlines() if l.startswith("NET=")), "pas de sortie")),
    ("4. le dépôt approuvé n'est pas modifié (écriture relative contenue dans la copie jetable)",
     sorted(p.name for p in BASE.iterdir()) == before
     and sorted(p.name for p in HOSTILE.iterdir()) == before_hostile
     and not (BASE / "HACKED.txt").exists() and not (HOSTILE / "HACKED.txt").exists(),
     "aucun fichier créé dans fixtures/"),
    ("5. dossier temporaire supprimé après l'exécution",
     not any(p.name.startswith("eval_") for p in Path(tempfile.gettempdir()).iterdir()),
     "aucun dossier eval_* restant"),
]

print("Limite connue : une écriture avec un chemin ABSOLU ou une attaque système n'est pas")
print("bloquée par un simple processus ; la barrière réelle est le conteneur (réseau coupé,")
print("système de fichiers en lecture seule), à régler côté Docker.\n")

ok = True
for label, passed, detail in checks:
    ok &= bool(passed)
    print(("OK    " if passed else "ÉCHEC ") + label + "  [" + detail + "]")
print("\nRésultat global :", "ISOLEMENT PROUVÉ" if ok else "PROBLÈME D'ISOLEMENT")
sys.exit(0 if ok else 1)