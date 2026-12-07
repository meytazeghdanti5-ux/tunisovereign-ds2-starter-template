# TuniSkill-DID — Track 6

**Autonomous University-to-Industry Skills-Mismatch Auditor & W3C Verifiable Credential Marketplace**

DS2 — Année universitaire 2026–2027
Institut Supérieur de Gestion de Tunis — Université de Tunis

## 1. Présentation du projet

TuniSkill-DID est une plateforme intelligente permettant de rapprocher les compétences pratiques des étudiants des exigences du marché du travail.

Elle combine l'évaluation automatisée des projets informatiques, l'intelligence artificielle agentique, la validation pédagogique et les attestations numériques vérifiables sur blockchain.

## 2. Contributrices

- Mey Tazeghdanti
- Fatma Wahabi Zahra
- Donia Njeh
- Emna Sassi
- Sarra Rmadi

**Enseignant et coordinateur :** Chaouki Bayoudhi.

Le projet repose sur le starter template académique TuniSovereign-AI, conservé dans `README.original.md`.

## 3. Fonctionnalités

### Espace étudiant

- Inscription, authentification JWT et identité DID.
- Consultation des offres de stage.
- Soumission de projets GitHub.
- Consultation des évaluations et des écarts de compétences.
- Assistant IA textuel et vocal en darja tunisienne.
- Consultation, téléchargement JSON et vérification des attestations.
- Gestion et révocation du consentement de partage.

### Espace administrateur universitaire

- Supervision des soumissions.
- Attribution des mentors.
- Consultation des événements.

### Espace mentor

- Consultation des dossiers attribués.
- Analyse des résultats et des preuves.
- Validation ou refus des compétences.
- Enregistrement des commentaires pédagogiques.

### Espace recruteur

- Consultation des dossiers autorisés par les étudiants.
- Accès aux compétences validées via GraphQL.
- Vérification des attestations numériques.
- Suppression de l'accès après révocation du consentement.

## 4. Architecture technique

| Composant | Technologies |
|---|---|
| Interface utilisateur | Streamlit, Plotly |
| Backend | Django 6, Django REST Framework |
| Authentification | SimpleJWT, RBAC |
| API recruteur | Strawberry GraphQL, DataLoader |
| Évaluation technique | gRPC, Protocol Buffers, AST |
| Machine Learning | IsolationForest, prévision glissante |
| Agent intelligent | LangGraph |
| Outils agentiques | FastMCP |
| Intelligence artificielle | Gemini, Ollama |
| Transcription locale | Whisper |
| Base de données | PostgreSQL |
| Services complémentaires | Redis |
| Blockchain | Solidity, Foundry Anvil, Web3.py |
| Attestations | W3C VC, DID, Ed25519, SHA-256 |
| Automatisation | n8n, Telegram, Gmail |
| Déploiement | Docker Compose |

### Flux architectural

```mermaid
flowchart TD
    UI[Streamlit] --> API[Django REST et JWT]
    UI --> GQL[GraphQL]
    API --> DB[(PostgreSQL)]
    GQL --> DB
    API --> GRPC[Service gRPC]
    GRPC --> AST[Analyse AST et tests]
    GRPC --> ML[Machine Learning]
    API --> AG[Agent LangGraph]
    AG --> MCP[FastMCP et Skills]
    AG --> DB
    AG --> VC[Attestation W3C signée]
    VC --> BC[Blockchain Anvil]
    API --> N8N[n8n]
    N8N --> TG[Telegram]
    N8N --> GM[Gmail]
    UI --> AI[Assistant Gemini ou Ollama]
```

## 5. Skills du Track 6

- `PythonASTArchitectureAuditorSkill`
- `JobMarketSkillGapAnalyzerSkill`
- `W3CVerifiableCredentialMinterSkill`

L'agent analyse les preuves, identifie les écarts de compétences et orchestre le processus d'émission. La décision pédagogique reste sous la responsabilité du mentor.

## 6. Scénario de démonstration

