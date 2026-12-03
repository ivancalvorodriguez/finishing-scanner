"""La ingesta de StatsBomb contra un partido inventado, con su formato.

`fixtures/statsbomb/` está hecho a mano: equipos, jugadores, ids y números
inventados, nada copiado de StatsBomb (cláusula 1.2.1 del acuerdo). Trae un
penalti, un cabezazo tras centro, un gol de primeras tras pase al hueco, un pase
atrás marcado también como centro, un tiro lejano sin pase, un gol en propia
puerta, un cambio, un expulsado, un cambio en el añadido de la primera parte, un
jugador que pasa de delantero a extremo y un convocado que no juega.

Las partes duran 46:30 y 48:00 (el reloj de la segunda va de 45:00 a 93:00): 94,5
minutos en total.
"""

import json
import math
from decimal import Decimal
from pathlib import Path

import pytest

from escaner import ingesta_statsbomb
from escaner.cache import Cache
from escaner.ingesta_statsbomb import (
    Partes,
    cargar_partido,
    cargar_todo,
    minutos_por_posicion,
    partes,
)
from escaner.statsbomb import (
    COMMIT_DATOS,
    statsbomb_alineaciones,
    statsbomb_eventos,
    statsbomb_partidos,
)

FIXTURES = Path(__file__).parent / "fixtures" / "statsbomb"
URL = f"https://github.com/hudl/open-data/blob/{COMMIT_DATOS}/data"
C = COMMIT_DATOS[:12]

PENALTI = "00000000-0000-4000-8000-000000000010"
CABEZAZO = "00000000-0000-4000-8000-000000000020"
AL_HUECO = "00000000-0000-4000-8000-000000000070"
PASE_ATRAS = "00000000-0000-4000-8000-000000000080"
LEJANO = "00000000-0000-4000-8000-000000000085"


def leer(nombre):
    return (FIXTURES / nombre).read_bytes()


@pytest.fixture
def cache(tmp_path):
    c = Cache(tmp_path)
    c.guardar(
        "statsbomb",
        f"{C}/matches/2/27",
        f"{URL}/matches/2/27.json",
        leer("matches.json"),
        statsbomb_partidos,
    )
    c.guardar(
        "statsbomb",
        f"{C}/events/900001",
        f"{URL}/events/900001.json",
        leer("events.json"),
        statsbomb_eventos,
    )
    c.guardar(
        "statsbomb",
        f"{C}/lineups/900001",
        f"{URL}/lineups/900001.json",
        leer("lineups.json"),
        statsbomb_alineaciones,
    )
    return c


@pytest.fixture
def entradas(cache):
    return (
        json.loads(leer("matches.json"))[0],
        cache.get("statsbomb", f"{C}/matches/2/27"),
        cache.get("statsbomb", f"{C}/events/900001"),
        cache.get("statsbomb", f"{C}/lineups/900001"),
    )


@pytest.fixture
def cargado(db, entradas):
    return cargar_partido(db, *entradas)


def tiro(db, id_):
    return db.execute(
        "SELECT shot_type, body_part, play_pattern, outcome, first_time, "
        "pass_category, is_penalty, is_goal, statsbomb_xg, x, y "
        "FROM statsbomb.shot WHERE id = %s",
        (id_,),
    ).fetchone()


def minutos(db):
    return dict(
        db.execute(
            "SELECT player_id, minutes FROM statsbomb.appearance ORDER BY player_id"
        ).fetchall()
    )


# Sin base de datos: el reloj y los minutos ------------------------------------


def test_partes_con_su_anadido():
    p = partes(json.loads(leer("events.json")))
    assert p == Partes(primera=46 * 60 + 30, segunda=48 * 60)
    assert p.transcurrido("46:00", 1) == 2760  # cambio en el añadido de la 1.ª
    assert p.transcurrido("45:00", 2) == p.primera  # empieza la segunda
    assert p.transcurrido("60:00", 2) == p.primera + 15 * 60


def test_sin_dos_partes_no_se_sigue():
    with pytest.raises(ValueError, match="dos partes"):
        partes([{"type": {"name": "Half End"}, "period": 1, "minute": 45, "second": 0}])


def test_minutos_de_quien_cambia_de_posicion():
    p = partes(json.loads(leer("events.json")))
    mixto = json.loads(leer("lineups.json"))[1]["lineup"][0]
    por_posicion, titular = minutos_por_posicion(mixto, p)
    assert por_posicion == {
        "Center Forward": Decimal("30.00"),
        "Right Wing": Decimal("64.50"),
    }
    assert titular


def test_tramos_mal_etiquetados_en_el_anadido_no_se_cuentan_dos_veces():
    # Como pasa en la 2015/16: un cambio en el 45:03 del añadido de la primera
    # parte, etiquetado como de la segunda, y el siguiente, ya bien, en el 46:05
    p = Partes(primera=49 * 60 + 3, segunda=47 * 60)
    tramos = [
        ("Left Center Forward", "00:00", 1, "45:03", 2),
        ("Center Forward", "45:03", 2, "46:05", 1),
        ("Right Wing Back", "46:05", 1, "62:48", 2),
        ("Left Center Forward", "62:48", 2, None, None),
    ]
    jugador = {
        "positions": [
            {
                "position": pos,
                "from": d,
                "from_period": dp,
                "to": h,
                "to_period": hp,
                "start_reason": "Starting XI" if d == "00:00" else "Tactical Shift",
            }
            for pos, d, dp, h, hp in tramos
        ]
    }
    por_posicion, _ = minutos_por_posicion(jugador, p)
    assert sum(por_posicion.values()) == Decimal(p.total) / 60  # todo el partido
    assert por_posicion["Center Forward"] == 0


