(
    'Contexte progressif : à chaque étape, on ne charge que la fiche SKILL.md utile.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent / "skills"

STEP_SKILLS = {
    "audit": "python_ast_architecture_auditor",
    "compare": "job_market_skill_gap_analyzer",
    "issue": "w3c_verifiable_credential_minter",
}


def instructions_for(step: str) -> str | None:
    folder = STEP_SKILLS.get(step)
    if folder is None:
        return None
    path = SKILLS_DIR / folder / "SKILL.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def context_line(step: str) -> str:
    text = instructions_for(step)
    if text is None:
        return f"contexte: étape {step} -> aucune instruction trouvée"
    return f"contexte: étape {step} -> SKILL.md de {STEP_SKILLS[step]} chargé ({len(text)} caractères)"