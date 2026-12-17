import math

import numpy as np
import pandas as pd
import pytest

from escaner.graficos_lista import dibujar
from escaner.lista import (
    azar_segunda,
    calidad,
    candidatos,
    fuera_de_cero,
    limites_poisson,
    situacion,
    tabla_md,
)


@pytest.mark.parametrize(
    ("goles", "lo", "hi"),
    [(0, 0.0, 3.689), (1, 0.0253, 5.572), (10, 4.795, 18.390), (22, 13.787, 33.308)],
)
def test_limites_de_poisson_son_los_de_garwood(goles, lo, hi):
    # Valores de las tablas del intervalo exacto de Poisson al 95 %.
    a, b = limites_poisson(goles)
    assert math.isclose(a, lo, abs_tol=0.001) and math.isclose(b, hi, abs_tol=0.001)


def _vueltas():
    return pd.DataFrame(
        {
            "jugador": ["A", "B", "C", "D"],
            "nombre": ["A", "B", "C", "D"],
            "liga": ["L"] * 4,
            "tiros_1": [30, 20, 19, 40],
            "tiros_2": [20, 25, 60, 19],
            "goles_1": [2, 9, 9, 9],
            "goles_2": [3, 20, 3, 3],
            "xg_1": [4.0, 3.0, 1.0, 1.0],
            "xg_2": [3.0, 3.0, 3.0, 3.0],
            "sb_1": [4.0, 3.5, 1.0, 1.0],
            "sb_2": [3.0, 3.0, 3.0, 3.0],
        }
    )


def test_entran_los_que_llegan_al_minimo_en_las_dos_vueltas_y_en_orden():
    s = candidatos(_vueltas(), minimo=20)
    assert list(s.jugador) == ["B", "A"]
    assert list(s.dif_1) == [6.0, -2.0] and list(s.dif_sb_1) == [5.5, -2.0]


def test_el_intervalo_rodea_la_diferencia_y_se_cuentan_los_que_dejan_fuera_el_cero():
    s = candidatos(_vueltas(), minimo=20)
    for v in (1, 2):
        assert (s[f"lo_{v}"] < s[f"dif_{v}"]).all()
        assert (s[f"dif_{v}"] < s[f"hi_{v}"]).all()
    # B: 9 goles con 3 de xG (4,1 a 17,1) y 20 con 3; A, dentro las dos veces.
    assert fuera_de_cero(s, 1) == 1 and fuera_de_cero(s, 2) == 1


def test_el_azar_de_la_segunda_vuelta_solo_usa_al_grupo_y_esa_vuelta():
    t = pd.DataFrame(
        {
            "jugador": ["A"] * 200 + ["B"] * 100,
            "liga": "L",
            "vuelta": [1] * 100 + [2] * 100 + [2] * 100,
            "mio": [0.5] * 100 + [0.1] * 100 + [0.9] * 100,
        }
    )
    lo, hi = azar_segunda(t, t[t.jugador == "A"][["jugador", "liga"]], veces=4000)
    # 100 tiros a 0,1: desviación de 3, así que cerca de ±6.
    assert -7.5 < lo < -4.5 and 4.5 < hi < 7.5


def test_situacion_separa_la_falta_directa():
    t = pd.DataFrame(
        {
            "shot_type": ["Free Kick", "Open Play", "Open Play", "Open Play"],
            "play_pattern": [
                "From Free Kick",
                "From Free Kick",
                "From Counter",
                "From Keeper",
            ],
        }
    )
    assert list(situacion(t)) == [
        "Direct free kick",
        "Free kick, not direct",
        "Counter-attack",
        "Open play",
    ]


def test_calidad_en_metros():
    t = pd.DataFrame(
        {
            "jugador": ["A", "A", "B"],
            "distance": [10, 30, 20],
            "is_goal": [True, False, False],
            "mio": [0.3, 0.1, 0.1],
        }
    )
    q = calidad(t, "jugador")
    assert list(q.index) == ["A", "B"]
    assert math.isclose(q.metros["A"], 20 * 0.9144) and q.lejos["A"] == 0.5
    assert q.tiros["A"] == 2 and math.isclose(q.xgt["A"], 0.2) and q["gt"]["A"] == 0.5


def test_tabla_md_con_signo_menos_de_verdad():
    lineas = tabla_md(candidatos(_vueltas(), minimo=20)).splitlines()
    assert len(lineas) == 4 and lineas[1].startswith("|---|---|--:|")
    assert "−2.0 [−3.8, +3.2]" in lineas[3]


def test_dibujar_con_y_sin_logo(tmp_path):
    import matplotlib.pyplot as plt

    s = candidatos(_vueltas(), minimo=20)
    logo = tmp_path / "logo.png"
    plt.imsave(logo, np.zeros((20, 100, 3)))
    sin = dibujar(s.head(1), s.tail(1), tmp_path / "sin.png", None).read_bytes()
    con = dibujar(s.head(1), s.tail(1), tmp_path / "sub" / "con.png", logo)
    assert con.is_file() and con.read_bytes() != sin
    es = dibujar(s.head(1), s.tail(1), tmp_path / "es.png", None, "es")
    assert es.read_bytes() != sin
