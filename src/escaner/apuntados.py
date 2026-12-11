"""Los tiros apuntados viendo la tele: del CSV a las variables del modelo y a su xG.

Una fila por tiro, sin penaltis, en `datos/tiros_apuntados.csv`. Las columnas y lo
que significa cada código están en `docs/chuleta-tiros.md`. En los campos del modelo,
«H/Sin» quiere decir que dudaste entre las dos: el xG de ese tiro es la media de las
combinaciones. Un campo del modelo en blanco («no lo vi») toma el valor de referencia
(pie, no de primeras, jugada, sin pase) y el tiro se cuenta como incompleto. Un
remate de cabeza nunca es de primeras: StatsBomb no lo marca (0 de 7.521 en la
2015/16), y el modelo aprendió así.

La posición es el punto en la hoja, en metros: `fondo_m` desde la línea de fondo y
`lateral_m` desde el eje del campo (negativo, a la izquierda del que ataca). Pasa a
las coordenadas de StatsBomb en yardas, sin estirar el campo: en StatsBomb las
líneas del área están en sus medidas reales (18, 12 y 6 yardas), y los tiros caen
cerca de ellas.

Solo cuentan los tiros de partidos vistos en directo (`fuente = directo`): un resumen
enseña todos los goles y solo parte de los fallos, así que el G - xG saldría inflado
(decidido el 10 dic 2026). Los de resúmenes se pueden guardar como prueba de la hoja,
pero el resumen los deja fuera.

Uso: `python -m escaner.apuntados [CSV]`.
"""

import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from escaner.xg import COEF, disenar, predecir

RAIZ = Path(__file__).resolve().parents[2]
CSV = RAIZ / "datos" / "tiros_apuntados.csv"
YARDA = 0.9144

COLUMNAS = [
    "fecha",
    "competicion",
    "local",
    "visitante",
    "fuente",
    "parte",
    "minuto",
    "equipo",
    "jugador",
    "lateral_m",
    "fondo_m",
    "cuerpo",
    "primera",
    "jugada",
    "pase",
    "resultado",
    "tarde",
    "nota",
]

# código de la hoja -> lo que necesita `escaner.xg.disenar`, en términos de StatsBomb
CUERPO = {"PD": "Right Foot", "PI": "Left Foot", "Ca": "Head", "O": "Other"}
PRIMERA = {"S": True, "N": False}
JUGADA = {  # (shot_type, play_pattern)
    "J": ("Open Play", "Regular Play"),
    "Co": ("Open Play", "From Counter"),
    "Cr": ("Open Play", "From Corner"),
    "Fa": ("Open Play", "From Free Kick"),
    "Fd": ("Free Kick", "From Free Kick"),
    "Ba": ("Open Play", "From Throw In"),
    "O": ("Open Play", "From Goal Kick"),
}
PASE = {
    "Ce": "Cross",
    "H": "Through Ball",
    "At": "Cut Back",
    "Ot": "Other",
    "Sin": "None",
}
RESULTADO = {"G", "Pa", "Fu", "Bl", "Po"}
REFERENCIA = {"cuerpo": "PD", "primera": "N", "jugada": "J", "pase": "Sin"}
OPCIONES = {
    "cuerpo": set(CUERPO),
    "primera": set(PRIMERA),
    "jugada": set(JUGADA),
    "pase": set(PASE),
}


class CSVMal(ValueError):
    """Una fila del CSV que no se puede leer."""


def leer(ruta: Path = CSV) -> pd.DataFrame:
    """El CSV, comprobado. Los errores dicen la línea del fichero."""
    t = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8")
    if list(t.columns) != COLUMNAS:
        raise CSVMal(f"Las columnas tienen que ser, en orden: {','.join(COLUMNAS)}")
    errores = []
    for i, f in t.iterrows():
        linea = i + 2
        for col in ("fecha", "local", "visitante", "equipo", "jugador"):
            if not f[col].strip():
                errores.append(f"línea {linea}: falta {col}")
        if f.fuente not in ("directo", "resumen"):
            errores.append(f"línea {linea}: fuente es «directo» o «resumen»")
        for col, lo, hi in (
            ("parte", 1, 4),
            ("minuto", 0, 130),
            ("lateral_m", -34, 34),
            ("fondo_m", 0, 60),
        ):
            try:
                v = float(f[col])
            except ValueError:
                errores.append(f"línea {linea}: {col} no es un número")
                continue
            if not lo <= v <= hi:
                errores.append(f"línea {linea}: {col} fuera de {lo} a {hi}")
        for col, validas in OPCIONES.items():
            for o in opciones(f[col]):
                if o not in validas:
                    errores.append(f"línea {linea}: {col} «{o}» no es una opción")
        if f.resultado not in RESULTADO:
            errores.append(f"línea {linea}: resultado, una sola opción de {RESULTADO}")
        if f.tarde not in ("", "S"):
            errores.append(f"línea {linea}: tarde, «S» o en blanco")
    if errores:
        raise CSVMal("\n".join(errores))
    for col in ("parte", "minuto"):
        t[col] = t[col].astype(int)
    for col in ("lateral_m", "fondo_m"):
        t[col] = t[col].astype(float)
    return t


