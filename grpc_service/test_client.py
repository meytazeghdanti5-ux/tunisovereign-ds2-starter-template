"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import grpc

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc

channel = grpc.insecure_channel("localhost:50051")
stub = pb_grpc.AssessmentServiceStub(channel)

# Cas 1 à 3 : références SUB-... libres, scénario choisi séparément
cas = [
    ("SUB-001", "success_9_10"),
    ("SUB-A1B2C3", "blocked_8_10"),
    ("SUB-A1B2C3", ""),  # scénario par défaut
]
for sub, scenario in cas:
    r = stub.EvaluateSubmission(
        pb.EvaluationRequest(submission_id=sub, job_id="JOB-BI-001",
                             repo_ref="demo-repo", demo_scenario=scenario),
        timeout=30,
    )
    print(sub, f"[{scenario or 'défaut'}]", "->", r.assessment_id,
          f"{r.tests_passed}/{r.tests_total}", list(r.skills_with_evidence),
          "à démontrer:", list(r.skills_to_demonstrate),
          "anomalie:", r.anomaly_flag, r.status)

# Cas 4 : constats AST réels
print("constats AST ->", [(f.kind, f.name, f.line, f.complexity) for f in r.ast_findings])

# Cas 4b : constats de sécurité (dépôt normal puis dépôt risqué)
print("sécurité demo-repo ->", len(r.security_findings), "constat(s)")
r2 = stub.EvaluateSubmission(
    pb.EvaluationRequest(submission_id="SUB-RISK", job_id="JOB-BI-001",
                         repo_ref="demo-repo-risky"), timeout=30)
print("sécurité demo-repo-risky ->",
      [(f.rule_id, f.severity, f.line) for f in r2.security_findings],
      "HIGH:", sum(1 for f in r2.security_findings if f.severity == "HIGH"))
print("compétences demo-repo-risky ->", list(r2.skills_with_evidence),
      "à démontrer:", list(r2.skills_to_demonstrate),
      f"tests: {r2.tests_passed}/{r2.tests_total}")

# Cas 5 : scénario inconnu
try:
    stub.EvaluateSubmission(
        pb.EvaluationRequest(submission_id="SUB-001", demo_scenario="nimporte_quoi"), timeout=5)
except grpc.RpcError as e:
    print("scénario inconnu ->", e.code(), e.details())

# Cas 6 : submission_id vide
try:
    stub.EvaluateSubmission(pb.EvaluationRequest(submission_id=""), timeout=5)
except grpc.RpcError as e:
    print("submission vide ->", e.code(), e.details())

# Cas 7 : dépôt non approuvé (tentative de chemin libre)
try:
    stub.EvaluateSubmission(
        pb.EvaluationRequest(submission_id="SUB-001", repo_ref="../../etc"), timeout=5)
except grpc.RpcError as e:
    print("dépôt non approuvé ->", e.code(), e.details())

# Cas 8 : code hostile (boucle infinie) -> délai d'évaluation dépassé
try:
    stub.EvaluateSubmission(
        pb.EvaluationRequest(submission_id="SUB-HOSTILE", repo_ref="demo-repo-hostile"),
        timeout=30)
except grpc.RpcError as e:
    print("code hostile ->", e.code(), e.details())

# Cas 9 : service indisponible (mauvais port)
dead = pb_grpc.AssessmentServiceStub(grpc.insecure_channel("localhost:59999"))
try:
    dead.EvaluateSubmission(pb.EvaluationRequest(submission_id="SUB-001"), timeout=3)
except grpc.RpcError as e:
    print("service indisponible ->", e.code())

# Cas 10 : flux sans région ni horodatage -> règle simple de repli (taux d'échec > 0,5)
events = [
    pb.AssessmentEvent(event_id="E1", submission_id="SUB-001", metric_type="failure_rate", value=0.1),
    pb.AssessmentEvent(event_id="E2", submission_id="SUB-001", metric_type="failure_rate", value=0.9),
]
ack = stub.StreamAssessmentEvents(iter(events), timeout=5)
print("Flux (règle de repli) ->", ack.accepted_count, "événements, anomalie:", ack.anomaly_triggered)


def sample(region, ts, failure, duration, submissions):
    """Un échantillon complet : les 3 mesures d'une région à un instant."""
    return [
        pb.AssessmentEvent(event_id=f"{ts}-f", region=region, iso_timestamp=ts,
                           metric_type="failure_rate", value=failure),
        pb.AssessmentEvent(event_id=f"{ts}-d", region=region, iso_timestamp=ts,
                           metric_type="duration_s", value=duration),
        pb.AssessmentEvent(event_id=f"{ts}-s", region=region, iso_timestamp=ts,
                           metric_type="submissions", value=submissions),
    ]


# Cas 11 : échantillon normal -> pas d'anomalie
ack = stub.StreamAssessmentEvents(iter(sample("Tunis", "2026-12-05T08:00", 0.12, 42, 18)), timeout=5)
print("Flux ML normal ->", ack.accepted_count, "événements, anomalie:", ack.anomaly_triggered)

# Cas 12 : durée 4 fois trop longue, taux d'échec normal -> la règle simple ne verrait rien
ack = stub.StreamAssessmentEvents(iter(sample("Sfax", "2026-12-05T12:00", 0.12, 170, 18)), timeout=5)
print("Flux ML durée anormale ->", ack.accepted_count, "événements, anomalie:",
      ack.anomaly_triggered, ack.agent_thread_id)