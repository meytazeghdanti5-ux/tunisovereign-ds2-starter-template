import grpc

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc

channel = grpc.insecure_channel("localhost:50051")
stub = pb_grpc.AssessmentServiceStub(channel)

# Cas 1 et 2 : soumissions connues
for sub in ["SUB-001", "SUB-002"]:
    r = stub.EvaluateSubmission(
        pb.EvaluationRequest(submission_id=sub, job_id="JOB-BI-001", repo_ref="demo-repo"),
        timeout=5,
    )
    print(sub, "->", r.assessment_id, f"{r.tests_passed}/{r.tests_total}",
          list(r.skills_with_evidence), "à démontrer:", list(r.skills_to_demonstrate),
          "anomalie:", r.anomaly_flag, r.status)

# Cas 3 : identifiant inconnu
try:
    stub.EvaluateSubmission(pb.EvaluationRequest(submission_id="SUB-999"), timeout=5)
except grpc.RpcError as e:
    print("SUB-999 ->", e.code(), e.details())

# Cas 4 : flux d'événements
events = [
    pb.AssessmentEvent(event_id="E1", submission_id="SUB-001", metric_type="failure_rate", value=0.1),
    pb.AssessmentEvent(event_id="E2", submission_id="SUB-001", metric_type="failure_rate", value=0.9),
]
ack = stub.StreamAssessmentEvents(iter(events), timeout=5)
print("Flux ->", ack.accepted_count, "événements, anomalie:", ack.anomaly_triggered)