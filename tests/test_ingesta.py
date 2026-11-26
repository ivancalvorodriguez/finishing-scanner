"""La ingesta de Understat contra un partido inventado, con la forma de su API.

`fixtures/understat/partido_inventado.json` está hecho a mano: equipos, jugadores y
números inventados, nada copiado de Understat. Trae un penalti, un remate de cabeza
tras centro, un gol tras pase en profundidad, un tiro desde fuera del área, un gol en
propia puerta y un cabezazo a la salida de un córner.
"""

import json
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

from escaner.cache import Cache, PayloadInvalido, understat_partido
from escaner.ingesta import cargar_partido

PARTIDO = Path(__file__).parent / "fixtures" / "understat" / "partido_inventado.json"
URL = "https://understat.com/match/90001"


@pytest.fixture
def entrada(tmp_path):
    return Cache(tmp_path).guardar(
        "understat", "partido/90001", URL, PARTIDO.read_bytes(), understat_partido
    )


@pytest.fixture
def cargado(db, entrada):
    return cargar_partido(db, entrada, "EPL")


def tiro(db, understat_id):
    return db.execute(
        "SELECT situation, shot_type, last_action, result, x, y, xg, assisted_by "
        "FROM shot WHERE understat_id = %s",
        (understat_id,),
    ).fetchone()


def radar(db, nombre):
    cur = db.execute("SELECT * FROM player_finishing WHERE name = %s", (nombre,))
    columnas = [c.name for c in cur.description]
    return dict(zip(columnas, cur.fetchone(), strict=True))


# Ingesta ----------------------------------------------------------------------


def test_carga_todo(cargado):
    assert (cargado.tiros, cargado.minutos, cargado.jugadores) == (6, 5, 5)


def test_guarda_los_tiros_tal_cual(db, cargado):
    assert tiro(db, 700001)[:4] == ("Penalty", "RightFoot", "Standard", "Goal")
    assert tiro(db, 700002) == (
        "OpenPlay",
        "Head",
        "Cross",
        "SavedShot",
        Decimal("0.93"),
        Decimal("0.52"),
        Decimal("0.12"),
        "Extremo Dos",
    )
    assert tiro(db, 700003)[2] == "Throughball"
    assert tiro(db, 700005)[3] == "OwnGoal"
    assert tiro(db, 700006)[:3] == ("FromCorner", "Head", "Aerial")


def test_partido_con_liga_temporada_y_resultado(db, cargado):
    fila = db.execute(
        "SELECT l.understat_code, s.label, m.kickoff::text, h.name, a.name, "
        "m.home_goals, m.away_goals FROM match m "
        "JOIN league l ON l.id = m.league_id "
        "JOIN season s ON s.start_year = m.season "
        "JOIN team h ON h.id = m.home_team_id JOIN team a ON a.id = m.away_team_id "
        "WHERE m.understat_id = 90001"
    ).fetchone()
    assert fila == (
        "EPL",
        "2026/27",
        "2026-11-21 16:15:00",
        "Atlético Inventado",
        "Deportivo Ficticio",
        3,
        0,
    )


def test_cada_fila_lleva_su_procedencia(db, cargado, entrada):
    url, sha, clave = db.execute(
        "SELECT url, sha256, cache_key FROM download"
    ).fetchone()
    assert (url, sha, clave) == (URL, entrada.sha256, "understat/partido/90001")
    for tabla in ("team", "player", "match", "shot", "appearance"):
        sin = db.execute(
            f"SELECT count(*) FROM {tabla} t LEFT JOIN download d "
            "ON d.id = t.download_id WHERE d.url IS DISTINCT FROM %s",
            (URL,),
        ).fetchone()[0]
        assert sin == 0, tabla


