"""Los gráficos de `escaner.vueltas`: tiros por delantero y vuelta frente a vuelta.

Tres PNG, en la carpeta que se le pase (la de salidas, fuera del repo: son dato
derivado de StatsBomb):

1. `vueltas-1-tiros.png`: histograma de tiros por delantero en la temporada.
2. `vueltas-2-correlacion.png`: la correlación entre vueltas según el mínimo de
   tiros, con su intervalo, al lado de la banda del azar simulado y de la del xG
   por tiro.
3. `vueltas-3-dispersion.png`: cada delantero, primera vuelta frente a segunda, en
   finalización y en calidad de ocasión, uno al lado de otro.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Paleta de referencia (skill dataviz): serie 1 azul, serie 2 naranja; tinta y rejilla.
AZUL, NARANJA = "#257de0", "#f47230"
TINTA, TINTA_2, REJILLA, GRIS = "#191919", "#666666", "#e6e6e6", "#cfcfcf"
FUENTE = (
    "Datos: StatsBomb Open Data, 2015/16, cinco ligas; delanteros, sin penaltis. "
    "xG: modelo propio del escáner, con la liga del delantero fuera del ajuste."
)
MINIMO_NUBE = 20
# Desplazamiento de cada etiqueta, por panel: (dx, dy) en puntos y alineación.
DESPLAZA = {
    ("gxt", "Zlatan Ibrahimović"): (-22, 12, "right"),
    ("gxt", "Luis Alberto Suárez Díaz"): (20, 10, "left"),
    ("gxt", "Robert Lewandowski"): (-30, 18, "right"),
    ("gxt", "Gonzalo Gerardo Higuaín"): (30, -4, "left"),
    ("gxt", "Edin Džeko"): (-20, -18, "right"),
    ("xgt", "Gonzalo Gerardo Higuaín"): (-30, 16, "right"),
    ("xgt", "Zlatan Ibrahimović"): (24, -22, "left"),
    ("xgt", "Robert Lewandowski"): (24, 12, "left"),
    ("xgt", "Luis Alberto Suárez Díaz"): (-20, 12, "right"),
    ("xgt", "Edin Džeko"): (-30, 14, "right"),
}
NOMBRES = {
    "Gonzalo Gerardo Higuaín": "Higuaín",
    "Robert Lewandowski": "Lewandowski",
    "Zlatan Ibrahimović": "Ibrahimović",
    "Luis Alberto Suárez Díaz": "Suárez",
    "Edin Džeko": "Džeko",
}


def _estilo(ax: plt.Axes) -> None:
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRIS)
    ax.tick_params(colors=TINTA_2, labelsize=9, length=0)
    ax.grid(axis="y", color=REJILLA, lw=0.8)
    ax.set_axisbelow(True)


def _titulo(fig: plt.Figure, titulo: str, sub: str) -> None:
    fig.text(0.02, 0.965, titulo, fontsize=14, fontweight="bold", color=TINTA, va="top")
    fig.text(0.02, 0.905, sub, fontsize=10, color=TINTA_2, va="top")
    fig.text(0.02, 0.02, FUENTE, fontsize=7.5, color=TINTA_2)


def tiros(n: pd.Series, carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.8, bottom=0.14)
    bordes = np.arange(0, n.max() + 5, 5)
    cuenta, _ = np.histogram(n, bordes)
    bajo = bordes[:-1] < 20
    ax.bar(
        bordes[:-1],
        cuenta,
        width=5,
        align="edge",
        color=np.where(bajo, AZUL, GRIS),
        edgecolor="white",
        linewidth=1.5,
    )
    ax.axvline(20, color=TINTA, lw=1, ls=(0, (3, 3)))
    k, total = int((n < 20).sum()), len(n)
    parte = 100 * n[n < 20].sum() / n.sum()
    ax.text(
        21.5,
        cuenta.max() * 0.97,
        f"{k} de {total} delanteros ({100 * k / total:.0f} %)\ntiran menos de 20 veces"
        f"\nen toda la temporada,\ny entre todos suman el {parte:.0f} % de los tiros",
        fontsize=9.5,
        color=TINTA,
        va="top",
    )
    ax.set_xlim(0, bordes[-1])
    ax.set_xlabel(
        "Tiros sin penalti en la temporada (tramos de 5)", color=TINTA_2, fontsize=9.5
    )
    ax.set_ylabel("Delanteros", color=TINTA_2, fontsize=9.5)
    _estilo(ax)
    _titulo(
        fig,
        "Cuatro de cada diez delanteros tiran menos de 20 veces en una temporada",
        f"{total} delanteros y {n.sum():,} tiros. Mediana: {n.median():.0f} tiros por "
        "delantero.".replace(",", "."),
    )
    f = carpeta / "vueltas-1-tiros.png"
    fig.savefig(f, facecolor="white")
    plt.close(fig)
    return f


def correlacion(filas: pd.DataFrame, carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=150)
    fig.subplots_adjust(left=0.08, right=0.8, top=0.8, bottom=0.2)
    x = np.arange(len(filas))
    ax.fill_between(
        x,
        filas.azar_lo,
        filas.azar_hi,
        color=GRIS,
        alpha=0.45,
        lw=0,
        label="Puro azar, simulado (95 % central)",
    )
    ax.axhline(0, color=TINTA_2, lw=0.8)
    ax.plot(
        x,
        filas.xgt,
        color=NARANJA,
        lw=2,
        marker="o",
        ms=8,
        markeredgecolor="white",
        markeredgewidth=2,
        label="Calidad de ocasión (xG por tiro)",
    )
    ax.errorbar(
        x,
        filas.r,
        yerr=[filas.r - filas.lo, filas.hi - filas.r],
        color=AZUL,
        lw=2,
        marker="o",
        ms=8,
        markeredgecolor="white",
        markeredgewidth=2,
        capsize=0,
        elinewidth=1.5,
        label="Finalización (goles − xG por tiro), IC 95 %",
    )
    # Etiquetas directas al final de cada serie.
    fin = x[-1] + 0.25
    ax.text(
        fin,
        filas.xgt.iloc[-1],
        "Calidad de ocasión:\nse repite",
        color=TINTA,
        fontsize=9.5,
        va="center",
    )
    ax.text(
        fin,
        filas.r.iloc[-1],
        "Finalización:\ncasi no se repite",
        color=TINTA,
        fontsize=9.5,
        va="center",
    )
    ax.text(
        fin,
        filas.azar_lo.iloc[-1] + 0.02,
        "Lo que da\nel puro azar",
        color=TINTA_2,
        fontsize=9,
        va="center",
    )
    ax.set_xticks(
        x,
        [
            f"{m} o más\n({k} delant.)"
            for m, k in zip(filas.minimo, filas.n, strict=True)
        ],
    )
    ax.set_xlim(-0.3, x[-1] + 0.2)
    ax.set_ylim(-0.4, 1)
    ax.set_xlabel("Tiros mínimos en cada vuelta", color=TINTA_2, fontsize=9.5)
    ax.set_ylabel("Correlación, 1.ª vuelta frente a 2.ª", color=TINTA_2, fontsize=9.5)
    _estilo(ax)
    ax.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=TINTA)
    ax.yaxis.set_major_formatter(
        lambda v, _p: f"{v:.1f}".replace(".", ",").replace("-", "−")
    )
    _titulo(
        fig,
        "Lo que un delantero finaliza de más no se repite; desde dónde tira, sí",
        "Correlación entre la primera vuelta y la segunda, por delantero: "
        "cerca de 0, ruido; cerca de 1, se repite.",
    )
    f = carpeta / "vueltas-2-correlacion.png"
    fig.savefig(f, facecolor="white")
    plt.close(fig)
    return f


def dispersion(r: pd.DataFrame, carpeta: Path) -> Path:
    s = r[(r.tiros_1 >= MINIMO_NUBE) & (r.tiros_2 >= MINIMO_NUBE)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), dpi=150)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.78, bottom=0.14, wspace=0.25)
    paneles = [
        ("gxt", "Finalización: goles − xG por tiro", "{:+.2f}"),
        ("xgt", "Calidad de ocasión: xG por tiro", "{:.2f}"),
    ]
    for ax, (c, titulo, fmt) in zip(axes, paneles, strict=True):
        a, b = s[f"{c}_1"], s[f"{c}_2"]
        lo = min(a.min(), b.min())
        hi = max(a.max(), b.max())
        pad = (hi - lo) * 0.06
        ax.plot(
            [lo - pad, hi + pad], [lo - pad, hi + pad], color=GRIS, lw=1, ls=(0, (4, 3))
        )
        ax.scatter(a, b, s=40, color=AZUL, alpha=0.75, edgecolor="white", linewidth=1)
        for nombre, corto in NOMBRES.items():
            fila = s[s.jugador == nombre]
            if len(fila):
                dx, dy, ha = DESPLAZA.get((c, nombre), (20, 12, "left"))
                xy = (fila[f"{c}_1"].iloc[0], fila[f"{c}_2"].iloc[0])
                ax.scatter(
                    *xy, s=40, color=AZUL, edgecolor=TINTA, linewidth=1.2, zorder=3
                )
                ax.annotate(
                    corto,
                    xy,
                    xytext=(dx, dy),
                    textcoords="offset points",
                    fontsize=8,
                    color=TINTA,
                    ha=ha,
                    va="center",
                    arrowprops=dict(
                        arrowstyle="-", color=TINTA_2, lw=0.7, shrinkA=1, shrinkB=4
                    ),
                )
        ax.set_xlim(lo - pad, hi + pad)
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_aspect("equal")
        ax.set_title(
            f"{titulo}\nr = {a.corr(b):+.2f}".replace(".", ","),
            loc="left",
            fontsize=10.5,
            color=TINTA,
        )
        ax.set_xlabel("1.ª vuelta", color=TINTA_2, fontsize=9.5)
        ax.set_ylabel("2.ª vuelta", color=TINTA_2, fontsize=9.5)
        for eje in (ax.xaxis, ax.yaxis):
            eje.set_major_formatter(
                lambda v, _p, f=fmt: f.format(v).replace(".", ",").replace("-", "−")
            )
        _estilo(ax)
        ax.grid(axis="x", color=REJILLA, lw=0.8)
    _titulo(
        fig,
        "Cada punto, un delantero: primera vuelta frente a segunda",
        f"{len(s)} delanteros con {MINIMO_NUBE} tiros o más en cada vuelta. En la "
        "diagonal, los que repiten exactamente.",
    )
    f = carpeta / "vueltas-3-dispersion.png"
    fig.savefig(f, facecolor="white")
    plt.close(fig)
    return f


def dibujar(n: pd.Series, r: pd.DataFrame, filas: pd.DataFrame, carpeta: Path) -> list:
    """Los tres gráficos; devuelve sus rutas."""
    carpeta.mkdir(parents=True, exist_ok=True)
    return [tiros(n, carpeta), correlacion(filas, carpeta), dispersion(r, carpeta)]
