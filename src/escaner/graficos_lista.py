"""La figura de la primera lista, en inglés: primera vuelta al lado de la segunda."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from escaner.graficos_vueltas import AZUL, GRIS, REJILLA, TINTA, TINTA_2  # noqa: E402

TITULO = "Hot and cold finishers at the halfway point: did it last?"


def _panel(ax: plt.Axes, s: pd.DataFrame, y: np.ndarray, v: int, titulo: str) -> None:
    dif, lo, hi = (s[f"{c}_{v}"].to_numpy(float) for c in ("dif", "lo", "hi"))
    ax.axvline(0, color=TINTA_2, lw=1)
    ax.hlines(y, lo, hi, color=AZUL, lw=2, alpha=0.35)
    ax.scatter(dif, y, s=64, color=AZUL, edgecolor="white", linewidth=1.5, zorder=3)
    for yy, n, g in zip(y, s[f"tiros_{v}"], s[f"goles_{v}"], strict=True):
        ax.text(
            1.02,
            yy,
            f"{n} / {g}",
            transform=ax.get_yaxis_transform(),
            fontsize=9,
            color=TINTA_2,
            va="center",
        )
    ax.text(
        1.02,
        1.005,
        "Shots / goals",
        transform=ax.transAxes,
        fontsize=8.5,
        color=TINTA_2,
        va="bottom",
    )
    ax.set_title(titulo, loc="left", fontsize=11, color=TINTA, pad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRIS)
    ax.tick_params(colors=TINTA_2, labelsize=9, length=0)
    ax.grid(axis="x", color=REJILLA, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Goals minus xG", fontsize=9.5, color=TINTA_2)
    ax.xaxis.set_major_formatter(
        lambda x, _p: f"{x:+.0f}".replace("-", "−") if round(x) else "0"
    )


def dibujar(
    arriba: pd.DataFrame, abajo: pd.DataFrame, fichero: Path, logo: Path | None
) -> Path:
    """Los de arriba y los de abajo, cada uno con sus dos vueltas. Devuelve la ruta."""
    s = pd.concat([arriba, abajo], ignore_index=True)
    # Un hueco entre los dos grupos.
    y = -np.arange(len(s), dtype=float)
    y[len(arriba) :] -= 1.2
    fig, axes = plt.subplots(1, 2, figsize=(11, 9), dpi=160, sharex=True, sharey=True)
    fig.subplots_adjust(left=0.2, right=0.92, top=0.85, bottom=0.15, wspace=0.28)
    _panel(axes[0], s, y, 1, "First half of the season")
    _panel(axes[1], s, y, 2, "Second half of the season")
    axes[0].set_yticks(y, s.nombre, fontsize=10, color=TINTA)
    axes[0].set_ylim(y[-1] - 0.7, 0.7)
    fig.text(0.02, 0.965, TITULO, fontsize=15, fontweight="bold", color=TINTA, va="top")
    fig.text(
        0.02,
        0.925,
        f"The {len(arriba)} forwards furthest above their xG in the first half of "
        f"2015/16, the {len(abajo)} furthest below,\nand the same players after it. "
        "Line: 95% interval. If it crosses zero, luck alone could explain it.",
        fontsize=10,
        color=TINTA_2,
        va="top",
    )
    fig.text(
        0.02,
        0.03,
        "Data: Hudl Statsbomb open data, 2015/16, big five leagues. Penalties excluded."
        "\nForwards with 20+ shots in each half. xG: my own model, "
        "with no tracking data or player positions.\nRaw numbers, no shrinkage yet. "
        "Iván Calvo Rodríguez",
        fontsize=8.5,
        color=TINTA_2,
    )
    if logo:
        ax = fig.add_axes((0.74, 0.02, 0.24, 0.065), anchor="E")
        ax.imshow(plt.imread(logo))
        ax.axis("off")
    fichero.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fichero, facecolor="white")
    plt.close(fig)
    return fichero
