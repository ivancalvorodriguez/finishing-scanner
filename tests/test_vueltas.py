import math

import numpy as np
import pandas as pd

from escaner.vueltas import azar_vueltas, histograma, intervalo, por_vuelta, vuelta


def test_la_vuelta_sale_de_la_mitad_de_las_jornadas_de_cada_liga():
    jornada = pd.Series([1, 19, 20, 38, 17, 18, 34])
    ultima = pd.Series([38, 38, 38, 38, 34, 34, 34])
    assert list(vuelta(jornada, ultima)) == [1, 1, 2, 2, 1, 2, 2]


def _tiros():
    # A: 2 tiros en la 1.ª (1 gol) y 1 en la 2.ª; B, solo en la 1.ª.
    return pd.DataFrame(
        {
            "jugador": ["A", "A", "A", "B"],
            "liga": ["L", "L", "L", "L"],
            "vuelta": [1, 1, 2, 1],
            "is_goal": [True, False, False, True],
            "mio": [0.3, 0.1, 0.2, 0.5],
            "sb": [0.2, 0.2, 0.1, 0.4],
        }
    )


def test_por_vuelta_cuenta_cada_mitad():
    r = por_vuelta(_tiros()).set_index("jugador")
    assert r.loc["A", "tiros_1"] == 2 and r.loc["A", "tiros_2"] == 1
    assert r.loc["A", "goles_1"] == 1 and r.loc["A", "goles_2"] == 0
    assert math.isclose(r.loc["A", "gxt_1"], (1 - 0.4) / 2)
    assert math.isclose(r.loc["A", "gxt_sb_1"], (1 - 0.4) / 2)
    assert math.isclose(r.loc["A", "gxt_2"], -0.2)
    assert math.isclose(r.loc["A", "xgt_1"], 0.2)


def test_sin_tiros_en_una_vuelta_son_cero_tiros_y_sin_medida():
    r = por_vuelta(_tiros()).set_index("jugador")
    assert r.loc["B", "tiros_2"] == 0 and r.loc["B", "goles_2"] == 0
    assert math.isnan(r.loc["B", "gxt_2"]) and math.isnan(r.loc["B", "xgt_2"])


def test_intervalo_de_fisher():
    lo, hi = intervalo(0.0, 103)
    assert math.isclose(lo, -math.tanh(0.196)) and math.isclose(hi, math.tanh(0.196))
    assert all(math.isnan(x) for x in intervalo(0.5, 3))


def test_por_azar_la_correlacion_entre_vueltas_ronda_el_cero():
    rng = np.random.default_rng(1)
    filas = [
        (f"J{j}", "L", v, rng.uniform(0.05, 0.4))
        for j in range(60)
        for v in (1, 2)
        for _ in range(30)
    ]
    t = pd.DataFrame(filas, columns=["jugador", "liga", "vuelta", "mio"])
    t["sb"] = t.mio
    t["is_goal"] = rng.random(len(t)) < t.mio
    sim = azar_vueltas(t, por_vuelta(t), veces=300)
    assert abs(sim.mean()) < 0.03
    assert 0.08 < sim.std() < 0.2  # ≈ 1 ÷ √60


def test_histograma_reparte_todos():
    texto = histograma(pd.Series([1, 4, 5, 12, 150]))
    lineas = [linea.split() for linea in texto.splitlines()]
    cuentas = [int(p[p.index("%") - 2]) for p in lineas]  # la cuenta va antes del %
    assert sum(cuentas) == 5
    assert lineas[0][:2] == ["1-4", "2"] and lineas[-1][:4] == ["100", "o", "más", "1"]


def test_dibujar_saca_los_tres_png(tmp_path):
    from escaner.graficos_vueltas import dibujar

    rng = np.random.default_rng(2)
    filas = [
        (f"J{j}", "L", v, rng.uniform(0.05, 0.4))
        for j in range(30)
        for v in (1, 2)
        for _ in range(25)
    ]
    t = pd.DataFrame(filas, columns=["jugador", "liga", "vuelta", "mio"])
    t["sb"] = t.mio
    t["is_goal"] = rng.random(len(t)) < t.mio
    r = por_vuelta(t)
    resumen = pd.DataFrame(
        [
            dict(
                minimo=m,
                n=30,
                r=0.1,
                lo=-0.2,
                hi=0.4,
                azar_lo=-0.3,
                azar_hi=0.3,
                xgt=0.5,
            )
            for m in (5, 10)
        ]
    )
    rutas = dibujar(t.groupby(["jugador", "liga"]).size(), r, resumen, tmp_path)
    assert [f.name for f in rutas] == [
        "vueltas-1-tiros.png",
        "vueltas-2-correlacion.png",
        "vueltas-3-dispersion.png",
    ]
    assert all(f.stat().st_size > 10_000 for f in rutas)