def test_repetir_no_duplica(db, entrada, cargado):
    otra = cargar_partido(db, entrada, "EPL")
    assert (otra.tiros, otra.minutos, otra.jugadores) == (0, 0, 0)
    assert db.execute("SELECT count(*) FROM shot").fetchone()[0] == 6
    assert db.execute("SELECT count(*) FROM download").fetchone()[0] == 1


def test_liga_fuera_del_escaner(db, entrada):
    with pytest.raises(ValueError, match="regla 2"):
        cargar_partido(db, entrada, "RFPL")
    assert db.execute("SELECT count(*) FROM download").fetchone()[0] == 0


def test_un_valor_raro_no_deja_nada_a_medias(db, tmp_path):
    datos = json.loads(PARTIDO.read_text(encoding="utf-8"))
    datos["shots"]["a"][1]["situation"] = "Rabona"  # no está en el CHECK
    entrada = Cache(tmp_path).guardar(
        "understat",
        "partido/90001",
        URL,
        json.dumps(datos).encode(),
        understat_partido,
    )
    with pytest.raises(psycopg.errors.CheckViolation):
        cargar_partido(db, entrada, "EPL")
    for tabla in ("download", "match", "shot", "appearance", "player"):
        assert db.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0] == 0


# La caché, con el formato de partido -------------------------------------------


def test_la_cache_rechaza_la_pagina_de_mantenimiento(tmp_path):
    with pytest.raises(PayloadInvalido, match="HTML"):
        Cache(tmp_path).guardar(
            "understat",
            "partido/90001",
            URL,
            b"<!DOCTYPE html><h1>We will come back soon</h1>",
            understat_partido,
        )
    assert not any(tmp_path.rglob("*"))


@pytest.mark.parametrize(
    "romper",
    [
        lambda d: d.pop("rosters"),
        lambda d: d["match_info"].pop("season"),
        lambda d: d["rosters"]["h"]["5001"].pop("time"),
        lambda d: d["shots"]["h"][0].pop("lastAction"),
        lambda d: d["shots"].pop("a"),
    ],
    ids=["sin-rosters", "sin-temporada", "sin-minutos", "sin-lastAction", "sin-a"],
)
def test_partido_incompleto_no_entra(romper):
    datos = json.loads(PARTIDO.read_text(encoding="utf-8"))
    romper(datos)
    with pytest.raises(PayloadInvalido):
        understat_partido(json.dumps(datos).encode())


# El radar ------------------------------------------------------------------------


def test_el_radar_sale_sin_penaltis(db, cargado):
    r = radar(db, "Delantero Uno")
    # 3 tiros, uno de penalti: quedan 2, con 0,12 + 0,35 de xG y un gol
    assert (r["np_shots"], r["npxg"], r["np_goals"]) == (2, Decimal("0.47"), 1)
    assert r["minutes"] == 90  # la n, al lado
    assert r["np_shots_p90"] == Decimal("2.00")
    assert r["npxg_per_shot"] == Decimal("0.235")
    assert r["pct_headers"] == Decimal("0.500")
    assert r["pct_after_throughball"] == Decimal("0.500")
    assert r["pct_after_cross"] == Decimal("0.500")
    assert r["pct_in_box"] == Decimal("1.000")
    assert r["np_goals_minus_npxg"] == Decimal("0.53")


def test_el_gol_en_propia_no_es_finalizacion(db, cargado):
    r = radar(db, "Defensa Tres")
    assert (r["np_shots"], r["np_goals"], r["npxg"]) == (0, 0, 0)
    assert r["npxg_per_shot"] is None  # sin tiros no hay media que dar


def test_tiro_de_fuera_del_area(db, cargado):
    r = radar(db, "Extremo Dos")
    assert (r["np_shots"], r["pct_in_box"], r["minutes"]) == (1, Decimal("0.000"), 78)


def test_quien_no_tira_sale_con_sus_minutos(db, cargado):
    r = radar(db, "Suplente Cinco")
    assert (r["np_shots"], r["minutes"], r["np_shots_p90"]) == (0, 12, Decimal("0.00"))
