---
name: w3c-verifiable-credential-minter
description: Demande au service de M4 l'émission d'une attestation W3C, uniquement après une revue approuvée.
---

# W3CVerifiableCredentialMinterSkill

## Objectif
Déclencher l'émission d'une attestation pour une compétence validée par le mentor.

## Contrat
- Entrée : `submission_id`, `review` (avec `review_id`, `skill`, `decision`), `holder_did` (commence par `did:`), `skill` (par défaut `sql`).
- Garde-fou : refus (`SkillNotAuthorizedError`) sans revue approuvée pour cette compétence, même si le skill est appelé directement.
- Envoi à M4 : `submission_id`, `review_id`, `skill`, `holder_did`. Réponse attendue : au minimum `credential_id`.
- Erreurs : `SkillInputError`, `SkillNotAuthorizedError`, `SkillUnavailableError` (service injoignable ou réponse invalide).
- Pour l'instant, l'émetteur est simulé (`fixture_issuer`). Il sera remplacé par l'appel au service de M4.

## Exemple fictif
SUB-001, REV-001 approuvée pour `sql`, titulaire `did:example:stu-001`. Résultat : `credential_id` VC-001.

## Tester
`python -m pytest tests/test_skills.py -v -k minter`