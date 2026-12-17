"""Tiros por delantero y primera vuelta frente a segunda, StatsBomb 2015/16.

Dos preguntas, sin ajustar nada todavía:

1. ¿Cuántos tiros tiene cada delantero? Un histograma, y cuántos se quedan por
   debajo de 20.
2. ¿Lo que un delantero finaliza por encima de su xG en la primera vuelta se repite
   en la segunda? Goles menos xG por tiro en cada vuelta, y su correlación. Si lo
   que se ve fuera habilidad, se repetiría; si es ruido, la correlación sale cerca
   de cero. Al lado, la que daría el puro azar (cada tiro, gol con la probabilidad
   de su xG) y la del xG por tiro, que mide la calidad de las ocasiones y no la
   finalización.

La vuelta sale de la jornada (`match_week`), no de la fecha: la primera llega hasta
la mitad de las jornadas de cada liga (la 19, y la 17 en la Bundesliga). Un partido
aplazado cuenta en la vuelta de su jornada.

Uso: `python -m escaner.vueltas`, con la base en `ESCANER_DB_URL` (o en el `.env`).
Escribe la tabla por delantero y vuelta en `<ESCANER_CACHE>/salidas/`, fuera del
repo: es dato derivado de StatsBomb y no se redistribuye.
"""

import math
import os

import numpy as np
import pandas as pd
import psycopg

from escaner.cache import raiz_por_defecto
from escaner.finalizacion import CONSULTA, xg_fuera_de_liga
from escaner.graficos_vueltas import dibujar
from escaner.ingesta_statsbomb import url_del_env

CORTES = [1, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 1000]
MINIMOS = [5, 10, 15, 20, 30]


