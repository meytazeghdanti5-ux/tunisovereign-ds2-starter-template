---
name: job-market-skill-gap-analyzer
description: Compare les compétences avec preuves aux exigences d'une offre via le serveur MCP SkillGraphMCP.
---

# JobMarketSkillGapAnalyzerSkill

## Objectif
Dire quelles compétences de l'offre sont couvertes par des preuves et lesquelles restent à démontrer.

## Contrat
- Entrée : `job_id` (texte non vide) et `skills_with_evidence` (liste).
- Appel : resource `skills://job/{job_id}` puis tool `match_evidence` du serveur `SkillGraphMCP`.
- Sortie : `required_skills`, `covered`, `missing`.
- Erreurs : `SkillInputError` (entrée invalide), `SkillUnavailableError` (serveur MCP injoignable ou offre inconnue).

## Exemple fictif
JOB-BI-001 demande `python`, `sql`, `power_bi`. Preuves : `python`, `sql`. Résultat : `power_bi` reste à démontrer.

## Tester
`python -m pytest tests/test_skills.py tests/test_mcp.py -v`