# Ingesta ----------------------------------------------------------------------


def test_carga_todo(cargado):
    assert (cargado.tiros, cargado.apariciones) == (5, 7)


def test_minutos_de_las_alineaciones(db, cargado):
    assert minutos(db) == {
        101: Decimal("94.50"),  # todo el partido
        102: Decimal("61.50"),  # 46,5 + 15
        103: Decimal("33.00"),  # del 60:00 de la segunda al 93:00
        104: Decimal("30.00"),  # expulsado
        201: Decimal("94.50"),  # delantero y extremo
        202: Decimal("94.50"),
        203: Decimal("48.50"),  # entra en el 46:00 de la primera
    }  # el 105 no jugó: no tiene fila


def test_titulares(db, cargado):
    filas = db.execute(
        "SELECT player_id FROM statsbomb.appearance WHERE NOT started ORDER BY 1"
    ).fetchall()
    assert filas == [(103,), (203,)]


def test_guarda_los_tiros_tal_cual(db, cargado):
    assert tiro(db, PENALTI)[:4] == ("Penalty", "Right Foot", "Other", "Goal")
    assert tiro(db, CABEZAZO)[1:4] == ("Head", "Regular Play", "Saved")
    assert tiro(db, CABEZAZO)[8:] == (
        Decimal("0.1213"),
        Decimal("114.0"),
        Decimal("38.0"),
    )


def test_de_primeras_solo_si_lo_dice(db, cargado):
    assert tiro(db, AL_HUECO)[4] is True
    assert tiro(db, CABEZAZO)[4] is False  # StatsBomb no escribe el falso


@pytest.mark.parametrize(
    ("id_", "categoria"),
    [
        (PENALTI, "None"),
        (CABEZAZO, "Cross"),
        (AL_HUECO, "Through Ball"),
        (PASE_ATRAS, "Cut Back"),  # marcado también como centro
        (LEJANO, "None"),
    ],
)
def test_como_llega_el_pase(db, cargado, id_, categoria):
    assert tiro(db, id_)[5] == categoria


def test_penalti_y_gol(db, cargado):
    assert tiro(db, PENALTI)[6:8] == (True, True)
    assert tiro(db, AL_HUECO)[6:8] == (False, True)


def test_el_gol_en_propia_no_es_un_tiro(db, cargado):
    assert db.execute(
        "SELECT count(*) FROM statsbomb.shot WHERE player_id = 104"
    ).fetchone() == (0,)


def test_delanteros(db, cargado):
    filas = dict(
        db.execute(
            "SELECT player_id, is_forward FROM statsbomb.player_season"
        ).fetchall()
    )
    assert filas[101] and filas[103]
    assert not filas[102]  # extremo
    assert not filas[201]  # 30 de 94,5 minutos de delantero


def test_tiros_del_modelo(db, cargado):
    filas = {
        str(f[0]): f[1:]
        for f in db.execute(
            "SELECT id, distance, angle FROM statsbomb.model_shot"
        ).fetchall()
    }
    assert PENALTI not in filas and len(filas) == 4
    distancia, angulo = filas[AL_HUECO]  # desde (108, 40): de frente, a 12 yardas
    assert float(distancia) == pytest.approx(12)
    assert float(angulo) == pytest.approx(2 * math.atan(4 / 12))


def test_procedencia(db, cargado):
    filas = db.execute(
        "SELECT d.url FROM statsbomb.match m "
        "JOIN download d ON d.id IN (m.download_id, m.events_download_id, "
        "m.lineups_download_id) WHERE d.source_id = 2 ORDER BY d.url"
    ).fetchall()
    assert [f[0].rsplit("/data/", 1)[1] for f in filas] == [
        "events/900001.json",
        "lineups/900001.json",
        "matches/2/27.json",
    ]


def test_se_puede_repetir(db, entradas, cargado):
    again = cargar_partido(db, *entradas)
    assert (again.tiros, again.apariciones) == (0, 0)
    assert db.execute("SELECT count(*) FROM statsbomb.shot").fetchone() == (5,)


def test_competicion_fuera_del_escaner(db, entradas):
    partido, *resto = entradas
    otra = {**partido, "competition": {"competition_id": 43}}  # un Mundial
    with pytest.raises(ValueError, match="regla 2"):
        cargar_partido(db, otra, *resto)
    assert db.execute("SELECT count(*) FROM statsbomb.match").fetchone() == (0,)


def test_cargar_todo_desde_la_cache(db, cache, monkeypatch):
    monkeypatch.setattr(ingesta_statsbomb, "LIGAS", {2: (None, 1)})
    assert cargar_todo(db, cache) == {"partidos": 1, "tiros": 5, "apariciones": 7}


def test_cargar_todo_comprueba_los_partidos(db, cache, monkeypatch):
    monkeypatch.setattr(ingesta_statsbomb, "LIGAS", {2: (None, 380)})
    with pytest.raises(ValueError, match="1 partidos de 380"):
        cargar_todo(db, cache)


def test_url_del_env(tmp_path):
    env = tmp_path / ".env"
    assert ingesta_statsbomb.url_del_env(env) is None
    env.write_text("OTRA=1\nESCANER_DB_URL=postgresql://u:p@127.0.0.1:5433/e\n")
    assert ingesta_statsbomb.url_del_env(env) == "postgresql://u:p@127.0.0.1:5433/e"
