# Rejouer la démo Django de TuniSkill-DID

## Préparer la base locale

Depuis la racine du dépôt, avec les dépendances installées et PostgreSQL démarré, configure `.env` à partir de `.env.example` avec ta connexion locale et une clé Django propre à ton environnement. Puis lance dans PowerShell :

```powershell
.\.venv\Scripts\python.exe backend\manage.py migrate
.\.venv\Scripts\python.exe backend\manage.py seed_tuniskill_demo
```

La commande prépare l’offre `JOB-BI-001` et ses trois compétences : Python, SQL et Power BI. Pour connecter les quatre comptes de démo, définis un mot de passe local pour chacun :

```powershell
.\.venv\Scripts\python.exe backend\manage.py changepassword demo_student
.\.venv\Scripts\python.exe backend\manage.py changepassword demo_university_admin
.\.venv\Scripts\python.exe backend\manage.py changepassword demo_mentor
.\.venv\Scripts\python.exe backend\manage.py changepassword demo_recruiter
```

Démarre le serveur avec `.\.venv\Scripts\python.exe backend\manage.py runserver`.

## Rejouer le parcours

Pour chaque compte, envoie son `username` et son `password` à `POST /api/token/`. Utilise son jeton `access` dans l’en-tête `Authorization: Bearer <jeton>` des requêtes suivantes.

| Compte | Requête | Corps et résultat attendu |
|---|---|---|
| `demo_student` | `GET /api/offers/` | Retrouve `JOB-BI-001` et les trois compétences. |
| `demo_student` | `POST /api/submissions/` | `{"offer":"JOB-BI-001","repository_url":"https://github.com/example/demo-project"}` → `201`. Copie la `reference` générée pour les deux étapes suivantes. |
| `demo_university_admin` | `PATCH /api/submissions/<reference>/access/` | `{"mentor":"demo_mentor","authorized_recruiters":["demo_recruiter"]}` → `200`. |
| `demo_mentor` | `POST /api/submissions/<reference>/reviews/` | `{"skill":"sql","decision":"APPROVED","comment":"Explication de LEFT JOIN vérifiée."}` → `201`. |
| `demo_student` | `GET /api/submissions/` | Retrouve le dépôt avec la décision SQL dans `skill_reviews`. |
| `demo_recruiter` | `POST /graphql/` | `{"query":"{ sharedSubmissions { reference validatedSkills { code name } } }"}` → retrouve SQL sur le dossier partagé. |

L’URL du dépôt est une valeur fictive pour la démo du socle Django. Utilise une nouvelle soumission pour rejouer la validation depuis le début : chaque compétence ne peut recevoir qu’une décision par dossier.