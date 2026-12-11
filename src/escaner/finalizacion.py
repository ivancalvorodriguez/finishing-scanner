"""Finalización en bruto de los delanteros de StatsBomb 2015/16: goles frente a xG.

Sin ajustar nada: goles sin penalti menos xG acumulado, xG por tiro y G ÷ xG, con el
xG del escáner y el de StatsBomb lado a lado. El del escáner es el de `escaner.xg`
con la liga del delantero fuera del ajuste, para que el modelo no haya aprendido de
sus propios tiros. Sirve para ver el ruido crudo antes de encoger nada
(`docs/encogimiento.md`).

Uso: `python -m escaner.finalizacion`, con la base en `ESCANER_DB_URL` (o en el
`.env`). Escribe la tabla entera en `<ESCANER_CACHE>/salidas/`, fuera del repo: es
dato derivado de StatsBomb y no se redistribuye.
"""

import os

import numpy as np
import pandas as pd
import psycopg

from escaner.cache import raiz_por_defecto
from escaner.ingesta_statsbomb import url_del_env
from escaner.xg import ajustar, disenar, predecir

CONSULTA = """
SELECT ms.*, l.name AS liga, p.name AS jugador, ps.minutes AS minutos
FROM statsbomb.model_shot ms
JOIN league l ON l.id = ms.league_id
JOIN statsbomb.player p ON p.id = ms.player_id
JOIN statsbomb.player_season ps
  ON ps.player_id = ms.player_id AND ps.league_id = ms.league_id
 AND ps.season = ms.season
WHERE ps.is_forward
"""
TRAMOS = [1, 10, 25, 50, 75, 1000]


def xg_fuera_de_liga(todos: pd.DataFrame) -> pd.Series:
    """xG del escáner para cada tiro, ajustado sin los tiros de su liga."""
    X, y = disenar(todos), todos.is_goal.to_numpy(float)
    xg = pd.Series(np.nan, index=todos.index)
    for liga in todos.liga.unique():
        fuera = (todos.liga == liga).to_numpy()
        b = ajustar(X[~fuera], y[~fuera])
        xg[fuera] = predecir(X[fuera].to_numpy(), b.to_numpy())
    return xg


def resumir(t: pd.DataFrame) -> pd.DataFrame:
    """Una fila por delantero y liga, desde una fila por tiro (`mio`, `sb`)."""
    g = t.assign(gol=t.is_goal.astype(int)).groupby(["jugador", "liga"], as_index=False)
    r = g.agg(
        minutos=("minutos", "first"),
        tiros=("gol", "size"),
        goles=("gol", "sum"),
        xg_mio=("mio", "sum"),
        xg_sb=("sb", "sum"),
    )
    for k in ("mio", "sb"):
        r[f"g_menos_xg_{k}"] = r.goles - r[f"xg_{k}"]
        r[f"xg_tiro_{k}"] = r[f"xg_{k}"] / r.tiros
        r[f"g_entre_xg_{k}"] = r.goles / r[f"xg_{k}"]
    return r


def azar(t: pd.DataFrame, r: pd.DataFrame, veces: int, semilla: int = 0) -> np.ndarray:
    """G ÷ xG de cada delantero de `r` si todos marcaran justo lo que da su xG.

    Cada tiro es gol con la probabilidad de su xG (el del escáner). Devuelve una
    matriz delanteros × veces.
    """
    rng = np.random.default_rng(semilla)
    clave = pd.MultiIndex.from_frame(t[["jugador", "liga"]])
    fila = pd.MultiIndex.from_frame(r[["jugador", "liga"]]).get_indexer(clave)
    p = t.mio.to_numpy(float)
    goles = np.zeros((len(r), veces))
    for i in range(veces):
        np.add.at(goles[:, i], fila, rng.random(len(p)) < p)
    return goles / r.xg_mio.to_numpy()[:, None]


def tabla(r: pd.DataFrame, n: int, por: str, asc: bool = False) -> str:
    cols = {
        "jugador": "Jugador",
        "liga": "Liga",
        "minutos": "Min",
        "tiros": "Tiros",
        "goles": "G",
        "xg_mio": "xG mío",
        "g_menos_xg_mio": "G-xG mío",
        "xg_sb": "xG SB",
        "g_menos_xg_sb": "G-xG SB",
        "xg_tiro_mio": "xG/t mío",
        "xg_tiro_sb": "xG/t SB",
        "g_entre_xg_mio": "G÷xG mío",
    }
    s = r.sort_values(por, ascending=asc).head(n)[list(cols)].rename(columns=cols)
    s["Jugador"] = s.Jugador.str.slice(0, 28)
    return s.to_string(
        index=False,
        formatters={
            "Min": "{:.0f}".format,
            **{c: "{:.2f}".format for c in cols.values() if "/" in c or "÷" in c},
            **{c: "{:+.1f}".format for c in cols.values() if c.startswith("G-")},
            **{c: "{:.1f}".format for c in ("xG mío", "xG SB")},
        },
    )


