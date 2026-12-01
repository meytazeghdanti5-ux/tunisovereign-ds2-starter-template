# AGENTS.md : parcours de l'agent TuniSkill-DID (Track 6)

Propriétaire : membre 3. Ce fichier décrit le flux commun et renvoie vers les fiches de chaque skill.

## Flux

1. **audit** : lit l'évaluation de M2. Fiche : `agent/skills/python_ast_architecture_auditor/SKILL.md`.
2. **compare** : rapproche preuves et offre via MCP. Fiche : `agent/skills/job_market_skill_gap_analyzer/SKILL.md`.
   - Si le seuil de 85 % ou la sécurité échoue : retour direct à « demande de preuves », sans solliciter le mentor.
3. **ask_question** : formule la question d'oral et l'explication en darja (LLM, avec repli sur texte fixe).
4. **await_review** : pause jusqu'à la revue du mentor. Reprise avec le même `thread_id`. Une revue vide ramène à la pause.
5. **decide_node** : applique la règle d'émission (`agent/state.py`).
6. **issue** : émission de l'attestation. Fiche : `agent/skills/w3c_verifiable_credential_minter/SKILL.md`.

## Règles non négociables

- Le LLM reformule, il ne décide jamais. L'émission dépend uniquement de `decide()`.
- Aucune émission sans revue du mentor validant `sql`, taux de réussite d'au moins 85 % et aucun constat grave.
- Données de démo fictives uniquement. Aucun secret dans le dépôt.

## Contexte progressif

À chaque étape, le graphe charge seulement la fiche du skill concerné (`agent/context.py`) et l'écrit dans la trace.

## Commandes

- Tests : `python -m pytest -v`
- Démo des trois cas : `python -m agent.demo`
## Interface pour Django et le dashboard

```python
from agent.service import start_case, get_case, resume_case

start_case(assessment)                  # lance le parcours ; s'arrête en attente du mentor
get_case("SUB-001")                     # état courant (pour le dashboard)
resume_case("SUB-001", {"review_id": "REV-001", "skill": "sql", "decision": "approved"})
```

- Le dossier est identifié par `submission_id` (le `thread_id` est `case-<submission_id>`).
- `assessment` contient : submission_id, assessment_id, job_id, tests_passed, tests_total, ast_findings, high_severity_count, skills_with_evidence.
- `decision` vaut `approved` ou `rejected`.
- Retour : status (`waiting_review`, `issue` ou `request_more_evidence`), credential_id, oral_question, explanation_darja, gap_report, trace.
- Erreurs : `ValueError` (données invalides), `CaseNotFoundError`, `CaseStateError`.
- Prérequis : `DATABASE_URL` définie, et la racine du dépôt dans le `PYTHONPATH`.
- Appeler depuis du code **synchrone** (vue Django classique) : l'appel MCP utilise `asyncio.run`, qui échoue dans une vue asynchrone.