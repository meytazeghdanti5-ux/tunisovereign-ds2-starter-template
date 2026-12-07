(
    'Serveur FastMCP Track 6 : exigences des offres (resource) et rapprochement des preuves (tool).\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("SkillGraphMCP")

JOBS = {
    "JOB-BI-001": {
        "title": "Stage Business Intelligence",
        "required_skills": ["python", "sql", "power_bi"],
    },
}

SKILL_CATALOG = {
    "python": "Programmation Python (structure, tests)",
    "sql": "Requêtes SQL (jointures, agrégations)",
    "power_bi": "Tableaux de bord Power BI",
}


@mcp.resource("skills://catalog")
def skill_catalog() -> str:
    """Catalogue des compétences connues."""
    return json.dumps(SKILL_CATALOG)


@mcp.resource("skills://job/{job_id}")
def job_requirements(job_id: str) -> str:
    """Exigences d'une offre de stage."""
    job = JOBS.get(job_id)
    if job is None:
        raise ValueError(f"Offre inconnue : {job_id}")
    return json.dumps({"job_id": job_id, **job})


@mcp.tool()
def match_evidence(job_id: str, skills_with_evidence: list[str]) -> dict:
    """Rapproche les compétences avec preuves des exigences de l'offre."""
    job = JOBS.get(job_id)
    if job is None:
        raise ValueError(f"Offre inconnue : {job_id}")
    have = {s.strip().lower() for s in skills_with_evidence}
    required = job["required_skills"]
    return {
        "job_id": job_id,
        "covered": [s for s in required if s in have],
        "missing": [s for s in required if s not in have],
    }


if __name__ == "__main__":
    mcp.run()  # transport stdio