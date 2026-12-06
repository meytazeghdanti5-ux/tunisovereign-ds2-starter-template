# Interfaces Track 6 : TuniSkill-DID (partie attestation et ancrage, M4)

Ce document fixe les formats échangés entre M1 (Django), M3 (agent) et M4 (attestation et blockchain).
Rédigé par M4. M1 et M3 relisent leurs parties et corrigent si besoin.

## 1. Parcours

M1 (dossier `ProjectSubmission`) → M3 (agent, revue du mentor) → M4 `issue_and_anchor` → résultat → M1 (champ `credential`) → M5 (dashboard).

Un seul appel côté M3 : `issue_and_anchor(request, review)`. M4 émet la VC puis ancre son empreinte.

## 2. Identifiants (DID)

- Format : `did:key` avec une clé Ed25519, soit 56 caractères commençant par `did:key:z6Mk`.
- Le `holder_did` (étudiant) est créé en amont (Django le conserve sur le compte étudiant) et transmis à l'agent au démarrage du dossier.
- L'émetteur est l'université. Sa clé de démonstration est dérivée de la variable `ISSUER_SEED` (valeur par défaut non secrète, réservée à la démo).
- Exemple holder (étudiant fictif STU-001) : `did:key:z6MkqHWfqaTBJgfq4itqBbkok7SJEQ1rnurUWTH4hvSfBB6e`
- Exemple issuer : `did:key:z6Mkh2mAdJHh6sUDd2meKWAoUzwk2QWKM8goHnwdyuXk16T9`

## 3. Entrée de `issue_and_anchor`

```python
request = {
    "submission_id": "SUB-001",
    "review_id": "REV-001",
    "skill": "sql",
    "holder_did": "did:key:z6Mk...",
    "credential_id": "VC-SUB-001",   # convention : VC-<submission_id>
}
review = {
    "review_id": "REV-001",
    "submission_id": "SUB-001",
    "skill": "sql",
    "decision": "validated",         # M3 convertit APPROVED en validated
}
```

Paramètre optionnel : `issued_at` (ISO 8601, ex. `2026-12-05T10:00:00Z`). Recommandé : passer une date fixe (par exemple celle de la décision du mentor). Avec la même date, une ré-émission redonne exactement la même VC et la même empreinte.

## 4. Règles d'émission

L'émission est refusée (`PermissionError`) si :
- `review.decision` n'est pas `validated`,
- `review_id`, `submission_id` ou `skill` diffèrent entre `request` et `review`.

## 5. Sortie de `issue_and_anchor`

```json
{
  "status": "anchored",
  "credential_id": "VC-SUB-001",
  "vc": { "...": "voir section 6" },
  "credential_hash": "0x...",
  "tx_hash": "0x...",
  "block_number": 7,
  "chain_id": 31337,
  "contract_address": "0x..."
}
```

- `status` : `anchored` (nouvelle émission) ou `already_anchored` (rejeu avec le même `credential_id`).
- En cas de `already_anchored`, `vc` vaut `null` : M1 conserve la VC déjà stockée dans `VerifiableCredential.vc` et ne l'écrase pas.
- Le résultat est sérialisable en JSON. Côté Django, `ProjectSubmission.credential` pointe vers le modèle `VerifiableCredential` : la VC est stockée dans `VerifiableCredential.vc`, et les champs du reçu (`status`, `credential_hash`, `tx_hash`, `block_number`, `chain_id`, `contract_address`) dans des champs séparés.

## 6. Attestation (VC) : exemple

```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "id": "VC-001",
  "type": ["VerifiableCredential", "SkillCredential"],
  "issuer": "did:key:z6Mkh2mAdJHh6sUDd2meKWAoUzwk2QWKM8goHnwdyuXk16T9",
  "issuanceDate": "2026-12-01T10:00:00Z",
  "credentialSubject": {
    "id": "did:key:z6MkqHWfqaTBJgfq4itqBbkok7SJEQ1rnurUWTH4hvSfBB6e",
    "skill": "sql"
  },
  "proof": {
    "type": "Ed25519Signature",
    "created": "2026-12-01T10:00:00Z",
    "verificationMethod": "did:key:z6Mkh2mAdJHh6sUDd2meKWAoUzwk2QWKM8goHnwdyuXk16T9",
    "proofValue": "h8iy2XTOzTBCVH8E-RydXB2OXTOx-PRsEU8gH6Kgag0RWqXN72O4-aT2-aO-PDfTgvA0plYw6BvCJvFs5V0iDw"
  }
}
```

