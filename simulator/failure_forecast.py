(
    '\n'
    "Prévision glissante du taux d'échec par région.\n"
    '\n'
    "Pour chaque point, on prévoit le taux d'échec suivant à partir de la médiane\n"
    'des `window` dernières valeurs de la même région (la médiane résiste aux\n'
    'anomalies ponctuelles). On compare à deux références simples et on mesure\n'
    "l'erreur moyenne absolue (MAE) sur le jeu de test.\n"
    '\n'
    'Usage :\n'
    '    python simulator/failure_forecast.py\n'
    '    python simulator/failure_forecast.py --window 12\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import argparse
from pathlib import Path

import pandas as pd

WINDOW = 6  # 6 points de 4 heures = 24 heures


def add_forecasts(df: pd.DataFrame, window: int = WINDOW) -> pd.DataFrame:
    """Ajoute trois colonnes de prévision (calculées uniquement avec le passé)."""
    out = df.sort_values(["region", "timestamp"]).copy()
    grouped = out.groupby("region")["failure_rate"]
    # shift(1) : une prévision n'utilise jamais la valeur qu'elle prédit.
    out["forecast_median"] = grouped.transform(
        lambda s: s.shift(1).rolling(window, min_periods=window).median())
    out["forecast_mean"] = grouped.transform(
        lambda s: s.shift(1).rolling(window, min_periods=window).mean())
    out["forecast_naive"] = grouped.shift(1)
    return out.sort_index()


def mae(df: pd.DataFrame, column: str) -> float:
    valid = df.dropna(subset=[column])
    return float((valid["failure_rate"] - valid[column]).abs().mean())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--window", type=int, default=WINDOW,
                        help="taille de la fenêtre glissante (points de 4 h)")
    args = parser.parse_args()
    window = args.window

    test = pd.read_csv(Path("data") / "history_test.csv", parse_dates=["timestamp"])
    fc = add_forecasts(test, window)
    normal = fc[fc["is_anomaly"] == 0]

    print(f"MAE sur le jeu de test (fenêtre = {window} points = {window * 4} h) :")
    for label, col in [("médiane glissante", "forecast_median"),
                       ("moyenne glissante", "forecast_mean"),
                       ("dernière valeur  ", "forecast_naive")]:
        print(f"  {label}: tous points = {mae(fc, col):.4f}   "
              f"points normaux = {mae(normal, col):.4f}")

    last = fc[fc["region"] == "Tunis"].tail(1).iloc[0]
    print(f"Exemple (Tunis, {last['timestamp']}): réel = {last['failure_rate']:.3f}, "
          f"prévu = {last['forecast_median']:.3f}")


if __name__ == "__main__":
    main()