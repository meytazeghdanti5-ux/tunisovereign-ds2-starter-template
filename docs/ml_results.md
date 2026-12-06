# Simulateur, détection d'anomalies et prévision (M2)

Tous les chiffres ci-dessous ont été mesurés et sont reproductibles avec les commandes de la dernière section.

## 1. Données simulées

Données synthétiques horodatées (`simulator/assessment_simulator.py`) : une ligne toutes les 4 heures pour chacune des 4 régions (Tunis, Sfax, Sousse, Kairouan). Variables : `submissions`, `failure_rate`, `duration_s`.

Variations réalistes : période d'examens (mois 1, 5 et 6 : plus d'échecs, évaluations plus lentes, plus de soumissions), week-end (moins de soumissions, évaluations plus rapides) et nuit (légèrement plus d'échecs).

| Jeu | Période | Graine | Lignes | Anomalies |
|---|---|---|---|---|
| Entraînement | 2026-03-01 → 2026-06-28 (120 jours) | 42 | 2880 | 230 (123 pics d'échecs, 107 durées atypiques) |
| Test | 2026-12-14 → 2027-02-11 (60 jours) | 1042 | 1440 | 115 (48 pics d'échecs, 67 durées atypiques) |

Le jeu de test est **distinct** : autre période, autre graine, aucune ligne en commun. Les anomalies injectées sont étiquetées (`is_anomaly`, `anomaly_type`) :
- `failure_spike` : taux d'échec + 0,35 à 0,60 ;
- `atypical_duration` : durée multipliée par 3 à 5.

## 2. Détection d'anomalies : IsolationForest

Modèle non supervisé (`simulator/anomaly_model.py`) : il apprend sur le jeu d'entraînement **sans utiliser les étiquettes**. Variables : `failure_rate`, `duration_s`, `submissions`. Paramètres : `n_estimators=200`, `contamination=0.08`, `random_state=42`.

| Cas | Jeu | Précision | Rappel | F1 | VP / FP / FN / VN |
|---|---|---|---|---|---|
| Par défaut (8 % injectées, contamination 0,08) | entraînement | 0,961 | 0,965 | 0,963 | 222 / 9 / 8 / 2641 |
| Par défaut | **test** | **0,966** | **0,974** | **0,970** | 112 / 4 / 3 / 1321 |
| 15 % injectées, contamination 0,15 | test | 0,950 | 0,963 | 0,956 | 208 / 11 / 8 / 1213 |
| 15 % injectées, contamination 0,08 (mal réglée) | test | 1,000 | 0,528 | 0,691 | 114 / 0 / 102 / 1224 |

Lecture : la contamination doit correspondre à la proportion réelle d'anomalies. Quand elle est trop basse, le modèle ne signale presque que de vraies anomalies (précision 1,000) mais en rate près de la moitié (rappel 0,528).

## 3. Prévision glissante du taux d'échec

Méthode (`simulator/failure_forecast.py`) : la prévision d'un point est la **médiane des `window` valeurs précédentes** de la même région. `shift(1)` garantit qu'une prévision n'utilise jamais la valeur qu'elle prédit. Références : moyenne glissante et « dernière valeur ».

Erreur moyenne absolue (MAE) sur le jeu de test par défaut (8 % d'anomalies), points normaux :

| Fenêtre | Médiane | Moyenne | Dernière valeur |
|---|---|---|---|
| 3 points (12 h) | 0,0311 | 0,0429 | 0,0503 |
| 6 points (24 h) | 0,0279 | 0,0378 | 0,0503 |
| 12 points (48 h) | 0,0274 | 0,0342 | 0,0503 |
| 24 points (96 h) | 0,0279 | 0,0329 | 0,0503 |

Sur tous les points (anomalies comprises), la médiane vaut 0,0457 / 0,0428 / 0,0426 / 0,0426 pour les fenêtres 3 / 6 / 12 / 24.

Lecture : la médiane fait mieux que la moyenne et que la « dernière valeur » pour toutes les fenêtres. Une fenêtre de 3 points est nettement moins bonne ; au-delà de 6 points, la médiane n'améliore plus. La fenêtre par défaut est de 6 points (24 h).

## 4. Limites

- Données **simulées** : les anomalies injectées sont nettes, ce qui explique des scores élevés. C'est une validation du pipeline, pas une performance mesurée sur de vraies données.
- Avec `contamination`, IsolationForest signale environ cette proportion de points par construction.
- Les variables ne contiennent pas l'heure ni la période d'examens : le modèle ne distingue pas un pic « normal » d'examens d'un pic anormal.
- La prévision suit les changements de régime (début des examens) avec un retard égal à environ la moitié de la fenêtre.

## 5. Reproduire

```powershell
python simulator/assessment_simulator.py
python simulator/anomaly_model.py
python simulator/failure_forecast.py

# Changer la proportion d'anomalies, puis régler le modèle en cohérence
python simulator/assessment_simulator.py --anomaly-ratio 0.15
python simulator/anomaly_model.py --contamination 0.15

# Changer la fenêtre glissante (sur les mêmes données)
python simulator/failure_forecast.py --window 12
```