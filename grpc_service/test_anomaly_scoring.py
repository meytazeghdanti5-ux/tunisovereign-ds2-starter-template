(
    '\n'
    "Tests du détecteur d'anomalies du flux.\n"
    'Usage :  python grpc_service/test_anomaly_scoring.py -v\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anomaly_scoring import AnomalyDetector, analyse_events  # noqa: E402
from anomaly_model import evaluate, predict_anomalies  # noqa: E402
from assessment_simulator import generate_history  # noqa: E402

DETECTOR = AnomalyDetector.trained()


def ev(metric, value, region="Tunis", ts="2026-12-05T08:00", sub="SUB-1"):
    return SimpleNamespace(metric_type=metric, value=value, region=region,
                           iso_timestamp=ts, submission_id=sub)


def full_sample(failure, duration, submissions, region="Tunis", ts="2026-12-05T08:00"):
    return [ev("failure_rate", failure, region, ts), ev("duration_s", duration, region, ts),
            ev("submissions", submissions, region, ts)]


class TestAnomalyScoring(unittest.TestCase):

    def test_normal_sample_is_not_anomalous(self):
        accepted, triggered, thread = analyse_events(full_sample(0.12, 42, 18), DETECTOR)
        self.assertEqual((accepted, triggered, thread), (3, False, ""))

    def test_long_duration_is_detected_without_the_simple_rule(self):
        accepted, triggered, thread = analyse_events(full_sample(0.12, 170, 18, "Sfax"), DETECTOR)
        self.assertTrue(triggered)
        self.assertEqual(thread, "grpc-auto-Sfax-2026-12-05T08:00")

    def test_failure_spike_is_detected(self):
        self.assertTrue(analyse_events(full_sample(0.7, 42, 18), DETECTOR)[1])

    def test_legacy_event_without_region_uses_fallback_rule(self):
        events = [ev("failure_rate", 0.1, region="", ts="", sub="SUB-1"),
                  ev("failure_rate", 0.9, region="", ts="", sub="SUB-1")]
        accepted, triggered, thread = analyse_events(events, DETECTOR)
        self.assertEqual((accepted, triggered, thread), (2, True, "grpc-auto-SUB-1-2"))

    def test_incomplete_sample_falls_back_to_rule(self):
        self.assertFalse(analyse_events([ev("failure_rate", 0.2)], DETECTOR)[1])
        self.assertTrue(analyse_events([ev("failure_rate", 0.8)], DETECTOR)[1])

    def test_two_anomalies_get_distinct_thread_ids(self):
        first = analyse_events(full_sample(0.12, 170, 18, "Sfax", "2026-12-05T08:00"), DETECTOR)[2]
        second = analyse_events(full_sample(0.12, 170, 18, "Sfax", "2026-12-05T12:00"), DETECTOR)[2]
        self.assertNotEqual(first, second)

    def test_empty_stream(self):
        self.assertEqual(analyse_events([], DETECTOR), (0, False, ""))

    def test_server_model_matches_documented_results(self):
        """Le modèle du serveur doit reproduire docs/ml_results.md (F1 test = 0,970)."""
        test = generate_history("2026-12-14", 60, 0.08, 42 + 1000)
        metrics = evaluate(test["is_anomaly"], predict_anomalies(DETECTOR.model, test))
        self.assertAlmostEqual(metrics["f1"], 0.970, places=3)

    def test_two_trainings_give_same_decisions(self):
        other = AnomalyDetector.trained()
        for failure, duration, submissions in [(0.12, 42, 18), (0.12, 170, 18), (0.7, 42, 18)]:
            sample = {"failure_rate": failure, "duration_s": duration, "submissions": submissions}
            self.assertEqual(DETECTOR.is_anomaly(sample), other.is_anomaly(sample))


if __name__ == "__main__":
    unittest.main()