def opciones(valor: str) -> list[str]:
    """«Pa/Fu» -> ["Pa", "Fu"]; en blanco -> []."""
    return [o.strip() for o in valor.split("/") if o.strip()]


def a_statsbomb(lateral_m: np.ndarray, fondo_m: np.ndarray) -> pd.DataFrame:
    """Distancia y ángulo a la portería, como en `statsbomb.model_shot`."""
    dx = np.asarray(fondo_m, float) / YARDA
    dy = np.asarray(lateral_m, float) / YARDA
    d2 = dx**2 + dy**2
    return pd.DataFrame({"distance": np.sqrt(d2), "angle": np.arctan2(8 * dx, d2 - 16)})


def combinaciones(t: pd.DataFrame) -> pd.DataFrame:
    """Una fila por tiro y combinación de dudas, con su peso, en términos del modelo."""
    filas = []
    for i, f in t.iterrows():
        elegidas = {c: opciones(f[c]) or [REFERENCIA[c]] for c in OPCIONES}
        combos = list(itertools.product(*elegidas.values()))
        for cuerpo, primera, jugada, pase in combos:
            filas.append(
                {
                    "tiro": i,
                    "peso": 1 / len(combos),
                    "body_part": CUERPO[cuerpo],
                    "first_time": PRIMERA[primera] and cuerpo != "Ca",
                    "shot_type": JUGADA[jugada][0],
                    "play_pattern": JUGADA[jugada][1],
                    "pass_category": PASE[pase],
                }
            )
    c = pd.DataFrame(filas)
    pos = a_statsbomb(t.lateral_m.to_numpy(), t.fondo_m.to_numpy()).set_axis(t.index)
    return c.join(pos, on="tiro")


def xg(t: pd.DataFrame, coef: Path = COEF) -> pd.Series:
    """xG de cada tiro con los coeficientes guardados por `escaner.xg`."""
    b = pd.read_csv(coef, index_col="variable").coef
    c = combinaciones(t)
    X = disenar(c)[b.index]
    c["xg"] = predecir(X.to_numpy(), b.to_numpy()) * c.peso
    return c.groupby("tiro").xg.sum().reindex(t.index)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="xG de los tiros apuntados a mano.")
    p.add_argument("csv", nargs="?", type=Path, default=CSV)
    a = p.parse_args(argv)
    t = leer(a.csv)
    pruebas = int((t.fuente == "resumen").sum())
    t = t[t.fuente == "directo"]
    if pruebas:
        print(
            f"{pruebas} tiros de resúmenes, fuera de la cuenta: un resumen enseña "
            "todos los goles y solo parte de los fallos: el G - xG saldría inflado.\n"
        )
    if t.empty:
        print(f"{a.csv}: sin tiros en directo todavía.")
        return 0
    t = t.copy()
    t["xg"] = xg(t)
    t["gol"] = (t.resultado == "G").astype(int)
    t["dudas"] = t[list(OPCIONES)].apply(lambda f: any("/" in v for v in f), axis=1)
    t["incompleto"] = t[list(OPCIONES)].eq("").any(axis=1)
    r = t.groupby("jugador").agg(
        partidos=("fecha", "nunique"),
        tiros=("gol", "size"),
        goles=("gol", "sum"),
        xg=("xg", "sum"),
        con_dudas=("dudas", "sum"),
        incompletos=("incompleto", "sum"),
    )
    r["g_menos_xg"] = r.goles - r.xg
    print(
        r.sort_values("tiros", ascending=False).to_string(float_format="{:.2f}".format)
    )
    print(
        f"\nEn total: {len(t)} tiros, {t.gol.sum()} goles y {t.xg.sum():.1f} de xG; "
        f"{int(t.dudas.sum())} con dudas, {int(t.incompleto.sum())} incompletos y "
        f"{(t.tarde == 'S').sum()} apuntados tarde."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
