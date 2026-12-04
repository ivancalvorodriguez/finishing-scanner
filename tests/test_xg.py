import numpy as np
import pandas as pd
import pytest

from escaner.xg import ajustar, disenar, log_loss, predecir


def test_ajustar_recupera_los_coeficientes():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"intercepto": 1.0, "x": rng.normal(size=50_000)})
    b = np.array([-2.0, 0.8])
    y = (rng.random(50_000) < predecir(X.to_numpy(), b)).astype(float)
    assert np.allclose(ajustar(X, y), b, atol=0.05)


def test_disenar():
    t = pd.DataFrame(
        {
            "distance": [10.0, 25.0],
            "angle": [0.6, 0.2],
            "body_part": ["Head", "Left Foot"],
            "first_time": [True, False],
            "shot_type": ["Open Play", "Free Kick"],
            "play_pattern": ["From Corner", "From Free Kick"],
            "pass_category": ["Cross", "None"],
        }
    )
    X = disenar(t)
    assert X.loc[0, ["cabeza", "de_primeras", "balon_parado", "pase_cross"]].eq(1).all()
    # la falta directa gana al patrón de la jugada; sin pase, todo a cero
    assert X.loc[1, "falta_directa"] == 1 and X.loc[1, "balon_parado"] == 0
    assert X.filter(like="pase_").loc[1].eq(0).all()


def test_log_loss():
    assert log_loss(np.array([1.0, 0.0]), np.array([0.5, 0.5])) == pytest.approx(
        np.log(2)
    )
