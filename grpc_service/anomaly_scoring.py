(
    '\n'
    "Détecteur d'anomalies pour le flux d'événements (IsolationForest).\n"
    '\n'
    'Le modèle est entraîné au démarrage du serveur à partir du simulateur (graine\n'
    'fixe) : aucun fichier de modèle à transporter, résultat reproductible. Si\n'
    "l'entraînement échoue, le serveur ne démarre pas (pas de repli silencieux).\n"
    '\n'
    "Un « échantillon » est l'ensemble des 3 mesures d'une même région à un même\n"
    'instant : failure_rate, duration_s, submissions. Les événements qui ne peuvent\n'
    'pas former un échantillon complet (région ou horodatage absent, mesure\n'
    'manquante) sont jugés par une règle simple de repli : failure_rate > 0,5.\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import sys
from pathlib import Path

SIMULATOR_DIR = Path(__file__).resolve().parent.parent / "simulator"
sys.path.insert(0, str(SIMULATOR_DIR))

import pandas as pd  # noqa: E402
from anomaly_model import FEATURES, train_model  # noqa: E402
from assessment_simulator import generate_history  # noqa: E402

TRAIN_START, TRAIN_DAYS, TRAIN_ANOMALY_RATIO, TRAIN_SEED = "2026-03-01", 120, 0.08, 42
FALLBACK_FAILURE_RATE = 0.5


class AnomalyDetector:
    def __init__(self, model):
        self.model = model

    @classmethod
    def trained(cls):
        """Même jeu d'entraînement que docs/ml_results.md (graine 42)."""
        train = generate_history(TRAIN_START, TRAIN_DAYS, TRAIN_ANOMALY_RATIO, TRAIN_SEED)
        return cls(train_model(train))

    def is_anomaly(self, sample: dict) -> bool:
        row = pd.DataFrame([{name: float(sample[name]) for name in FEATURES}])
        return bool(self.model.predict(row)[0] == -1)


def analyse_events(events, detector: AnomalyDetector):
    """Analyse un flux d'événements. Renvoie (accepted, anomaly_triggered, thread_id)."""
    accepted = 0
    groups = {}   # (region, horodatage) -> {"first": n, "values": {mesure: valeur}}
    hits = []     # (numéro du premier événement concerné, identifiant de fil)

    for event in events:
        accepted += 1
        if event.region and event.iso_timestamp and event.metric_type in FEATURES:
            key = (event.region, event.iso_timestamp)
            group = groups.setdefault(key, {"first": accepted, "values": {}})
            group["values"][event.metric_type] = event.value
        elif event.metric_type == "failure_rate" and event.value > FALLBACK_FAILURE_RATE:
            who = event.submission_id or event.region or "event"
            hits.append((accepted, f"grpc-auto-{who}-{accepted}"))

    for (region, timestamp), group in groups.items():
        values = group["values"]
        if all(name in values for name in FEATURES):
            triggered = detector.is_anomaly(values)
        else:
            triggered = values.get("failure_rate", 0.0) > FALLBACK_FAILURE_RATE
        if triggered:
            # Région + horodatage : un identifiant de fil distinct par anomalie.
            hits.append((group["first"], f"grpc-auto-{region}-{timestamp}"))

    if not hits:
        return accepted, False, ""
    return accepted, True, min(hits)[1]