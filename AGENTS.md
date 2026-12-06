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
from agent.service import start_case, get_case, resume_case, retry_case

start_case(assessment)                  # lance le parcours ; s'arrête en attente du mentor
get_case("SUB-001")                     # état courant (pour le dashboard)
resume_case("SUB-001", {"review_id": "REV-001", "skill": "sql", "decision": "APPROVED"})
retry_case("SUB-001")                   # relance l'émission si le statut est issue_pending (service M4 indisponible)
```

- Le dossier est identifié par `submission_id` (le `thread_id` est `case-<submission_id>`).
- `assessment` contient : submission_id, assessment_id, job_id, tests_passed, tests_total, ast_findings, high_severity_count, skills_with_evidence.
- `review` contient `review_id`, `skill` (par exemple `sql`) et `decision` : `APPROVED` ou `REJECTED` (format de M1, insensible à la casse ; `validated` accepté aussi). Champ optionnel `reviewed_at` (date de la décision, `2026-12-05T10:00:00Z`) : sert de date à la VC, stable d'une tentative à l'autre.
- `holder_did` (optionnel, doit commencer par `did:`) : DID de démo par défaut.
- Retour : status (`waiting_review`, `issue`, `request_more_evidence` ou `issue_pending`), credential_id, credential (résultat complet de l'émission : status, vc, credential_hash, tx_hash, block_number, chain_id), holder_did, oral_question, explanation_darja, gap_report, trace.
- Statut d'émission : `anchored`, `already_anchored` (rejeu : `vc` vaut alors `None`, la VC déjà stockée est conservée) ou `issued_not_anchored`.
- Erreurs : `ValueError` (données invalides), `CaseNotFoundError`, `CaseStateError`. Si le service d'émission est indisponible, `resume_case` lève `SkillUnavailableError` et le dossier reste en `issue_pending` : appeler `retry_case`.
- Prérequis : `DATABASE_URL` définie, et la racine du dépôt dans le `PYTHONPATH`.
- Appeler depuis du code **synchrone** (vue Django classique) : l'appel MCP utilise `asyncio.run`, qui échoue dans une vue asynchrone.
- Émetteur : `VC_ISSUER=fixture` (défaut, simulé), `m4` (signature + ancrage via `issue_and_anchor` de M4 ; exige `LEDGER_ADDRESS`, optionnel `WEB3_RPC_URL`) ou `m4_signed` (signature seule, sans blockchain).