Empreinte de cet exemple : `0xdd6f3498d33210d9359336b7582c6ab4b2ff8409dbfee044aa5bf407eb1c82e0`

## 7. Empreinte et ancrage

- Signature : Ed25519 sur le JSON canonique de la VC sans `proof` (clés triées, sans espaces).
- Empreinte : SHA-256 du JSON canonique de la VC complète, preuve incluse.
- Sur la chaîne, seuls l'empreinte et le `credential_id` sont enregistrés. Aucune donnée d'identité n'est on-chain.
- Contrat `TuniSovereignLedger` : seuls les émetteurs autorisés peuvent ancrer. Il refuse deux fois la même empreinte ou le même `credential_id`.

## 8. Rejeu (nouvelle tentative après panne)

Un second appel pour le même `credential_id` ne crée pas de seconde transaction : il renvoie `already_anchored` avec le même `tx_hash`. Si deux appels partent exactement en même temps, le second reçoit une erreur du contrat (« Credential id already anchored ») : relancer une fois.

## 9. Vérification

`verify_credential(vc, address, trusted_issuers=None)` contrôle dans l'ordre : la signature, l'émetteur reconnu, puis la présence de l'empreinte recalculée sur la chaîne. Elle renvoie :

```json
{"valid": true, "reason": "signature valide et empreinte ancree",
 "tx_hash": "0x...", "chain_id": 31337, "block_number": 7}
```

Raisons d'échec : signature invalide (VC modifiée), émetteur non reconnu, empreinte non ancrée, chaîne injoignable.
Recommandation : passer `trusted_issuers` (ensemble de DID d'émetteurs reconnus), sinon tout émetteur est accepté.

## 10. Erreurs à gérer côté appelant

| Erreur | Cause |
|---|---|
| `PermissionError` | revue non validée, ou identifiants différents |
| `ChainUnavailable` | RPC injoignable, ou `LEDGER_ADDRESS` non défini |
| exception du contrat | `Unauthorized issuer`, `Credential id already anchored` |

## 11. Configuration

| Variable | Rôle | Valeur en démo |
|---|---|---|
| `WEB3_RPC_URL` | adresse du nœud | `http://localhost:8545` (Anvil, chainId 31337) |
| `LEDGER_ADDRESS` | adresse du contrat déployé | affichée par la commande ci-dessous |
| `ISSUER_SEED` | clé de l'émetteur (optionnelle) | valeur de démo par défaut |

Déploiement (Anvil démarré) : `python -m contracts.web3_zk_client deploy`. La commande affiche la ligne `$env:LEDGER_ADDRESS = "0x..."` à exécuter dans PowerShell. L'adresse change à chaque redémarrage d'Anvil.

Dépendances : `cryptography`, `web3`, `py-solc-x` (dans `requirements.txt`).

**Recréer la démo après réinitialisation d'Anvil** : relancer `anvil`, déployer le contrat avec `python -m contracts.web3_zk_client deploy`, copier la ligne `$env:LEDGER_ADDRESS = "0x..."` dans le terminal, puis relancer le parcours. Les attestations déjà émises restent valides, mais ne sont plus retrouvées sur la nouvelle chaîne : il faut les ré-ancrer.

**Docker** : lancer Anvil avec `--host 0.0.0.0` et mettre `WEB3_RPC_URL=http://anvil:8545` (nom du service Compose). Aucune clé privée n'est nécessaire : le client utilise le premier compte débloqué d'Anvil. Sur un Anvil neuf, le premier déploiement donne toujours l'adresse `0x5FbDB2315678afecb367f032d93F642f64180aa3`. Le compilateur Solidity est téléchargé au premier lancement : l'installer dans l'image avec `python -c "import solcx; solcx.install_solc('0.8.28')"`.

## 12. Limites connues

- La signature porte sur un JSON canonique simple, pas sur la canonicalisation JSON-LD complète (URDNA2015) du standard W3C.
- L'étudiant ne signe rien : seule l'université signe, et le DID de l'étudiant sert d'identifiant.
- Le format du `holder_did` n'est pas contrôlé par le module d'émission : l'agent M3 exige un identifiant commençant par `did:`.
- La clé de l'émetteur par défaut est une clé de démonstration non secrète.
- L'ancrage est un engagement par empreinte, pas une preuve à divulgation nulle : il prouve qu'une VC exacte a été enregistrée par un émetteur autorisé, pas que la compétence est réelle (c'est la validation du mentor qui le garantit).
- Anvil est une chaîne locale : elle est réinitialisée à chaque redémarrage.