def vuelta(jornada: pd.Series, ultima: pd.Series) -> pd.Series:
    """1 si la jornada cae en la primera mitad de las de su liga, 2 si no."""
    return np.where(jornada <= ultima // 2, 1, 2)


def cargar() -> pd.DataFrame:
    """Los tiros de los delanteros, con su vuelta, el xG del escáner y el de StatsBomb.

    El del escáner (`mio`), con la liga del delantero fuera del ajuste.
    """
    url = os.environ.get("ESCANER_DB_URL") or url_del_env()
    with psycopg.connect(url) as conn:
        cur = conn.execute(
            "SELECT m.*, l.name AS liga FROM statsbomb.model_shot m "
            "JOIN league l ON l.id = m.league_id"
        )
        todos = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
        cur = conn.execute(CONSULTA)
        t = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
        cur = conn.execute(
            "SELECT id AS match_id, match_week, "
            "max(match_week) OVER (PARTITION BY league_id, season) AS ultima "
            "FROM statsbomb.match"
        )
        jornadas = pd.DataFrame(
            cur.fetchall(), columns=["match_id", "jornada", "ultima"]
        )

    todos["mio"] = xg_fuera_de_liga(todos)
    t = t.merge(todos[["id", "mio"]], on="id").merge(jornadas, on="match_id")
    t["sb"] = t.statsbomb_xg.astype(float)
    t["vuelta"] = vuelta(t.jornada, t.ultima)
    return t


def por_vuelta(t: pd.DataFrame) -> pd.DataFrame:
    """Una fila por delantero y liga, con tiros, goles y xG de cada vuelta.

    Columnas `tiros_1`, `goles_1`, `xg_1`, `sb_1`, `gxt_1` (goles menos xG por
    tiro, con el xG del escáner), `gxt_sb_1`, `xgt_1` (xG por tiro), y lo mismo
    con `_2`. Un delantero sin tiros en una vuelta tiene 0 tiros y el resto NaN.
    """
    g = t.assign(gol=t.is_goal.astype(int)).groupby(
        ["jugador", "liga", "vuelta"], as_index=False
    )
    r = g.agg(
        tiros=("gol", "size"), goles=("gol", "sum"), xg=("mio", "sum"), sb=("sb", "sum")
    )
    r = r.pivot(index=["jugador", "liga"], columns="vuelta")
    r.columns = [f"{c}_{v}" for c, v in r.columns]
    r = r.reset_index()
    for v in (1, 2):
        for c in ("tiros", "goles"):
            r[f"{c}_{v}"] = r.get(f"{c}_{v}", 0).fillna(0).astype(int)
        n = r[f"tiros_{v}"].where(r[f"tiros_{v}"] > 0)
        r[f"gxt_{v}"] = (r[f"goles_{v}"] - r[f"xg_{v}"]) / n
        r[f"gxt_sb_{v}"] = (r[f"goles_{v}"] - r[f"sb_{v}"]) / n
        r[f"xgt_{v}"] = r[f"xg_{v}"] / n
    return r


def intervalo(r: float, n: int) -> tuple[float, float]:
    """Intervalo del 95 % de una correlación de Pearson (transformación de Fisher)."""
    if n <= 3 or abs(r) >= 1:
        return (math.nan, math.nan)
    z, e = math.atanh(r), 1.96 / math.sqrt(n - 3)
    return (math.tanh(z - e), math.tanh(z + e))


def azar_vueltas(
    t: pd.DataFrame, r: pd.DataFrame, veces: int, semilla: int = 0
) -> np.ndarray:
    """Correlación entre vueltas de G - xG por tiro si todos marcaran su xG.

    Cada tiro es gol con la probabilidad de su xG (el del escáner); se rehace la
    correlación de los delanteros de `r` en cada una de las `veces`.
    """
    rng = np.random.default_rng(semilla)
    clave = pd.MultiIndex.from_frame(t[["jugador", "liga"]])
    fila = pd.MultiIndex.from_frame(r[["jugador", "liga"]]).get_indexer(clave)
    dentro = fila >= 0
    fila, v = fila[dentro], t.vuelta.to_numpy()[dentro]
    p = t.mio.to_numpy(float)[dentro]
    n = {k: r[f"tiros_{k}"].to_numpy(float) for k in (1, 2)}
    x = {k: r[f"xg_{k}"].to_numpy(float) for k in (1, 2)}
    out = np.empty(veces)
    for i in range(veces):
        gol = rng.random(len(p)) < p
        g = {
            k: np.bincount(fila[v == k], gol[v == k], minlength=len(r)) for k in (1, 2)
        }
        a, b = ((g[k] - x[k]) / n[k] for k in (1, 2))
        out[i] = np.corrcoef(a, b)[0, 1]
    return out


def histograma(tiros: pd.Series) -> str:
    """Histograma en texto de los tiros por delantero, por tramos de `CORTES`."""
    lineas, total = [], len(tiros)
    ancho = max(((tiros >= lo) & (tiros < hi)).sum() for lo, hi in _tramos())
    for lo, hi in _tramos():
        k = int(((tiros >= lo) & (tiros < hi)).sum())
        etiqueta = f"{lo}-{hi - 1}" if hi < 1000 else f"{lo} o más"
        barra = "█" * round(40 * k / ancho)
        lineas.append(f"{etiqueta:>9} {k:>4} {100 * k / total:>5.1f} %  {barra}")
    return "\n".join(lineas)


def _temporada(c: float, s: pd.DataFrame) -> str:
    tiros = f"{len(s)} delanteros, mediana de {(s.tiros_1 + s.tiros_2).median():.0f}"
    if c <= 0:
        return f"r = {c:+.2f}, nada se repite ({tiros} tiros en la temporada)."
    return f"r = {c:+.2f} → {2 * c / (1 + c):.2f} ({tiros} tiros en la temporada)."


def _tramos() -> zip:
    return zip(CORTES[:-1], CORTES[1:], strict=True)


def main() -> None:
    t = cargar()

    # 1. Tiros por delantero, la temporada entera.
    n = t.groupby(["jugador", "liga"]).size()
    print(
        f"StatsBomb 2015/16, cinco ligas, delanteros, sin penaltis: {len(n)} "
        f"delanteros con algún tiro y {len(t)} tiros.\n"
    )
    print("== Tiros por delantero en la temporada")
    print(histograma(n))
    for lim in (10, 20, 50):
        bajo = n < lim
        print(
            f"   Por debajo de {lim} tiros: {bajo.sum()} de {len(n)} "
            f"({100 * bajo.mean():.0f} %), con el {100 * n[bajo].sum() / n.sum():.0f} %"
            " de los tiros."
        )
    print(
        f"   Mediana: {n.median():.0f} tiros; media: {n.mean():.1f}; máximo: {n.max()}."
    )

    # 2. Primera vuelta frente a segunda.
    r = por_vuelta(t)
    print(
        "\n== Primera vuelta frente a segunda: correlación entre las dos de cada "
        "medida, por delantero"
    )
    print(
        "   G-xG/t: goles menos xG por tiro (la finalización). xG/t: xG por tiro "
        "(la calidad de las ocasiones).\n"
        "   Azar: la correlación de G-xG/t si cada tiro fuera gol con la "
        "probabilidad de su xG (1.000 veces): media y el 95 % central.\n"
    )
    print(
        "Mín. tiros     n   G-xG/t mío [IC 95 %]      G-xG/t SB   Azar (95 %)"
        "            xG/t mío"
    )
    filas = []
    for m in MINIMOS:
        s = r[(r.tiros_1 >= m) & (r.tiros_2 >= m)]
        k = len(s)
        c_mio = s.gxt_1.corr(s.gxt_2)
        c_sb = s.gxt_sb_1.corr(s.gxt_sb_2)
        c_xgt = s.xgt_1.corr(s.xgt_2)
        lo, hi = intervalo(c_mio, k)
        sim = azar_vueltas(t, s.reset_index(drop=True), veces=1000)
        q = np.nanquantile(sim, [0.025, 0.975])
        filas.append(
            dict(
                minimo=m,
                n=k,
                r=c_mio,
                lo=lo,
                hi=hi,
                azar_lo=q[0],
                azar_hi=q[1],
                xgt=c_xgt,
            )
        )
        print(
            f"{m:>4} por vuelta {k:>4}   {c_mio:+.2f} [{lo:+.2f}, {hi:+.2f}]"
            f"      {c_sb:+.2f}       {np.nanmean(sim):+.2f} [{q[0]:+.2f}, {q[1]:+.2f}]"
            f"     {c_xgt:+.2f}"
        )

    print(
        "\n   De mitades a temporada entera (Spearman-Brown, 2r ÷ (1 + r)): la parte "
        "de la dispersión de G-xG/t que se repetiría; el resto, ruido."
    )
    for m in (10, 30):
        s = r[(r.tiros_1 >= m) & (r.tiros_2 >= m)]
        print(f"   {m} tiros o más por vuelta: {_temporada(s.gxt_1.corr(s.gxt_2), s)}")

    salida = raiz_por_defecto() / "salidas" / "vueltas-2015-16.csv"
    salida.parent.mkdir(parents=True, exist_ok=True)
    r.to_csv(salida, index=False, float_format="%.4f", encoding="utf-8")
    print(f"\nLa tabla por delantero y vuelta, en {salida} (fuera del repo).")
    for f in dibujar(n, r, pd.DataFrame(filas), salida.parent):
        print(f"Gráfico: {f}")


if __name__ == "__main__":
    main()
