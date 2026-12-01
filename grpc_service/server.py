"""
Service gRPC d'évaluation - TuniSkill-DID (Track 6)
Implémente AssessmentService défini dans protos/tunisovereign.proto.
Version 1 : résultats fictifs (fixtures). L'analyse AST réelle viendra ensuite.
"""
import time
from concurrent import futures

import grpc

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc

# Résultats fictifs : SUB-001 = scénario de réussite, SUB-002 = cas bloqué à 8/10
FIXTURES = {
    "SUB-001": {"assessment_id": "ASSESS-001", "tests_passed": 9,
                "anomaly_score": 0.12, "anomaly_flag": False},
    "SUB-002": {"assessment_id": "ASSESS-002", "tests_passed": 8,
                "anomaly_score": 0.71, "anomaly_flag": True},
}


class AssessmentServicer(pb_grpc.AssessmentServiceServicer):

    def EvaluateSubmission(self, request, context):
        data = FIXTURES.get(request.submission_id)
        if data is None:
            context.abort(grpc.StatusCode.NOT_FOUND,
                          f"Soumission inconnue : {request.submission_id}")

        return pb.EvaluationResponse(
            assessment_id=data["assessment_id"],
            submission_id=request.submission_id,
            job_id=request.job_id,
            tests_passed=data["tests_passed"],
            tests_total=10,
            ast_findings=[
                pb.AstFinding(kind="function", name="load_data", line=3, complexity=2),
                pb.AstFinding(kind="sql_query", name="LEFT JOIN students/grades", line=12, complexity=1),
            ],
            security_findings=[
                pb.SecurityFinding(rule_id="B101", severity="LOW",
                                   message="assert utilisé", line=20),
            ],
            skills_with_evidence=["python", "sql"],
            skills_to_demonstrate=["power_bi"],
            anomaly_score=data["anomaly_score"],
            anomaly_flag=data["anomaly_flag"],
            status="pending_mentor_review",
        )

    def StreamAssessmentEvents(self, request_iterator, context):
        accepted = 0
        anomaly_triggered = False
        thread_id = ""
        for event in request_iterator:
            accepted += 1
            if event.metric_type == "failure_rate" and event.value > 0.5:
                anomaly_triggered = True
                thread_id = f"grpc-auto-{event.submission_id}-{accepted}"
        return pb.IngestAck(
            accepted_count=accepted,
            anomaly_triggered=anomaly_triggered,
            agent_thread_id=thread_id,
        )


def serve(port: int = 50051):
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    pb_grpc.add_AssessmentServiceServicer_to_server(AssessmentServicer(), server)
    server.add_insecure_port(f"[::]:{port}")
    print(f"[TuniSkill-DID gRPC] Service d'évaluation sur le port {port}...")
    server.start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()