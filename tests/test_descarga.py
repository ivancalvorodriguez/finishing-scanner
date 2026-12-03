"""Las descargas, con un servidor de mentira: ningún test sale a la red."""

import pytest

from escaner.cache import Cache, PayloadInvalido, json_valido
from escaner.descarga import (
    AGENTE,
    POLITICAS,
    Descargador,
    DescargaFallida,
    FuenteNoPermitida,
    Politica,
    Respuesta,
)

HOST = "datos.ejemplo.org"
URL = f"https://{HOST}/api/tiros/1"
PERMITIDA = {HOST: Politica(permitida=True, motivo="de prueba", pausa_s=5.0)}


class Servidor:
    """Responde según la URL y apunta cada petición con sus cabeceras."""

    def __init__(self, respuestas: dict[str, Respuesta]) -> None:
        self.respuestas = respuestas
        self.peticiones: list[tuple[str, dict[str, str]]] = []

    def __call__(self, url: str, cabeceras: dict[str, str]) -> Respuesta:
        self.peticiones.append((url, cabeceras))
        return self.respuestas.get(url, Respuesta(404, "text/plain", b""))

    @property
    def urls(self) -> list[str]:
        return [u for u, _ in self.peticiones]


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1000.0
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.ahora

    def dormir(self, s: float) -> None:
        self.esperas.append(s)
        self.ahora += s


def robots(texto: str) -> Respuesta:
    return Respuesta(200, "text/plain", texto.encode())


def descargador(tmp_path, servidor, politicas=PERMITIDA, reloj=None):
    reloj = reloj or Reloj()
    return Descargador(
        Cache(tmp_path),
        pedir=servidor,
        politicas=politicas,
        reloj=reloj,
        dormir=reloj.dormir,
    )


def test_descarga_valida_y_guarda(tmp_path):
    servidor = Servidor({URL: Respuesta(200, "application/json", b"[1, 2]")})
    entrada = descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)

    assert entrada.leer() == b"[1, 2]"
    assert entrada.url == URL
    assert servidor.urls == [f"https://{HOST}/robots.txt", URL]


def test_lo_que_ya_esta_en_cache_no_se_vuelve_a_pedir(tmp_path):
    servidor = Servidor({URL: Respuesta(200, "application/json", b"[]")})
    d = descargador(tmp_path, servidor)
    d.obtener("ej", "t1", URL, json_valido)
    n = len(servidor.peticiones)

    d.obtener("ej", "t1", URL, json_valido)
    descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)  # otra sesión
    assert len(servidor.peticiones) == n


def test_agente_honesto(tmp_path):
    servidor = Servidor({URL: Respuesta(200, "application/json", b"[]")})
    descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)

    for _, cabeceras in servidor.peticiones:
        assert cabeceras["User-Agent"] == AGENTE
        assert "Mozilla" not in cabeceras["User-Agent"]


@pytest.mark.parametrize(
    "url",
    [
        "https://www.transfermarkt.com/erling-haaland/profil/spieler/418560",
        "https://www.transfermarkt.us/erling-haaland/profil/spieler/418560",
        "https://understat.com/league/EPL/2026",
        "https://api.sofascore.com/api/v1/event/1/shotmap",
        "https://raw.githubusercontent.com/hudl/open-data/master/data/events/1.json",
        "https://github.com/hudl/open-data/raw/master/data/events/1.json",
    ],
)
def test_fuentes_que_no_permiten_descargas_no_se_piden(tmp_path, url):
    servidor = Servidor({})
    with pytest.raises(FuenteNoPermitida):
        descargador(tmp_path, servidor, politicas=POLITICAS).obtener(
            "x", "y", url, json_valido
        )
    assert servidor.peticiones == []  # ni siquiera el robots.txt


def test_transfermarkt_explica_por_que(tmp_path):
    with pytest.raises(FuenteNoPermitida, match="condiciones de uso"):
        descargador(tmp_path, Servidor({}), politicas=POLITICAS).obtener(
            "tm", "x", "https://www.transfermarkt.com/", json_valido
        )