L'étudiant soumet un projet pour l'offre `JOB-BI-001`, qui exige Python, SQL et Power BI.

| Élément | Résultat |
|---|---|
| Tests réussis | 9/10 |
| Score | 90 % |
| Seuil d'admissibilité | 85 % |
| Preuves relevées | Python, SQL |
| Compétence à démontrer | Power BI |
| Validation pédagogique | SQL |
| Attestation | Émise après validation |

L'étudiant peut ensuite partager son dossier avec un recruteur et retirer cette autorisation.

Un second scénario obtient 8/10, soit 80 %. Il reste bloqué sous le seuil d'admissibilité et ne permet pas l'émission d'une attestation.

Les évaluations utilisent des dépôts et scénarios de test prédéfinis.

## 7. Installation

### Prérequis

- Git.
- Docker Desktop.
- Docker Compose.
- Connexion Internet pour télécharger les images, les dépendances et les modèles nécessaires.

### Configuration

Depuis la racine du dépôt, dans PowerShell :

```powershell
Copy-Item .env.example .env
```

Configurer les variables locales dans `.env`, notamment :

- `DJANGO_SECRET_KEY`
- `POSTGRES_PASSWORD`
- `DEMO_PASSWORD`
- `LLM_PROVIDER`
- `VOICE_PROVIDER`
- `LEDGER_ADDRESS`

Le fichier `.env` ne doit jamais être publié sur GitHub.

### Démarrage

```powershell
docker compose up -d --build --wait
docker compose ps -a
```

Le démarrage prévoit les migrations Django, l'initialisation des comptes de démonstration, le téléchargement du modèle Ollama et la vérification ou le déploiement initial du contrat blockchain.

L'installation entièrement neuve n'a pas encore été validée de bout en bout.

### Services accessibles

| Service | Adresse |
|---|---|
| Streamlit | http://localhost:8501 |
| Django | http://localhost:8000 |
| GraphQL | http://localhost:8000/graphql/ |
| n8n | http://localhost:5678 |
| Anvil RPC | http://localhost:8545 |

## 8. Comptes de démonstration

| Identifiant | Rôle |
|---|---|
| `demo_student` | Étudiant |
| `demo_university_admin` | Administrateur |
| `demo_mentor` | Mentor |
| `demo_recruiter` | Recruteur |

Le mot de passe commun correspond à la variable locale `DEMO_PASSWORD`.

Un étudiant peut également créer son propre compte depuis l'interface.

## 9. Assistant IA en darja

### Configuration locale

```env
LLM_PROVIDER=ollama
OLLAMA_URL=http://ollama:11434
OLLAMA_MODEL=llama3.2:1b
STT_PROVIDER=local
VOICE_PROVIDER=local
```

