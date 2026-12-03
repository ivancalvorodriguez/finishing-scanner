"""Del clon a la caché, con un repositorio git inventado en formato StatsBomb.

Ningún dato real de StatsBomb (cláusula 1.2.1 del acuerdo): partidos, eventos y
alineaciones de mentira, con la forma mínima que comprueban los validadores.
"""

import hashlib
import json
import subprocess

import pytest

from escaner.cache import Cache, PayloadInvalido
from escaner.statsbomb import (
    FUENTE,
    ClonIncompleto,
    importar,
    statsbomb_alineaciones,
    statsbomb_eventos,
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def partido(i):
    return {
        "match_id": i,
        "home_team": {"home_team_name": f"Local {i}"},
        "away_team": {"away_team_name": f"Visitante {i}"},
        "season": {"season_id": 27},
    }


def eventos(i):
    return [{"id": f"e{i}", "type": {"name": "Shot"}, "period": 1}]


def alineaciones(i):
    return [{"team_id": 1, "lineup": []}, {"team_id": 2, "lineup": []}]


def escribir(repo, ruta, datos, crlf=False):
    f = repo / ruta
    f.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, indent=2)
    f.write_bytes((texto.replace("\n", "\r\n") if crlf else texto).encode())


@pytest.fixture
def clon(tmp_path):
    """Liga 1 con los partidos 1 y 2; liga 2 recortada en HEAD (solo el 3) pero
    completa (3 y 4) en el commit anterior, como la Bundesliga."""
    repo = tmp_path / "clon"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "test@example.org")
    git(repo, "config", "user.name", "test")
    git(repo, "config", "core.autocrlf", "false")
    for i in (1, 2, 3, 4):
        escribir(repo, f"data/events/{i}.json", eventos(i))
        escribir(repo, f"data/lineups/{i}.json", alineaciones(i))
    escribir(repo, "data/matches/1/27.json", [partido(1), partido(2)])
    escribir(repo, "data/matches/2/27.json", [partido(3), partido(4)])
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "completo")
    completo = git(repo, "rev-parse", "HEAD")
    escribir(repo, "data/matches/2/27.json", [partido(3)])
    git(repo, "commit", "-q", "-am", "recorte")
    return repo, completo


def test_copia_indices_eventos_y_alineaciones_con_su_commit(tmp_path, clon):
    repo, completo = clon
    head = git(repo, "rev-parse", "HEAD")
    cache = Cache(tmp_path / "cache")

    resumen = importar(repo, cache, {1: (None, 2), 2: (completo, 2)})

    assert resumen["partidos"] == 4 and resumen["ficheros"] == 2 + 4 * 2
    indice = cache.get(FUENTE, f"{completo[:12]}/matches/2/27")
    assert json.loads(indice.leer()) == [partido(3), partido(4)]
    assert indice.url.endswith(f"/blob/{completo}/data/matches/2/27.json")
    # Los eventos del partido 4, que solo está en el índice antiguo, salen de HEAD
    ev = cache.get(FUENTE, f"{head[:12]}/events/4")
    assert json.loads(ev.leer()) == eventos(4)


def test_los_bytes_son_los_del_repo_aunque_la_carpeta_tenga_crlf(tmp_path, clon):
    repo, completo = clon
    en_repo = subprocess.run(
        ["git", "-C", str(repo), "show", "HEAD:data/events/1.json"],
        check=True,
        capture_output=True,
    ).stdout
    escribir(repo, "data/events/1.json", eventos(1), crlf=True)  # como con autocrlf
    cache = Cache(tmp_path / "cache")

    importar(repo, cache, {1: (None, 2), 2: (completo, 2)})

    head = git(repo, "rev-parse", "HEAD")
    entrada = cache.get(FUENTE, f"{head[:12]}/events/1")
    assert entrada.sha256 == hashlib.sha256(en_repo).hexdigest()
    assert b"\r\n" not in entrada.leer()


def test_liga_incompleta_no_copia_nada(tmp_path, clon):
    repo, _ = clon
    cache = Cache(tmp_path / "cache")
    with pytest.raises(ClonIncompleto, match="liga 2: 1 partidos, se esperaban 2"):
        importar(repo, cache, {1: (None, 2), 2: (None, 2)})
    assert not (tmp_path / "cache").exists()


def test_si_faltan_eventos_no_copia_nada(tmp_path, clon):
    repo, completo = clon
    git(repo, "rm", "-q", "data/events/2.json")
    git(repo, "commit", "-q", "-m", "sin eventos del 2")
    cache = Cache(tmp_path / "cache")
    with pytest.raises(ClonIncompleto, match="Faltan 1 ficheros"):
        importar(repo, cache, {1: (None, 2), 2: (completo, 2)})
    assert not (tmp_path / "cache").exists()


def test_commit_del_indice_que_no_esta(tmp_path, clon):
    repo, _ = clon
    with pytest.raises(ClonIncompleto, match="git fetch"):
        importar(repo, Cache(tmp_path / "c"), {1: (None, 2), 2: ("0" * 40, 2)})


def test_se_puede_repetir(tmp_path, clon):
    repo, completo = clon
    cache = Cache(tmp_path / "cache")
    ligas = {1: (None, 2), 2: (completo, 2)}
    assert importar(repo, cache, ligas) == importar(repo, cache, ligas)


@pytest.mark.parametrize(
    ("validar", "contenido"),
    [
        (statsbomb_eventos, b"[]"),
        (statsbomb_eventos, b'[{"id": "x"}]'),
        (statsbomb_alineaciones, b'[{"team_id": 1, "lineup": []}]'),
        (statsbomb_alineaciones, b"<html>mantenimiento</html>"),
    ],
)
def test_validadores_rechazan(validar, contenido):
    with pytest.raises(PayloadInvalido):
        validar(contenido)
