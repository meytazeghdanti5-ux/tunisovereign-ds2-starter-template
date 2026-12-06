# Évaluation isolée et flux d'événements (M2)

Cette page décrit ce que fait le service gRPC d'évaluation, ce qui est **réel**, ce qui est **simulé**, et ce que l'isolement garantit ou non.

## 1. Chaîne d'évaluation (`EvaluateSubmission`)

1. Validation de la requête : `submission_id` obligatoire, scénario connu, dépôt approuvé (jamais un chemin libre), offre connue.
2. Analyse AST réelle (`ast_audit.py`) : fonctions, complexité cyclomatique, requêtes SQL, compétences prouvées.
3. Constats de sécurité réels (`security_audit.py`, Bandit) : `LOW`, `MEDIUM`, `HIGH` (seul `HIGH` est grave). Si Bandit est absent ou si sa sortie est vide ou illisible, le service répond par une erreur, jamais par « 0 constat ».
4. Exécution des tests d'évaluation dans un processus isolé (`isolated_tests.py`).
5. Réponse : `tests_passed` / `tests_total`, constats, compétences prouvées et à démontrer, statut `completed`.

Les 10 tests appartiennent à l'**évaluateur** (`fixtures/assessment_tests/JOB-BI-001/`), pas à l'étudiante : elle ne peut pas les modifier.

## 2. Ce qui est réel, ce qui est simulé

| Élément | Statut |
|---|---|
| Analyse AST, constats Bandit | réels, calculés sur le code du dépôt de démo |
| `tests_passed` / `tests_total` | réels : 9/10 sur `demo_repo`, 8/10 sur `demo_repo_blocked` (scénario `blocked_8_10`) |
| `skills_to_demonstrate` | calculé : compétences de l'offre moins compétences prouvées |
| Jugement du flux d'événements | réel : modèle IsolationForest (section 5) |
| `anomaly_score` / `anomaly_flag` de `EvaluateSubmission` | **simulés** : valeurs fixes selon `demo_scenario` (0,12 ou 0,71). Une évaluation isolée n'a pas de contexte de région, donc le modèle n'a rien à juger |
| Dépôts d'étudiantes | fictifs (`fixtures/`) |

## 3. Isolement des tests

Mesures appliquées à chaque exécution :

1. **Processus séparé**, lancé avec `python -I` (variables d'environnement et répertoire utilisateur ignorés).
2. **Copie jetable** du code dans un dossier temporaire, supprimé à la fin : le dépôt approuvé n'est jamais modifié.
3. **Environnement vidé** : aucun secret du serveur n'est transmis.
4. **Délai maximum strict** (5 s dans le serveur) : au-delà, le processus est tué.
5. **Garde-fou réseau** (création de socket refusée) et, sous Linux/macOS, limites CPU et taille de fichier.

### Preuve

`python grpc_service/isolation_proof.py` exécute un dépôt **hostile** (`fixtures/demo_repo_hostile/`) qui lit un faux secret, tente une connexion réseau, écrit un fichier et boucle sans fin. Cinq vérifications, toutes `OK` :

| # | Garantie vérifiée | Constat |
|---|---|---|
| 1 | délai maximum respecté | boucle infinie tuée après 3 s |
| 2 | secret du serveur non transmis | le code hostile voit `SECRET=None` |
| 3 | accès réseau refusé | `NET=blocked:PermissionError` |
| 4 | dépôt approuvé non modifié | aucun fichier créé dans `fixtures/` |
| 5 | dossier temporaire supprimé | aucun dossier `eval_*` restant |

### Limites (à dire clairement)

- Ce n'est **pas un bac à sable complet**. Un code malveillant plus habile (écriture avec un chemin **absolu**, attaque système) n'est pas arrêté par un simple processus.
- Le blocage réseau est un **garde-fou logiciel** : il empêche les accès involontaires, pas une attaque déterminée.
- Les limites CPU et fichier n'existent **pas sous Windows** (la sortie le signale : `no-rlimit`).
- La **vraie barrière** doit venir du conteneur Docker : réseau coupé ou sans accès Internet, système de fichiers en lecture seule avec un `tmpfs` sur `/tmp`, limite mémoire.

## 4. Codes d'erreur gRPC

| Code | Cas |
|---|---|
| `INVALID_ARGUMENT` | `submission_id` vide, scénario inconnu, dépôt non approuvé, offre inconnue |
| `INTERNAL` | analyse impossible (Bandit absent, sortie invalide, fichiers non analysés) ou exécution isolée impossible |
| `DEADLINE_EXCEEDED` | le code de l'étudiante dépasse le délai maximum (5 s) : processus arrêté |
| `UNAVAILABLE` | service injoignable (côté client) |

Dans tous ces cas, **aucun assessment** n'est renvoyé : l'appelant décide du statut du dossier.

## 5. Flux d'événements (`StreamAssessmentEvents`)

Un **échantillon** est l'ensemble de 3 mesures d'une même région au même instant : `failure_rate`, `duration_s`, `submissions` (même `region` et même `iso_timestamp`). Le modèle IsolationForest le juge.

- Le modèle est **entraîné au démarrage** du serveur à partir du simulateur (graine 42, mêmes données que `docs/ml_results.md`) : aucun fichier de modèle à transporter, résultat reproductible. Si l'entraînement échoue, le serveur **refuse de démarrer** plutôt que de répondre « pas d'anomalie » à tort.
- Un test vérifie que ce modèle reproduit le F1 documenté (0,970 sur le jeu de test).
- Les événements qui ne forment pas un échantillon complet (région ou horodatage absent, mesure manquante) sont jugés par une **règle de repli** : `failure_rate > 0,5`.
- Le modèle détecte ce que la règle ne voit pas : une durée 4 fois trop longue avec un taux d'échec normal est repérée par le modèle seul.
- La réponse utilise les champs existants (`accepted_count`, `anomaly_triggered`, `agent_thread_id`) : le contrat n'a pas changé.

## 6. Vérifier

```powershell
python grpc_service/test_security_audit.py -v     # 9 tests
python grpc_service/test_anomaly_scoring.py -v   # 8 tests
python grpc_service/isolation_proof.py           # 5 garanties OK
python grpc_service/server.py                    # terminal 1
python grpc_service/test_client.py               # terminal 2 : 15 lignes
```

## 7. Limites et améliorations possibles

- Données et dépôts **fictifs** : c'est une validation du pipeline.
- Brancher le score d'anomalie de `EvaluateSubmission` sur le contexte régional (nécessite un champ `region` dans la requête).
- Remplacer le garde-fou logiciel par un vrai conteneur d'exécution par évaluation.
- Signer les événements du flux (`signature_hmac`) et vérifier la signature.