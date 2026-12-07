(
    '\n'
    "Détection d'anomalies sur l'historique d'évaluations (IsolationForest).\n"
    '\n'
    'Le modèle apprend sur history_train.csv (sans utiliser les étiquettes) puis\n'
    'est mesuré sur history_test.csv, un jeu distinct (autre période, autre graine).\n'
    'Métriques : précision, rappel, F1 pour la classe « anomalie ».\n'
    '\n'
    'Usage :\n'
    '    python simulator/anomaly_model.py\n'
    '    python simulator/anomaly_model.py --contamination 0.15 --n-estimators 100\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import argparse
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

FEATURES = ["failure_rate", "duration_s", "submissions"]
RANDOM_STATE = 42
CONTAMINATION = 0.08  # part d'anomalies attendue dans l'entraînement


def train_model(train: pd.DataFrame, contamination: float = CONTAMINATION,
                n_estimators: int = 200) -> IsolationForest:
    model = IsolationForest(
        n_estimators=n_estimators,
        contamination=contamination,
        random_state=RANDOM_STATE,
    )
    model.fit(train[FEATURES])  # non supervisé : aucune étiquette utilisée
    return model


def predict_anomalies(model: IsolationForest, df: pd.DataFrame) -> pd.Series:
    """1 = anomalie, 0 = normal."""
    raw = model.predict(df[FEATURES])  # -1 = anomalie, 1 = normal
    return pd.Series((raw == -1).astype(int), index=df.index)


def evaluate(y_true, y_pred) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contamination", type=float, default=CONTAMINATION,
                        help="part d'anomalies attendue par le modèle")
    parser.add_argument("--n-estimators", type=int, default=200)
    args = parser.parse_args()

    data = Path("data")
    train = pd.read_csv(data / "history_train.csv", parse_dates=["timestamp"])
    test = pd.read_csv(data / "history_test.csv", parse_dates=["timestamp"])

    model = train_model(train, args.contamination, args.n_estimators)
    print(f"Paramètres : contamination={args.contamination}, "
          f"n_estimators={args.n_estimators}, graine={RANDOM_STATE}, "
          f"variables={FEATURES}")
    for name, df in [("entraînement", train), ("TEST (jeu distinct)", test)]:
        m = evaluate(df["is_anomaly"], predict_anomalies(model, df))
        print(f"{name}: précision={m['precision']:.3f}  rappel={m['recall']:.3f}  "
              f"F1={m['f1']:.3f}  (VP={m['tp']} FP={m['fp']} FN={m['fn']} VN={m['tn']})")

    Path("models").mkdir(exist_ok=True)
    joblib.dump(model, "models/isolation_forest.joblib")
    print("Modèle sauvegardé : models/isolation_forest.joblib")


if __name__ == "__main__":
    main()