---
name: python-ast-architecture-auditor
description: Lit le résultat d'audit de M2 (tests, constats AST, sécurité) et dit si l'évaluation bloque l'émission.
---

# PythonASTArchitectureAuditorSkill

## Objectif
Transformer le résultat d'évaluation du service gRPC (M2) en un résumé exploitable : taux de réussite, constats, blocage éventuel.

## Contrat
- Entrée : dictionnaire avec `assessment_id`, `tests_passed`, `tests_total`, `ast_findings`, `high_severity_count`.
- Sortie : `pass_rate`, `findings`, `high_severity_count`, `blocking`.
- `blocking` vaut vrai dès qu'il y a au moins un constat de sécurité de sévérité élevée.
- Erreurs : `SkillInputError` si un champ manque ou si `tests_total` n'est pas un entier positif.

## Exemple fictif
Entrée : ASSESS-001, 9 tests sur 10, aucun constat grave. Sortie : `pass_rate` 0,9, `blocking` faux.

## Tester
`python -m pytest tests/test_skills.py -v -k auditor`