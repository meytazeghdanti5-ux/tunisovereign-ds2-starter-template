# TuniSkill-DID — Diagramme de classes Django

```mermaid
classDiagram
    direction TB

    class StakeholderUser {
        username
        role
        preferred_dialect
    }

    class InternshipOffer {
        reference
        title
    }

    class Skill {
        code
        name
    }

    class ProjectSubmission {
        reference
        repository_url
        created_at
    }

    class SkillReview {
        decision
        comment
        created_at
    }

    StakeholderUser "1" -- "0..*" ProjectSubmission : dépose
    StakeholderUser "0..1" -- "0..*" ProjectSubmission : encadre
    StakeholderUser "0..*" -- "0..*" ProjectSubmission : accès recruteur
    InternshipOffer "1" -- "0..*" ProjectSubmission : offre ciblée
    InternshipOffer "0..*" -- "0..*" Skill : compétences demandées
    ProjectSubmission "1" -- "0..*" SkillReview : décisions
    Skill "1" -- "0..*" SkillReview : compétence examinée
    StakeholderUser "1" -- "0..*" SkillReview : auteur
```

## Diagramme de séquence — Dépôt, validation et consultation

```mermaid
sequenceDiagram
    actor E as Étudiante
    actor A as Administration universitaire
    actor M as Mentor
    actor R as Recruteur
    participant D as Django
    participant P as PostgreSQL

    E->>D: POST /api/submissions/ avec JWT, offre et URL
    D->>D: Vérifie le rôle étudiant et valide les données
    D->>P: Enregistre la soumission au nom de l’étudiante
    D-->>E: 201 Created avec la référence SUB-…

    A->>D: PATCH /api/submissions/{reference}/access/ avec JWT
    D->>D: Vérifie le rôle UNIVERSITY_ADMIN et les comptes choisis
    D->>P: Affecte le mentor et enregistre les accès recruteurs
    D-->>A: 200 OK avec les accès mis à jour

    M->>D: POST /api/submissions/{reference}/reviews/ avec JWT
    D->>P: Vérifie l’affectation et les règles de validation
    alt Mentor affecté et décision valide
        D->>P: Enregistre la décision SQL APPROVED
        D-->>M: 201 Created
    else Mentor non affecté
        D-->>M: 404 Not Found
    end

    R->>D: POST /graphql/ avec JWT et requête sharedSubmissions
    D->>P: Lit les dossiers partagés avec ce recruteur
    D->>P: Charge les compétences approuvées avec DataLoader
    D-->>R: Compétences validées des dossiers partagés
```