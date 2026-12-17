"""La primera lista del escáner (entregable 1): StatsBomb 2015/16, sin encoger.

Los delanteros que más se desvían de su xG en la primera vuelta, por arriba y por
abajo, con lo que hicieron en la segunda al lado. Entran los que tienen al menos
`MINIMO` tiros sin penalti en cada vuelta. Cada número lleva sus tiros y su
intervalo (regla 1).

El intervalo del 95 % es el exacto de Poisson para los goles (Garwood) menos el xG,
que se toma como fijo: el mismo supuesto que `docs/encogimiento.md`, G ~ Poisson(θ·X).
Es algo más ancho de lo justo, porque un tiro no puede acabar en dos goles.

Además, la calidad de tiro: por situación de la jugada y por delantero.

Uso: `python -m escaner.lista [--logo fichero.png]`, con la base en `ESCANER_DB_URL`
(o en el `.env`). La lista completa va a `<ESCANER_CACHE>/salidas/`, fuera del repo;
las figuras, en inglés y en español, a `docs/img/`. Sin `--logo` avisa: lo que se
publica lleva el logo de StatsBomb (cláusula 1.4 de su acuerdo).
"""

import argparse
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg

from escaner.cache import raiz_por_defecto
from escaner.graficos_lista import dibujar
from escaner.ingesta_statsbomb import url_del_env
from escaner.vueltas import cargar, por_vuelta

MINIMO = 20
CUANTOS = 10
METROS = 0.9144  # una yarda
LEJOS = 25  # metros
IMAGENES = Path(__file__).resolve().parents[2] / "docs" / "img"
FIGURAS = {"en": "first-list.png", "es": "first-list_es.png"}


def _cola(k: int, media: float) -> float:
    """P(N <= k) con N ~ Poisson(media)."""
    termino = suma = math.exp(-media)
    for i in range(1, k + 1):
        termino *= media / i
        suma += termino
    return suma


def limites_poisson(goles: int, nivel: float = 0.95) -> tuple[float, float]:
    """Intervalo exacto (Garwood) de la media de una Poisson, por bisección."""
    a = (1 - nivel) / 2

    def media(k: int, cola: float) -> float:
        lo, hi = 0.0, 10.0 * k + 20
        for _ in range(100):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if _cola(k, m) > cola else (lo, m)
        return (lo + hi) / 2

    return (0.0 if goles == 0 else media(goles - 1, 1 - a), media(goles, a))


def candidatos(r: pd.DataFrame, minimo: int = MINIMO) -> pd.DataFrame:
    """Los que llegan al mínimo en las dos vueltas, del que más supera su xG al que
    menos en la primera. `dif_1` es goles menos xG; `lo_1` y `hi_1`, su intervalo.
    """
    s = r[(r.tiros_1 >= minimo) & (r.tiros_2 >= minimo)].copy()
    for v in (1, 2):
        lim = np.array([limites_poisson(g) for g in s[f"goles_{v}"]]).reshape(-1, 2)
        s[f"dif_{v}"] = s[f"goles_{v}"] - s[f"xg_{v}"]
        s[f"dif_sb_{v}"] = s[f"goles_{v}"] - s[f"sb_{v}"]
        s[f"lo_{v}"] = lim[:, 0] - s[f"xg_{v}"]
        s[f"hi_{v}"] = lim[:, 1] - s[f"xg_{v}"]
    return s.sort_values("dif_1", ascending=False, ignore_index=True)


def azar_segunda(
    t: pd.DataFrame, g: pd.DataFrame, veces: int = 10_000, semilla: int = 0
) -> tuple[float, float]:
    """El 95 % central de G - xG del grupo `g` en la segunda vuelta, por puro azar.

    Cada tiro es gol con la probabilidad de su xG (el del escáner).
    """
    clave = pd.MultiIndex.from_frame(t[["jugador", "liga"]])
    dentro = clave.isin(pd.MultiIndex.from_frame(g[["jugador", "liga"]]))
    p = t.mio.to_numpy(float)[dentro & (t.vuelta == 2).to_numpy()]
    rng = np.random.default_rng(semilla)
    sim = np.array([(rng.random(len(p)) < p).sum() for _ in range(veces)]) - p.sum()
    return tuple(np.quantile(sim, [0.025, 0.975]))


def fuera_de_cero(s: pd.DataFrame, v: int) -> int:
    """Cuántos intervalos de la vuelta `v` dejan fuera el cero."""
    return int(((s[f"lo_{v}"] > 0) | (s[f"hi_{v}"] < 0)).sum())


def fuera_por_azar(
    t: pd.DataFrame, s: pd.DataFrame, veces: int = 2000, semilla: int = 0
) -> float:
    """Cuántos intervalos de la primera vuelta dejarían fuera el cero, de media, si
    todos marcaran su xG."""
    rng = np.random.default_rng(semilla)
    clave = pd.MultiIndex.from_frame(t[["jugador", "liga"]])
    fila = pd.MultiIndex.from_frame(s[["jugador", "liga"]]).get_indexer(clave)
    dentro = (fila >= 0) & (t.vuelta == 1).to_numpy()
    fila, p = fila[dentro], t.mio.to_numpy(float)[dentro]
    lim = np.array([limites_poisson(k) for k in range(100)])
    x, total = s.xg_1.to_numpy(), 0
    for _ in range(veces):
        g = np.bincount(fila, rng.random(len(p)) < p, minlength=len(s)).astype(int)
        total += ((lim[g, 0] > x) | (lim[g, 1] < x)).sum()
    return total / veces


