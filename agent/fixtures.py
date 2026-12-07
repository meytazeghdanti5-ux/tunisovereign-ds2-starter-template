(
    'Données fictives du scénario commun Track 6 (STU-001 / SUB-001 / JOB-BI-001).\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)

JOB = {
    "job_id": "JOB-BI-001",
    "required_skills": ["python", "sql", "power_bi"],
}

# Cas de réussite : 9 tests sur 10
ASSESSMENT_SUCCESS = {
    "submission_id": "SUB-001",
    "assessment_id": "ASSESS-001",
    "job_id": "JOB-BI-001",
    "tests_passed": 9,
    "tests_total": 10,
    "ast_findings": [],
    "high_severity_count": 0,
    "skills_with_evidence": ["python", "sql"],
    "skills_to_demonstrate": ["power_bi"],
    "status": "pending_mentor_review",
}

# Cas qui bloque au seuil de 85 % : 8 tests sur 10
ASSESSMENT_BELOW_THRESHOLD = {**ASSESSMENT_SUCCESS, "tests_passed": 8}

REVIEW_APPROVED = {"review_id": "REV-001", "skill": "sql", "decision": "approved"}
REVIEW_REJECTED = {"review_id": "REV-001", "skill": "sql", "decision": "rejected"}

HOLDER_DID = "did:example:stu-001"