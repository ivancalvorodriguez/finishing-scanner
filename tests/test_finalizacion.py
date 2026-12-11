import numpy as np
import pandas as pd
import pytest

from escaner.finalizacion import azar, resumir


def tiros() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "jugador": ["A", "A", "A", "B", "B"],
            "liga": ["L1", "L1", "L1", "L1", "L2"],
            "minutos": [900.0, 900.0, 900.0, 300.0, 600.0],
            "is_goal": [True, False, True, False, True],
            "mio": [0.5, 0.1, 0.4, 0.2, 0.25],
            "sb": [0.6, 0.1, 0.3, 0.1, 0.5],
        }
    )


def test_resumir_una_fila_por_jugador_y_liga():
    r = resumir(tiros()).set_index(["jugador", "liga"])
    assert len(r) == 3  # B jugó en dos ligas: dos filas
    a = r.loc[("A", "L1")]
    assert (a.tiros, a.goles) == (3, 2)
    assert a.xg_mio == pytest.approx(1.0)
    assert a.g_menos_xg_mio == pytest.approx(1.0)
    assert a.g_menos_xg_sb == pytest.approx(1.0)
    assert a.xg_tiro_mio == pytest.approx(1 / 3)
    assert a.g_entre_xg_mio == pytest.approx(2.0)
    assert r.loc[("B", "L1")].goles == 0


def test_azar_marca_de_media_su_xg():
    t = tiros()
    r = resumir(t)
    sim = azar(t, r, veces=20_000)
    assert sim.shape == (3, 20_000)
    # si cada tiro es gol con la probabilidad de su xG, G ÷ xG vale 1 de media
    assert np.allclose(sim.mean(axis=1), 1, atol=0.03)