def situacion(t: pd.DataFrame) -> pd.Series:
    """Cómo empezó la jugada del tiro (`play_pattern`), con la falta directa aparte."""
    nombres = {
        "From Corner": "Corner",
        "From Free Kick": "Free kick, not direct",
        "From Throw In": "Throw-in",
        "From Counter": "Counter-attack",
    }
    s = t.play_pattern.map(nombres).fillna("Open play")
    return s.mask(t.shot_type == "Free Kick", "Direct free kick")


def calidad(t: pd.DataFrame, por: list[str] | pd.Series) -> pd.DataFrame:
    """Tiros, xG por tiro, goles por tiro, distancia mediana (m) y % desde lejos."""
    d = t.assign(m=t.distance.astype(float) * METROS, gol=t.is_goal.astype(float))
    r = d.assign(lejos=d.m >= LEJOS).groupby(por)
    r = r.agg(
        tiros=("gol", "size"),
        xgt=("mio", "mean"),
        gt=("gol", "mean"),
        metros=("m", "median"),
        lejos=("lejos", "mean"),
    )
    return r.sort_values("xgt", ascending=False)


def nombres_cortos() -> dict[str, str]:
    """El nombre por el que se conoce al jugador, si StatsBomb lo da."""
    url = os.environ.get("ESCANER_DB_URL") or url_del_env()
    with psycopg.connect(url) as conn:
        cur = conn.execute(
            "SELECT name, coalesce(nickname, name) FROM statsbomb.player"
        )
        return {**dict(cur.fetchall()), "Javier Hernández Balcázar": "Javier Hernández"}


def tabla_md(s: pd.DataFrame) -> str:
    """La lista en Markdown y en inglés, para `docs/first-list.md`."""
    lineas = [
        "| Forward | League | Shots | Goals | xG | Goals − xG [95%] "
        "| Shots | Goals | xG | Goals − xG [95%] |",
        "|---|---|--:|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for _, f in s.iterrows():
        celdas = [f.nombre, f.liga]
        for v in (1, 2):
            celdas += [
                f"{f[f'tiros_{v}']}",
                f"{f[f'goles_{v}']}",
                f"{f[f'xg_{v}']:.1f}",
                f"{f[f'dif_{v}']:+.1f} [{f[f'lo_{v}']:+.1f}, {f[f'hi_{v}']:+.1f}]",
            ]
            celdas[-1] = celdas[-1].replace("-", "−")
        lineas.append("| " + " | ".join(celdas) + " |")
    return "\n".join(lineas)


def main() -> None:
    ap = argparse.ArgumentParser(description="La primera lista del escáner.")
    ap.add_argument("--logo", type=Path, help="logo de StatsBomb (PNG)")
    logo = ap.parse_args().logo
    if logo and not logo.is_file():
        ap.error(f"no existe el logo: {logo}")

    t, cortos = cargar(), nombres_cortos()
    r = por_vuelta(t)
    r["nombre"] = r.jugador.map(cortos)
    s = candidatos(r)
    arriba, abajo = s.head(CUANTOS), s.tail(CUANTOS).iloc[::-1]
    print(
        f"{len(s)} delanteros con {MINIMO} tiros o más en cada vuelta, de {len(r)}; "
        f"{int((r.tiros_1 >= MINIMO).sum())} llegan en la primera.\n"
    )
    for titulo, g in (("Por encima", arriba), ("Por debajo", abajo)):
        lo, hi = azar_segunda(t, g)
        print(f"== {titulo} de su xG en la primera vuelta\n{tabla_md(g)}")
        print(
            f"Los {len(g)} juntos: {g.dif_1.sum():+.1f} en la primera y "
            f"{g.dif_2.sum():+.1f} en la segunda (por azar, de {lo:+.1f} a {hi:+.1f}). "
            f"Con el xG de StatsBomb: {g.dif_sb_1.sum():+.1f} y "
            f"{g.dif_sb_2.sum():+.1f}.\n"
        )
    print(
        f"Intervalos que dejan fuera el cero: {fuera_de_cero(s, 1)} en la primera "
        f"vuelta y {fuera_de_cero(s, 2)} en la segunda, de {len(s)}; por azar, "
        f"{fuera_por_azar(t, s):.1f} de media. Correlación de G - xG entre vueltas: "
        f"{s.dif_1.corr(s.dif_2):+.2f}."
    )

    por_tiro = {"xgt": "{:.3f}", "gt": "{:.3f}", "metros": "{:.1f}", "lejos": "{:.0%}"}
    formato = {c: f.format for c, f in por_tiro.items()}
    print(f"\n== Calidad de tiro por situación, los {len(r)} delanteros")
    print(calidad(t, situacion(t).rename("situacion")).to_string(formatters=formato))
    q = calidad(t, ["jugador", "liga"]).reset_index()
    q = q.merge(s[["jugador", "liga", "nombre"]], on=["jugador", "liga"])
    q = q[["nombre", "liga", "tiros", "xgt", "gt", "metros", "lejos"]]
    print(f"\n== Calidad de tiro por delantero, los {len(s)}, la temporada entera")
    for g in (q.head(CUANTOS), q.tail(CUANTOS)):
        print(g.to_string(index=False, formatters=formato))
    print(q.sort_values("lejos").tail(5).to_string(index=False, formatters=formato))

    salida = raiz_por_defecto() / "salidas" / "lista-2015-16.csv"
    salida.parent.mkdir(parents=True, exist_ok=True)
    s.to_csv(salida, index=False, float_format="%.4f", encoding="utf-8")
    print(f"\nLa lista completa, en {salida} (fuera del repo).")
    for idioma, f in FIGURAS.items():
        print(f"Figura: {dibujar(arriba, abajo, IMAGENES / f, logo, idioma)}")
    if not logo:
        print("OJO: las figuras van sin el logo de StatsBomb. No las publiques así.")


if __name__ == "__main__":
    main()
