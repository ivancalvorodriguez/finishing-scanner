"""xG con lo que se apunta viendo la tele, entrenado con StatsBomb 2015/16.

Regresión logística (como la Lesson 2 de Soccermatics) sobre `statsbomb.model_shot`:
distancia, ángulo, parte del cuerpo, tipo de jugada, cómo llega el pase y si es de
primeras. Sin freeze frames. Valida dejando cada liga fuera (calibración y log loss
frente a `statsbomb_xg`) y guarda los coeficientes ajustados con las cinco en
`modelo/xg_coef.csv`.

Uso: `python -m escaner.xg`, con la base en `ESCANER_DB_URL` (o en el `.env`).
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg

from escaner.ingesta_statsbomb import url_del_env

COEF = Path(__file__).resolve().parents[2] / "modelo" / "xg_coef.csv"
BALON_PARADO = ["From Corner", "From Free Kick", "From Throw In"]


def disenar(t: pd.DataFrame) -> pd.DataFrame:
    """Las variables del modelo, todas apuntables desde la tele."""
    jugada = np.select(
        [
            t.shot_type == "Free Kick",
            t.play_pattern.isin(BALON_PARADO),
            t.play_pattern == "From Counter",
        ],
        ["falta_directa", "balon_parado", "contra"],
        "juego",
    )
    X = pd.DataFrame(
        {
            "intercepto": 1.0,
            "distancia": t.distance.astype(float),
            "angulo": t.angle.astype(float),
            "cabeza": t.body_part == "Head",
            "otra_parte": t.body_part == "Other",
            "de_primeras": t.first_time,
        }
    )
    for j in ["falta_directa", "balon_parado", "contra"]:
        X[j] = jugada == j
    for p in ["Cut Back", "Through Ball", "Cross", "Other"]:  # referencia: sin pase
        X["pase_" + p.lower().replace(" ", "_")] = t.pass_category == p
    return X.astype(float)


def ajustar(X: pd.DataFrame, y: np.ndarray) -> pd.Series:
    """Máxima verosimilitud por Newton-Raphson."""
    A, b = X.to_numpy(), np.zeros(X.shape[1])
    for _ in range(50):
        p = predecir(A, b)
        paso = np.linalg.solve(A.T @ (A * (p * (1 - p))[:, None]), A.T @ (y - p))
        b += paso
        if np.abs(paso).max() < 1e-10:
            break
    return pd.Series(b, index=X.columns)


def predecir(A: np.ndarray, b: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(A @ b)))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p.astype(float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def main() -> None:
    url = os.environ.get("ESCANER_DB_URL") or url_del_env()
    with psycopg.connect(url) as conn:
        cur = conn.execute(
            "SELECT m.*, l.name AS liga FROM statsbomb.model_shot m "
            "JOIN league l ON l.id = m.league_id"
        )
        t = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    X, y = disenar(t), t.is_goal.to_numpy(float)
    t["sb"] = t.statsbomb_xg.astype(float)

    t["mio"] = np.nan
    for liga in t.liga.unique():
        fuera = (t.liga == liga).to_numpy()
        b = ajustar(X[~fuera], y[~fuera])
        t.loc[fuera, "mio"] = predecir(X[fuera].to_numpy(), b.to_numpy())

    print("Liga fuera     tiros  goles   xG mío  xG SB  logloss mío  logloss SB")
    for liga, g in [*t.groupby("liga"), ("TOTAL", t)]:
        yy = g.is_goal.to_numpy(float)
        print(
            f"{liga:<13}{len(g):>6}{int(yy.sum()):>7}{g.mio.sum():>9.1f}"
            f"{g.sb.sum():>7.1f}{log_loss(yy, g.mio):>13.4f}"
            f"{log_loss(yy, g.sb):>12.4f}"
        )

    tramos = [0, 0.05, 0.1, 0.2, 0.3, 0.5, 1]
    print("\nCalibración, con cada liga fuera: tramo, tiros, xG medio, goles/tiros")
    for nombre, col in [("mío", "mio"), ("SB", "sb")]:
        print(f"-- {nombre}")
        for tr, g in t.groupby(pd.cut(t[col], tramos), observed=True):
            print(
                f"  {str(tr):<22}{len(g):>7}{g[col].mean():>10.3f}"
                f"{g.is_goal.mean():>8.3f}"
            )

    b = ajustar(X, y)
    COEF.parent.mkdir(exist_ok=True)
    b.rename("coef").to_csv(COEF, index_label="variable", float_format="%.6f")
    print(f"\nCoeficientes (cinco ligas) en {COEF}:\n{b.round(3).to_string()}")


if __name__ == "__main__":
    main()