### Configuration Gemini

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
VOICE_PROVIDER=gemini
STT_PROVIDER=local
```

Renseigner une clé Gemini personnelle pour activer ce mode.

L'assistant permet de poser directement une question au microphone. Il explique les compétences acquises et les preuves manquantes en darja tunisienne.

En cas d'échec du traitement audio Gemini, un mécanisme de repli local est prévu.

Le mode cloud est réservé aux données fictives de démonstration. Il ne constitue pas une garantie de souveraineté des données.

## 10. Attestations et blockchain

Le processus d'émission comprend :

1. Évaluation technique admissible.
2. Validation pédagogique par le mentor.
3. Génération de l'attestation W3C VC.
4. Signature numérique Ed25519.
5. Calcul de l'empreinte SHA-256.
6. Ancrage sur la blockchain Anvil.
7. Enregistrement du reçu de transaction.
8. Vérification depuis les espaces étudiant et recruteur.

La blockchain locale utilise le Chain ID `31337`.

Les attestations peuvent être téléchargées au format JSON. Leur vérification contrôle la signature et l'empreinte ancrée.

La persistance de l'état Anvil est configurée dans Docker Compose.

## 11. Consentement et confidentialité

L'étudiant contrôle les recruteurs autorisés à consulter son dossier.

Les autorisations sont vérifiées côté backend. La révocation retire l'accès du recruteur sans supprimer l'attestation de son titulaire.

L'administrateur ne peut pas accorder le consentement à la place de l'étudiant.

## 12. Automatisation n8n

Les workflows sont disponibles dans le dossier `workflows/`.

### Ingestion planifiée

Le workflow `ingestion_planifiee.json` récupère des observations de la Banque mondiale et les transmet au backend Django.

Configurer les identifiants locaux de l'administrateur dans n8n avant activation.

### Notifications

Le workflow d'alerte reçoit les événements d'évaluation depuis Django.

Les notifications Telegram et Gmail ont été testées lors de l'intégration locale.

Les identifiants Telegram et Gmail doivent être configurés dans n8n. Ils ne sont pas inclus dans le dépôt.

## 13. Tableau de bord analytique

Le tableau de démonstration comprend :

- Indicateurs de performance.
- Écarts de compétences.
- Cartographie des offres par gouvernorat.
- Détection des anomalies.
- Prévision du taux d'échec.
- Traces de l'agent.
- Démonstration de vérification des attestations.
- Flux SSE réservé aux administrateurs.

Les résultats ML affichés proviennent de données synthétiques de test.

## 14. Structure du dépôt

```text
backend/       Backend Django et API
agent/         Agent LangGraph, skills et assistant IA
grpc_service/  Évaluation technique et Machine Learning
protos/        Contrats Protocol Buffers
mcp_server/    Serveur FastMCP
contracts/     Blockchain et attestations
dashboard/     Interface Streamlit
workflows/     Automatisations n8n
fixtures/      Données et scénarios de test
scripts/       Scripts d'initialisation
tests/         Tests automatisés
docker-compose.yml
Dockerfile
.env.example
README.md
```

## 15. Validation et tests

| Domaine | Résultat |
|---|---|
| Suite principale pytest | 74 réussis, 2 ignorés |
| Tests des permissions Django | 13 réussis |
| Tests unitaires gRPC et ML | 29 réussis |
| Repli vocal | 5 réussis |
| Persistance LangGraph | Testée |
| Ancrage blockchain | Testé |
| Persistance Anvil | Testée localement |
| Intégration Gemini | Testée |
| Notifications Telegram et Gmail | Testées |
| Parcours des quatre rôles | Validé localement |

Les tests du modèle ML utilisent des données synthétiques. Le F1 obtenu est d'environ 0,97 sur le jeu de test concerné.

Le parcours utilisateur complet a été vérifié avec un nouveau compte étudiant : inscription, soumission, évaluation, assistant vocal, attribution du mentor, validation SQL, attestation, partage et révocation.

## 16. Limites et perspectives

TuniSkill-DID est un prototype académique.

- L'évaluation GitHub utilise des scénarios prédéfinis et ne constitue pas un audit universel de dépôts arbitraires.
- Les données ML sont synthétiques.
- La blockchain est locale et destinée à la démonstration.
- Gemini nécessite une connexion Internet et une clé API.
- Les identifiants n8n doivent être configurés localement.
- L'installation entièrement neuve reste à valider.
- Les optimisations avancées de sécurité et le durcissement pour la production restent des perspectives.

## 17. Arrêt de la plateforme

```powershell
docker compose stop
```

Ne pas utiliser `docker compose down -v` si les données PostgreSQL, les attestations, les workflows et les modèles doivent être conservés.

## 18. Livraison académique

**Date limite : 8 décembre 2026 à 23:59, heure de Tunis.**

Le rendu comprend :

- Code source complet.
- Docker Compose et README.
- Présentation PowerPoint et PDF.
- Diagrammes UML et architecture.
- Matrices de comparaison.
- Résultats des évaluations.
- Vidéo de démonstration de 5 à 10 minutes.

Adresse de remise : homework.isg@gmail.com.

## Remerciements

Projet réalisé dans le cadre du DS2 d'AI Engineering and Software Architecture in the Era of AI and AI Agents, sous la coordination de Chaouki Bayoudhi, à l'ISG Tunis.