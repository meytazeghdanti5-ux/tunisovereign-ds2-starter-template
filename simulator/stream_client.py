(
    '\n'
    "Client de flux : envoie l'historique simulé au service gRPC et recueille les\n"
    "anomalies détectées, ainsi que la prévision glissante du taux d'échec.\n"
    '\n'
    "Pour chaque ligne de l'historique (une région à un instant), le client envoie\n"
    '3 événements (failure_rate, duration_s, submissions) au flux gRPC\n'
    'StreamAssessmentEvents. Le serveur répond par un accusé : `anomaly_triggered`\n'
    "dit si le modèle IsolationForest juge l'échantillon anormal. Le contrat gRPC\n"
    "ne renvoie qu'un accusé par flux, d'où un flux court par échantillon pour\n"
    'connaître le verdict de chaque région.\n'
    '\n'
    'Sorties :\n'
    '  - data/ml_outputs.csv   : tableau complet (non versionné) ;\n'
    '  - data/ml_outputs.json  : même contenu pour le dashboard (non versionné par défaut).\n'
    'Le fichier versionné lu par le dashboard est généré volontairement avec :\n'
    '    python simulator/stream_client.py --json-out fixtures/ml_outputs.json\n'
    '\n'
    'Usage :\n'
    '    python simulator/stream_client.py --limit 200          # essai rapide\n'
    '    python simulator/stream_client.py                      # historique de test complet\n'
    '    python simulator/stream_client.py --delay 0.05         # défilement visible (vidéo)\n'
    '    python simulator/stream_client.py --json-out fixtures/ml_outputs.json   # fichier du dashboard\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import argparse
import json
import sys
import time
from pathlib import Path

import grpc
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "grpc_service"))
sys.path.insert(0, str(ROOT / "simulator"))

import tunisovereign_pb2 as pb  # noqa: E402
import tunisovereign_pb2_grpc as pb_grpc  # noqa: E402
from anomaly_model import evaluate  # noqa: E402
from failure_forecast import WINDOW, add_forecasts  # noqa: E402

METRICS = ["failure_rate", "duration_s", "submissions"]


def sample_events(row, number: int):
    """Les 3 événements d'un échantillon : même région, même horodatage."""
    stamp = row.timestamp.isoformat()
    return [
        pb.AssessmentEvent(event_id=f"EVT-{number}-{metric}", region=row.region,
                           iso_timestamp=stamp, metric_type=metric,
                           value=float(getattr(row, metric)))
        for metric in METRICS
    ]


def build_points(history: pd.DataFrame) -> list:
    """Un point par région et par instant, au format lu par le dashboard."""
    points = []
    for row in history.itertuples(index=False):
        forecast = None if pd.isna(row.forecast_failure_rate) \
            else round(float(row.forecast_failure_rate), 4)
        points.append({
            "date": row.timestamp.isoformat(),
            "region": row.region,
            "value": round(float(row.failure_rate), 4),
            "forecast": forecast,
            "anomaly": bool(row.anomaly_detected),
            "injected": bool(row.is_anomaly),
            "duration_s": round(float(row.duration_s), 2),
            "submissions": int(row.submissions),
            "thread_id": row.thread_id,
        })
    return points


def write_json(path, metrics: dict, mae_normal: float, window: int, source: str, points: list):
    """JSON valide, un point par ligne (lisible et facile à comparer dans Git)."""
    header = {
        "source": source,
        "window": window,
        "n_points": len(points),
        "n_detected": sum(p["anomaly"] for p in points),
        "n_injected": sum(p["injected"] for p in points),
        "precision": round(metrics["precision"], 3),
        "recall": round(metrics["recall"], 3),
        "f1": round(metrics["f1"], 3),
        "mae_normal": round(mae_normal, 4),
    }
    lines = ["{", '"metrics": ' + json.dumps(header, allow_nan=False) + ",", '"points": [']
    for index, point in enumerate(points):
        comma = "," if index < len(points) - 1 else ""
        lines.append(json.dumps(point, ensure_ascii=False, allow_nan=False) + comma)
    lines += ["]", "}"]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/history_test.csv")
    parser.add_argument("--server", default="localhost:50051")
    parser.add_argument("--limit", type=int, default=0, help="0 = tout l'historique")
    parser.add_argument("--delay", type=float, default=0.0, help="pause entre échantillons (s)")
    parser.add_argument("--window", type=int, default=WINDOW)
    parser.add_argument("--out", default="data/ml_outputs.csv")
    parser.add_argument("--json-out", default="data/ml_outputs.json",
                        help="fichier JSON pour le dashboard (fixtures/ml_outputs.json pour la version versionnée)")
    args = parser.parse_args()

    history = pd.read_csv(args.input, parse_dates=["timestamp"])
    if args.limit:
        history = history.head(args.limit)
    history = history.reset_index(drop=True)

    stub = pb_grpc.AssessmentServiceStub(grpc.insecure_channel(args.server))
    detected, threads = [], []
    started = time.time()
    try:
        for number, row in enumerate(history.itertuples(index=False), start=1):
            ack = stub.StreamAssessmentEvents(iter(sample_events(row, number)), timeout=5)
            detected.append(int(ack.anomaly_triggered))
            threads.append(ack.agent_thread_id)
            if ack.anomaly_triggered:
                print(f"ANOMALIE  {row.region:<9} {row.timestamp}  échec={row.failure_rate:.2f}  "
                      f"durée={row.duration_s:.0f}s  fil={ack.agent_thread_id}")
            if args.delay:
                time.sleep(args.delay)
    except grpc.RpcError as exc:
        print(f"Service gRPC injoignable ou en erreur ({exc.code()}). "
              f"Lance d'abord : python grpc_service/server.py")
        sys.exit(2)

    history["anomaly_detected"] = detected
    history["thread_id"] = threads
    forecast = add_forecasts(history, args.window)
    history["forecast_failure_rate"] = forecast["forecast_median"]
    history["forecast_error"] = (history["failure_rate"] - history["forecast_failure_rate"]).abs()

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    history.to_csv(args.out, index=False)

    metrics = evaluate(history["is_anomaly"], history["anomaly_detected"])
    normal = history[history["is_anomaly"] == 0].dropna(subset=["forecast_error"])
    print(f"\n{len(history)} échantillons envoyés en {time.time() - started:.1f} s "
          f"({int(history['anomaly_detected'].sum())} anomalies détectées, "
          f"{int(history['is_anomaly'].sum())} injectées)")
    print(f"Détection de bout en bout : précision={metrics['precision']:.3f}  "
          f"rappel={metrics['recall']:.3f}  F1={metrics['f1']:.3f}  "
          f"(VP={metrics['tp']} FP={metrics['fp']} FN={metrics['fn']} VN={metrics['tn']})")
    print(f"Prévision glissante (fenêtre {args.window}) : erreur moyenne sur points normaux = "
          f"{normal['forecast_error'].mean():.4f}")
    write_json(args.json_out, metrics, float(normal["forecast_error"].mean()),
               args.window, Path(args.input).name, build_points(history))
    print(f"Résultats écrits dans {args.out} et {args.json_out}")


if __name__ == "__main__":
    main()