def main() -> None:
    url = os.environ.get("ESCANER_DB_URL") or url_del_env()
    with psycopg.connect(url) as conn:
        cur = conn.execute(
            "SELECT m.*, l.name AS liga FROM statsbomb.model_shot m "
            "JOIN league l ON l.id = m.league_id"
        )
        todos = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
        cur = conn.execute(CONSULTA)
        t = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])

    todos["mio"] = xg_fuera_de_liga(todos)
    t = t.merge(todos[["id", "mio"]], on="id")
    t["sb"] = t.statsbomb_xg.astype(float)
    t["minutos"] = t.minutos.astype(float)
    r = resumir(t)

    print(
        f"StatsBomb 2015/16, cinco ligas, delanteros, sin penaltis: {len(r)} "
        f"delanteros con algún tiro, {len(t)} tiros, {int(r.goles.sum())} goles, "
        f"{r.xg_mio.sum():.1f} de xG mío y {r.xg_sb.sum():.1f} de xG de StatsBomb.\n"
        "xG mío: el del escáner, con la liga del delantero fuera del ajuste.\n"
    )
    print("== Los que más marcan por encima de su xG (G - xG mío)")
    print(tabla(r, 15, "g_menos_xg_mio"))
    print("\n== Los que más marcan por debajo")
    print(tabla(r, 15, "g_menos_xg_mio", asc=True))
    print("\n== Los quince con más G ÷ xG mío, sin mínimo de tiros")
    print(tabla(r, 15, "g_entre_xg_mio"))
    top = r.sort_values("g_entre_xg_mio", ascending=False).head(15)
    print(
        f"   Tiros de esos quince: mediana {top.tiros.median():.0f}; "
        f"de todos los delanteros, {r.tiros.median():.0f}."
    )

    sim = azar(t, r, veces=2000)
    print(
        "\n== El ruido: dispersión de G ÷ xG mío, real y si todos marcaran su xG"
        " (2.000 simulaciones, tiro a tiro)"
    )
    print("Tiros      Delant.  Desv. real  Desv. por azar  Máx. real")
    for lo, hi in zip(TRAMOS[:-1], TRAMOS[1:], strict=True):
        m = ((r.tiros >= lo) & (r.tiros < hi)).to_numpy()
        if not m.any():
            continue
        real = r.g_entre_xg_mio[m]
        etiqueta = f"{lo}-{hi - 1}" if hi < 1000 else f"{lo} o más"
        print(
            f"{etiqueta:<11}{m.sum():>7}{real.std():>12.2f}"
            f"{sim[m].std(axis=0).mean():>16.2f}{real.max():>11.2f}"
        )

    con = r[r.minutos >= 900]
    print(f"\n== Mío frente a StatsBomb ({len(con)} delanteros con 900 minutos o más)")
    print(
        f"Correlación de G - xG: {con.g_menos_xg_mio.corr(con.g_menos_xg_sb):.2f}. "
        f"Correlación de xG por tiro: {con.xg_tiro_mio.corr(con.xg_tiro_sb):.2f}. "
        "Diferencia media de xG por tiro (mío - SB): "
        f"{(con.xg_tiro_mio - con.xg_tiro_sb).mean():+.3f}."
    )
    con = con.assign(dif=con.xg_mio - con.xg_sb)
    print("\nDonde más se separan (xG mío - xG SB), los diez de cada lado:")
    for asc in (False, True):
        s = con.sort_values("dif", ascending=asc).head(10)
        print(
            s[["jugador", "liga", "tiros", "goles", "xg_mio", "xg_sb", "dif"]]
            .assign(jugador=s.jugador.str.slice(0, 28))
            .to_string(index=False, float_format="{:.1f}".format)
        )

    salida = raiz_por_defecto() / "salidas" / "finalizacion-2015-16.csv"
    salida.parent.mkdir(parents=True, exist_ok=True)
    r.sort_values("g_menos_xg_mio", ascending=False).to_csv(
        salida, index=False, float_format="%.4f", encoding="utf-8"
    )
    print(f"\nLa tabla entera, en {salida} (fuera del repo).")


if __name__ == "__main__":
    main()
