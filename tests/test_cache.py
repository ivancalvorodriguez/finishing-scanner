import gzip
import hashlib
import json

import pytest

from escaner.cache import (
    Cache,
    ConflictoCache,
    PayloadInvalido,
    json_valido,
    understat_tiros,
)

# Lo que sirve understat.com desde el 3 nov 2026 en todas sus URL, con un 200.
# Escrito a mano con la misma forma; no es la página real.
MANTENIMIENTO = b"""<!DOCTYPE html>
<html><head><title>Understat</title></head>
<body><h1>We will come back soon</h1></body></html>"""

TIRO = {
    "id": "1",
    "minute": "10",
    "result": "Goal",
    "X": "0.9",
    "Y": "0.5",
    "xG": "0.3",
    "player": "Jugador Inventado",
    "h_a": "h",
    "player_id": "1",
    "situation": "OpenPlay",
    "season": "2026",
    "shotType": "Head",
    "match_id": "1",
    "date": "2026-11-21 15:00:00",
    "player_assisted": None,
    "lastAction": "Cross",
}


def bytes_json(obj: object) -> bytes:
    return json.dumps(obj).encode()


def test_guarda_en_bruto_con_su_procedencia(tmp_path):
    cache = Cache(tmp_path)
    contenido = bytes_json([TIRO])

    entrada = cache.guardar(
        "understat", "tiros/EPL/2026", "https://understat.com/x", contenido, json_valido
    )

    assert entrada.leer() == contenido  # los mismos bytes, sin procesar
    assert gzip.decompress(entrada.ruta.read_bytes()) == contenido
    assert entrada.sha256 == hashlib.sha256(contenido).hexdigest()
    assert entrada.descargado_en.utcoffset().total_seconds() == 0
    assert cache.get("understat", "tiros/EPL/2026") == entrada


def test_no_hay_entrada_sin_guardar(tmp_path):
    assert Cache(tmp_path).get("understat", "nada") is None


def test_rechaza_la_pagina_de_mantenimiento_sin_escribir_nada(tmp_path):
    cache = Cache(tmp_path)

    with pytest.raises(PayloadInvalido, match="HTML"):
        cache.guardar(
            "understat", "ligas", "https://understat.com/", MANTENIMIENTO, json_valido
        )

    assert cache.get("understat", "ligas") is None
    assert not any(tmp_path.rglob("*"))


@pytest.mark.parametrize(
    "contenido",
    [b'{"a": 1', b"", b"\xff\xfe", b"   <html></html>"],
    ids=["truncado", "vacio", "no-utf8", "html-con-espacios"],
)
def test_rechaza_lo_que_no_es_json(tmp_path, contenido):
    with pytest.raises(PayloadInvalido):
        Cache(tmp_path).guardar(
            "understat", "x", "https://understat.com/", contenido, json_valido
        )
    assert not any(tmp_path.rglob("*"))


def test_mismo_contenido_dos_veces_no_duplica(tmp_path):
    cache = Cache(tmp_path)
    args = ("understat", "x", "https://understat.com/", bytes_json([TIRO]), json_valido)
    primera = cache.guardar(*args)
    assert cache.guardar(*args) == primera


def test_no_sobrescribe_una_clave_con_otro_contenido(tmp_path):
    cache = Cache(tmp_path)
    cache.guardar("understat", "x", "https://understat.com/", b"[1]", json_valido)

    with pytest.raises(ConflictoCache):
        cache.guardar("understat", "x", "https://understat.com/", b"[2]", json_valido)
    assert cache.get("understat", "x").leer() == b"[1]"


@pytest.mark.parametrize("clave", ["../fuera", "a/../../b", "/absoluta", "con espacio"])
def test_claves_que_salen_de_la_caché(tmp_path, clave):
    with pytest.raises(ValueError, match="clave"):
        Cache(tmp_path).guardar(
            "understat", clave, "https://understat.com/", b"[]", json_valido
        )


def test_sin_metadatos_no_hay_entrada(tmp_path):
    """Si se corta entre los datos y los metadatos, la entrada no cuenta."""
    cache = Cache(tmp_path)
    entrada = cache.guardar(
        "understat", "x", "https://understat.com/", b"[]", json_valido
    )
    entrada.ruta.with_name("x.meta.json").unlink()
    assert cache.get("understat", "x") is None


# Validador de tiros de Understat ---------------------------------------------


def test_tiros_en_lista_y_por_equipo():
    understat_tiros(bytes_json([TIRO]))
    understat_tiros(bytes_json({"h": [TIRO], "a": [dict(TIRO, h_a="a")]}))
    understat_tiros(bytes_json([]))


def test_tiro_sin_lastaction_se_rechaza():
    """Es lo que tira `soccerdata`; si falta, el radar pierde dos métricas."""
    tiro = {k: v for k, v in TIRO.items() if k != "lastAction"}
    with pytest.raises(PayloadInvalido, match="lastAction"):
        understat_tiros(bytes_json([tiro]))


@pytest.mark.parametrize("datos", [{"shots": []}, "texto", [1]])
def test_forma_inesperada(datos):
    with pytest.raises(PayloadInvalido):
        understat_tiros(bytes_json(datos))


def test_tiros_rechaza_html():
    with pytest.raises(PayloadInvalido, match="HTML"):
        understat_tiros(MANTENIMIENTO)
