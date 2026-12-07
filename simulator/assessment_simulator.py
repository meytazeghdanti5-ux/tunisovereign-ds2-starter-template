(
    '\n'
    "Simulateur d'historique d'évaluations - TuniSkill-DID (Track 6).\n"
    '\n'
    "Génère des données synthétiques horodatées : taux d'échec et durée des\n"
    'évaluations par région tunisienne, avec des variations réalistes\n'
    '(heure, week-end, période universitaire) et des anomalies injectées\n'
    'et étiquetées. Tout est reproductible grâce à une graine (--seed).\n'
    '\n'
    'Usage :\n'
    '    python simulator/assessment_simulator.py\n'
    '    python simulator/assessment_simulator.py --anomaly-ratio 0.15 --seed 7\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

REGIONS = ["Tunis", "Sfax", "Sousse", "Kairouan"]

# Périodes d'examens (mois) : plus de soumissions, plus d'échecs, évaluations plus lentes.
EXAM_MONTHS = {1, 5, 6}


def generate_history(start: str, n_days: int, anomaly_ratio: float = 0.08,
                     seed: int = 42) -> pd.DataFrame:
    """Une ligne toutes les 4 heures, pour chaque région."""
    rng = np.random.default_rng(seed)
    stamps = pd.date_range(start=start, periods=n_days * 6, freq="4h")

    rows = []
    for ts in stamps:
        exam = ts.month in EXAM_MONTHS

        weekend = ts.day_of_week >= 5
        night = ts.hour < 6
        for region in REGIONS:
            failure = 0.10 + (0.08 if exam else 0.0) + (0.02 if night else 0.0)
            failure += rng.normal(0, 0.03)
            duration = 40 + (12 if exam else 0) + (-6 if weekend else 0)
            duration += rng.normal(0, 5)
            submissions = int(rng.poisson(30 if exam else 18) * (0.4 if weekend else 1.0))
            rows.append({
                "timestamp": ts,
                "region": region,
                "submissions": submissions,
                "failure_rate": float(np.clip(failure, 0.0, 1.0)),
                "duration_s": float(max(5.0, duration)),
                "is_anomaly": 0,
                "anomaly_type": "",
            })

    df = pd.DataFrame(rows)

    # Injection d'anomalies étiquetées
    n_anomalies = int(round(len(df) * anomaly_ratio))
    chosen = rng.choice(len(df), size=n_anomalies, replace=False)
    for i in chosen:
        if rng.random() < 0.5:
            df.loc[i, "failure_rate"] = float(min(1.0, df.loc[i, "failure_rate"] + rng.uniform(0.35, 0.60)))
            df.loc[i, "anomaly_type"] = "failure_spike"
        else:
            df.loc[i, "duration_s"] = float(df.loc[i, "duration_s"] * rng.uniform(3.0, 5.0))
            df.loc[i, "anomaly_type"] = "atypical_duration"
        df.loc[i, "is_anomaly"] = 1
    return df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--anomaly-ratio", type=float, default=0.08)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(exist_ok=True)

    # Jeux séparés : périodes différentes et graines différentes.
    train = generate_history("2026-03-01", 120, args.anomaly_ratio, args.seed)
    test = generate_history("2026-12-14", 60, args.anomaly_ratio, args.seed + 1000)
    train.to_csv(out / "history_train.csv", index=False)
    test.to_csv(out / "history_test.csv", index=False)

    for name, df in [("entraînement", train), ("test", test)]:
        print(f"{name}: {len(df)} lignes, {df['timestamp'].min().date()} -> "
              f"{df['timestamp'].max().date()}, anomalies: {int(df['is_anomaly'].sum())} "
              f"({df['is_anomaly'].mean():.1%})")
        print("   ", df["anomaly_type"].replace("", "normal").value_counts().to_dict())
    print(f"Fichiers écrits dans {out}/ (graine {args.seed})")


if __name__ == "__main__":
    main()
