"""El esquema, contra un Postgres de verdad (hace falta Docker)."""

from collections.abc import Callable

import psycopg
import pytest

SHA = "a" * 64


@pytest.fixture
def descarga(db: psycopg.Connection) -> Callable[..., int]:
    def crear(url: str = "https://understat.com/x", sha: str = SHA) -> int:
        return db.execute(
            "INSERT INTO download (source_id, url, fetched_at, sha256, cache_key) "
            "VALUES (1, %s, now(), %s, 'x') RETURNING id",
            (url, sha),
        ).fetchone()[0]

    return crear


@pytest.fixture
def partido(db, descarga) -> dict[str, int]:
    """Un partido inventado con dos equipos y un jugador."""
    d = descarga()
    db.execute("INSERT INTO season (start_year) VALUES (2026)")
    local, visitante = (
        db.execute(
            "INSERT INTO team (understat_id, name, download_id) "
            "VALUES (%s, %s, %s) RETURNING id",
            (uid, nombre, d),
        ).fetchone()[0]
        for uid, nombre in ((1, "Local FC"), (2, "Visitante FC"))
    )
    jugador = db.execute(
        "INSERT INTO player (understat_id, name, download_id) "
        "VALUES (10, 'Jugador Inventado', %s) RETURNING id",
        (d,),
    ).fetchone()[0]
    match = db.execute(
        "INSERT INTO match (understat_id, league_id, season, kickoff, home_team_id, "
        "away_team_id, home_goals, away_goals, download_id) "
        "VALUES (100, 1, 2026, '2026-11-21 15:00', %s, %s, 1, 0, %s) RETURNING id",
        (local, visitante, d),
    ).fetchone()[0]
    return {"descarga": d, "local": local, "jugador": jugador, "partido": match}


def tiro(db, p, **cambios) -> int:
    fila = {
        "understat_id": 1000,
        "match_id": p["partido"],
        "player_id": p["jugador"],
        "side": "h",
        "minute": 10,
        "x": 0.9,
        "y": 0.5,
        "xg": 0.3,
        "result": "Goal",
        "situation": "OpenPlay",
        "shot_type": "Head",
        "last_action": "Cross",
        "assisted_by": None,
        "download_id": p["descarga"],
    } | cambios
    columnas = ", ".join(fila)
    marcas = ", ".join(f"%({c})s" for c in fila)
    return db.execute(
        f"INSERT INTO shot ({columnas}) VALUES ({marcas}) RETURNING id", fila
    ).fetchone()[0]


def test_cinco_ligas_y_ninguna_mas(db):
    codigos = [
        r[0] for r in db.execute("SELECT understat_code FROM league ORDER BY id")
    ]
    assert codigos == ["EPL", "La_liga", "Bundesliga", "Serie_A", "Ligue_1"]


def test_la_fuente_dice_lo_que_le_falta(db):
    nombre, limitaciones = db.execute(
        "SELECT name, limitations FROM source WHERE code = 'understat'"
    ).fetchone()
    assert nombre == "Understat"
    assert "xG propio" in limitaciones


def test_etiqueta_de_temporada(db):
    db.execute("INSERT INTO season (start_year) VALUES (2026), (2099)")
    etiquetas = db.execute(
        "SELECT label FROM season WHERE start_year IN (2026, 2099) ORDER BY start_year"
    ).fetchall()
    assert etiquetas == [("2026/27",), ("2099/00",)]


def test_la_0003_trae_la_2015_y_las_competiciones_de_statsbomb(db):
    assert db.execute(
        "SELECT label FROM season WHERE start_year = 2015"
    ).fetchone() == ("2015/16",)
    assert dict(
        db.execute(
            "SELECT understat_code, statsbomb_competition_id FROM league"
        ).fetchall()
    ) == {"EPL": 2, "La_liga": 11, "Bundesliga": 9, "Serie_A": 12, "Ligue_1": 7}


def test_tiro_completo_con_su_procedencia(db, partido):
    id_tiro = tiro(db, partido)
    fila = db.execute(
        "SELECT s.shot_type, s.last_action, s.is_penalty, d.url, src.code, l.name, "
        "se.label FROM shot s JOIN download d ON d.id = s.download_id "
        "JOIN source src ON src.id = d.source_id JOIN match m ON m.id = s.match_id "
        "JOIN league l ON l.id = m.league_id "
        "JOIN season se ON se.start_year = m.season "
        "WHERE s.id = %s",
        (id_tiro,),
    ).fetchone()
    assert fila == (
        "Head",
        "Cross",
        False,
        "https://understat.com/x",
        "understat",
        "Premier League",
        "2026/27",
    )


def test_penalti_marcado_solo(db, partido):
    id_tiro = tiro(db, partido, situation="Penalty", last_action="Standard")
    assert db.execute(
        "SELECT is_penalty FROM shot WHERE id = %s", (id_tiro,)
    ).fetchone() == (True,)


def test_sin_procedencia_no_entra(db, partido):
    with pytest.raises(psycopg.errors.NotNullViolation):
        tiro(db, partido, download_id=None)


@pytest.mark.parametrize(
    "cambio",
    [
        {"x": 1.2},
        {"xg": -0.1},
        {"minute": 200},
        {"side": "x"},
        {"situation": "penalty"},  # el valor de Understat, con mayúscula
        {"shot_type": "Header"},
        {"result": "Saved"},
    ],
    ids=lambda c: next(iter(c)),
)
def test_valores_imposibles_no_entran(db, partido, cambio):
    with pytest.raises(psycopg.errors.CheckViolation):
        tiro(db, partido, **cambio)


def test_un_tiro_no_se_carga_dos_veces(db, partido):
    tiro(db, partido)
    with pytest.raises(psycopg.errors.UniqueViolation):
        tiro(db, partido)


def test_minutos_por_jugador_y_partido(db, partido):
    sql = (
        "INSERT INTO appearance (match_id, player_id, team_id, position, minutes, "
        "download_id) VALUES (%s, %s, %s, 'FW', %s, %s)"
    )
    args = (partido["partido"], partido["jugador"], partido["local"])
    db.execute(sql, (*args, 90, partido["descarga"]))
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute(sql, (*args, 45, partido["descarga"]))


def test_fecha_de_nacimiento_solo_con_su_procedencia(db, partido):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "UPDATE player SET birth_date = '2000-07-21' WHERE id = %s",
            (partido["jugador"],),
        )


def test_partido_contra_si_mismo(db, partido):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "INSERT INTO match (understat_id, league_id, season, kickoff, "
            "home_team_id, away_team_id, download_id) "
            "VALUES (101, 1, 2026, '2026-11-22 15:00', %s, %s, %s)",
            (partido["local"], partido["local"], partido["descarga"]),
        )


def test_liga_que_no_esta_no_entra(db, partido):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        db.execute(
            "INSERT INTO match (understat_id, league_id, season, kickoff, "
            "home_team_id, away_team_id, download_id) "
            "SELECT 102, 6, 2026, '2026-11-22 15:00', %s, "
            "(SELECT id FROM team WHERE understat_id = 2), %s",
            (partido["local"], partido["descarga"]),
        )
