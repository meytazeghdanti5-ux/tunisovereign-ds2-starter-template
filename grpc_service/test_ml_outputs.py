(
    '\n'
    'Vérifie le fichier versionné lu par le dashboard : fixtures/ml_outputs.json.\n'
    'Il doit être valide, complet et cohérent avec les résultats documentés.\n'
    'Usage :  python grpc_service/test_ml_outputs.py -v\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "simulator"))
from anomaly_model import evaluate  # noqa: E402

PATH = Path(__file__).resolve().parent.parent / "fixtures" / "ml_outputs.json"
DATA = json.loads(PATH.read_text(encoding="utf-8"))
POINTS = DATA["points"]
METRICS = DATA["metrics"]
POINT_KEYS = {"date", "region", "value", "forecast", "anomaly", "injected",
              "duration_s", "submissions", "thread_id"}


class TestMlOutputs(unittest.TestCase):

    def test_structure(self):
        self.assertEqual(set(DATA), {"metrics", "points"})
        for point in POINTS:
            self.assertEqual(set(point), POINT_KEYS)

    def test_size_and_regions(self):
        self.assertEqual(len(POINTS), 1440)
        self.assertEqual({p["region"] for p in POINTS},
                         {"Tunis", "Sfax", "Sousse", "Kairouan"})

    def test_forecast_is_missing_only_at_the_start_of_each_region(self):
        self.assertEqual(sum(p["forecast"] is None for p in POINTS), 4 * METRICS["window"])

    def test_metrics_match_the_points(self):
        recomputed = evaluate([p["injected"] for p in POINTS], [p["anomaly"] for p in POINTS])
        self.assertAlmostEqual(METRICS["precision"], recomputed["precision"], places=3)
        self.assertAlmostEqual(METRICS["recall"], recomputed["recall"], places=3)
        self.assertAlmostEqual(METRICS["f1"], recomputed["f1"], places=3)
        self.assertEqual(METRICS["n_detected"], sum(p["anomaly"] for p in POINTS))
        self.assertEqual(METRICS["n_injected"], sum(p["injected"] for p in POINTS))

    def test_documented_results(self):
        """Mêmes chiffres que docs/ml_results.md."""
        self.assertEqual(METRICS["f1"], 0.970)
        self.assertEqual(METRICS["mae_normal"], 0.0279)

    def test_thread_id_only_for_anomalies_and_unique(self):
        flagged = [p for p in POINTS if p["anomaly"]]
        self.assertTrue(all(p["thread_id"] for p in flagged))
        self.assertTrue(all(p["thread_id"] == "" for p in POINTS if not p["anomaly"]))
        ids = [p["thread_id"] for p in flagged]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()