def test_statsbomb_se_baja_con_git_no_fichero_a_fichero(tmp_path):
    with pytest.raises(FuenteNoPermitida, match="clon"):
        descargador(tmp_path, Servidor({}), politicas=POLITICAS).obtener(
            "statsbomb",
            "x",
            "https://raw.githubusercontent.com/hudl/open-data/master/x.json",
            json_valido,
        )


def test_dominio_desconocido_no_se_pide(tmp_path):
    servidor = Servidor({})
    with pytest.raises(FuenteNoPermitida, match="no está en POLITICAS"):
        descargador(tmp_path, servidor).obtener(
            "x", "y", "https://otro.ejemplo.org/a", json_valido
        )
    assert servidor.peticiones == []


def test_solo_https(tmp_path):
    with pytest.raises(FuenteNoPermitida, match="https"):
        descargador(tmp_path, Servidor({})).obtener(
            "x", "y", f"http://{HOST}/a", json_valido
        )


def test_robots_que_lo_prohibe(tmp_path):
    servidor = Servidor(
        {f"https://{HOST}/robots.txt": robots("User-agent: *\nDisallow: /api/\n")}
    )
    with pytest.raises(FuenteNoPermitida, match="robots.txt"):
        descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)
    assert URL not in servidor.urls


def test_robots_que_prohibe_a_este_agente(tmp_path):
    servidor = Servidor(
        {
            f"https://{HOST}/robots.txt": robots(
                "User-agent: escaner-finalizacion\nDisallow: /\n\n"
                "User-agent: *\nDisallow:\n"
            )
        }
    )
    with pytest.raises(FuenteNoPermitida):
        descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)


@pytest.mark.parametrize(
    "respuesta",
    [
        Respuesta(503, "text/html", b"<html>caido</html>"),
        Respuesta(403, "text/html", b""),
        Respuesta(200, "text/html", b"<!DOCTYPE html><h1>We will come back soon</h1>"),
    ],
    ids=["503", "403", "mantenimiento"],
)
def test_robots_ilegible_no_se_pide(tmp_path, respuesta):
    servidor = Servidor({f"https://{HOST}/robots.txt": respuesta})
    with pytest.raises(FuenteNoPermitida, match="reglas legibles"):
        descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)
    assert URL not in servidor.urls


def test_pausa_entre_peticiones_y_crawl_delay(tmp_path):
    otra = f"https://{HOST}/api/tiros/2"
    servidor = Servidor(
        {
            f"https://{HOST}/robots.txt": robots("User-agent: *\nCrawl-delay: 8\n"),
            URL: Respuesta(200, "application/json", b"[1]"),
            otra: Respuesta(200, "application/json", b"[2]"),
        }
    )
    reloj = Reloj()
    d = descargador(tmp_path, servidor, reloj=reloj)
    d.obtener("ej", "t1", URL, json_valido)
    d.obtener("ej", "t2", otra, json_valido)

    # 8 s del Crawl-delay, que es más que los 5 de la política: tras el robots.txt
    # y entre las dos descargas
    assert reloj.esperas == [8.0, 8.0]


def test_la_pagina_de_mantenimiento_no_entra_en_la_cache(tmp_path):
    servidor = Servidor(
        {URL: Respuesta(200, "text/html", b"<h1>We will come back soon</h1>")}
    )
    d = descargador(tmp_path, servidor)
    with pytest.raises(PayloadInvalido):
        d.obtener("ej", "t1", URL, json_valido)
    assert d.cache.get("ej", "t1") is None


def test_error_http(tmp_path):
    servidor = Servidor({URL: Respuesta(500, "text/plain", b"error")})
    with pytest.raises(DescargaFallida, match="500"):
        descargador(tmp_path, servidor).obtener("ej", "t1", URL, json_valido)
