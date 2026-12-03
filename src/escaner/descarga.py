"""Descargas que respetan las normas de cada fuente.

Antes de pedir nada:

1. **Si ya está en la caché, no se pide.** Se descarga una vez (regla 3).
2. **Solo dominios aprobados a mano.** `POLITICAS` dice, por dominio, si se puede
   descargar de forma automática y por qué. Lo que no está, no se pide. Una fuente
   entra cuando alguien ha leído sus condiciones de uso, no antes.
3. **robots.txt**, leído con el mismo agente. Si prohíbe la URL, o no se puede leer
   (error del servidor, red, o devuelve HTML en lugar de reglas), no se pide.
4. **Pausa entre peticiones al mismo dominio**: la mayor entre la de la política y
   el `Crawl-delay` del robots.txt.
5. **Un agente honesto**: dice qué es, sin hacerse pasar por un navegador. Nada de
   `cloudscraper`, `botasaurus` ni nada que sirva para saltarse un bloqueo.

Y lo que llega pasa por el validador de la caché antes de guardarse.
"""

import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from escaner.cache import Cache, Entrada, Validador

AGENTE = "escaner-finalizacion/0.1 (proyecto personal de aprendizaje, no comercial)"


@dataclass(frozen=True)
class Politica:
    permitida: bool
    motivo: str
    pausa_s: float = 5.0


# Revisado el 26/11/2026. Para cambiar una fuente a permitida: lee antes sus
# condiciones de uso y su robots.txt, y apunta aquí la fecha y lo que dicen.
_TRANSFERMARKT = Politica(
    permitida=False,
    motivo=(
        "Sus condiciones de uso prohíben acceder al contenido o copiarlo con bots, "
        "spiders, screen scraping u otros procesos automatizados, y se reservan la "
        "minería de textos y datos (§ 44b UrhG). Además, su license.xml prohíbe todo "
        "uso por IA (ai-all). Leídas el 26/11/2026."
    ),
)
_UNDERSTAT = Politica(
    permitida=False,
    motivo=(
        "Caído desde el 3 nov 2026. Cuando vuelva, lee su robots.txt y sus "
        "condiciones de uso, y cámbialo aquí a permitida con la fecha."
    ),
)
_SOFASCORE = Politica(
    permitida=False,
    motivo="Su API rechaza a los clientes automáticos (16/11 y 20/11/2026).",
)

_WIKIDATA = Politica(
    permitida=False,
    motivo=(
        "Datos CC0, pero su robots.txt cierra /sparql y /w/api.php a los robots. "
        "Las consultas, a mano en su web (consultas/wikidata_delanteros.rq). "
        "Revisado el 26/11/2026."
    ),
)

_REEP = Politica(
    permitida=True,
    motivo=(
        "Registro de ids de Withqwerty, CC0 «for anyone and anything» (LICENSE.txt "
        "de cada versión). robots.txt de reep.football sin restricciones. Solo se "
        "bajan versiones enteras y fechadas, con sus SHA-256. Revisado el 26/11/2026."
    ),
)

_GITHUB = Politica(
    permitida=False,
    motivo=(
        "Los datos abiertos de StatsBomb (github.com/hudl/open-data, antes "
        "statsbomb/open-data; rama master; el README no pide registro y pide citar "
        "StatsBomb con su logo) se bajan con un solo clon superficial y parcial de "
        "git, a mano y fuera del repo, nunca fichero a fichero desde aquí. GitHub: "
        "su robots.txt (User-agent: *) cierra /*/raw/, /*/archive/, */tarball/ y "
        "*/zipball/, pero no el clon; sus Acceptable Use Policies prohíben la "
        "«excessive automated bulk activity» (sección 4) y llaman scraping a sacar "
        "información con un bot (sección 7), no a clonar con git. raw."
        "githubusercontent.com no tiene robots.txt (404). license.xml de github.com "
        "sin leer (406). Revisado el 03/12/2026. Por eso el descargador no pide "
        "nada a GitHub: lo descargado entra en la caché desde el clon, con su SHA-256 "
        "y el commit (escaner.statsbomb). Acuerdo de StatsBomb (LICENSE.pdf del "
        "commit 4b73468, «last updated 8 September 2023», leído el 30/11 y "
        "comprobado el 03/12/2026): uso para análisis e investigación; el dato no "
        "se redistribuye (1.2.1), ni en el repo ni en fixtures; sin uso comercial "
        "(1.2.2); lo publicado lleva su logo y «Data: Hudl Statsbomb» (1.4). Pide "
        "registrarse (2.2), pero el formulario ya no existe (comprobado el "
        "30/11/2026): se descarga sin él."
    ),
)

POLITICAS: dict[str, Politica] = {
    "github.com": _GITHUB,
    "raw.githubusercontent.com": _GITHUB,
    "reep.football": _REEP,
    "data.reep.football": _REEP,
    "understat.com": _UNDERSTAT,
    "query.wikidata.org": _WIKIDATA,
    "www.wikidata.org": _WIKIDATA,
    "www.sofascore.com": _SOFASCORE,
    "api.sofascore.com": _SOFASCORE,
    **{
        f"www.transfermarkt.{tld}": _TRANSFERMARKT
        for tld in ("com", "us", "de", "es", "co.uk", "it", "fr", "pt", "world")
    },
}


class FuenteNoPermitida(RuntimeError):
    """Las normas de la fuente no permiten esta descarga."""


class DescargaFallida(RuntimeError):
    """La fuente ha respondido con un error."""


@dataclass(frozen=True)
class Respuesta:
    estado: int
    tipo: str  # Content-Type
    cuerpo: bytes


Pedir = Callable[[str, dict[str, str]], Respuesta]


def pedir_http(url: str, cabeceras: dict[str, str]) -> Respuesta:
    """GET con `urllib`, sin seguir trucos: un error HTTP es una respuesta más."""
    peticion = urllib.request.Request(url, headers=cabeceras)
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            return Respuesta(r.status, r.headers.get("Content-Type", ""), r.read())
    except urllib.error.HTTPError as e:
        return Respuesta(e.code, e.headers.get("Content-Type", ""), e.read())


@dataclass
class Descargador:
    cache: Cache
    pedir: Pedir = pedir_http
    politicas: dict[str, Politica] = field(default_factory=lambda: dict(POLITICAS))
    reloj: Callable[[], float] = time.monotonic
    dormir: Callable[[float], None] = time.sleep
    _robots: dict[str, RobotFileParser] = field(default_factory=dict, init=False)
    _ultima: dict[str, float] = field(default_factory=dict, init=False)

    def obtener(self, fuente: str, clave: str, url: str, validar: Validador) -> Entrada:
        """De la caché si ya está; si no, se descarga (si se puede), se valida y se
        guarda."""
        if (entrada := self.cache.get(fuente, clave)) is not None:
            return entrada

        partes = urlsplit(url)
        if partes.scheme != "https":
            raise FuenteNoPermitida(f"Solo https: {url}")
        politica = self.politicas.get(partes.hostname or "")
        if politica is None:
            raise FuenteNoPermitida(
                f"{partes.hostname} no está en POLITICAS: lee sus condiciones de uso "
                "antes de añadirla."
            )
        if not politica.permitida:
            raise FuenteNoPermitida(f"{partes.hostname}: {politica.motivo}")

        robots = self._leer_robots(partes.scheme, partes.netloc)
        if not robots.can_fetch(AGENTE, url):
            raise FuenteNoPermitida(f"robots.txt de {partes.netloc} no permite {url}")
        pausa = max(politica.pausa_s, float(robots.crawl_delay(AGENTE) or 0))

        respuesta = self._pedir(partes.netloc, url, pausa, "application/json")
        if respuesta.estado != 200:
            raise DescargaFallida(f"{url} respondió {respuesta.estado}")
        return self.cache.guardar(fuente, clave, url, respuesta.cuerpo, validar)

    def _pedir(self, host: str, url: str, pausa: float, acepta: str) -> Respuesta:
        if (ultima := self._ultima.get(host)) is not None:
            if (espera := ultima + pausa - self.reloj()) > 0:
                self.dormir(espera)
        try:
            return self.pedir(url, {"User-Agent": AGENTE, "Accept": acepta})
        finally:
            self._ultima[host] = self.reloj()

    def _leer_robots(self, esquema: str, host: str) -> RobotFileParser:
        if (rp := self._robots.get(host)) is not None:
            return rp
        url = f"{esquema}://{host}/robots.txt"
        try:
            r = self._pedir(host, url, 0.0, "text/plain")
        except OSError as e:
            raise FuenteNoPermitida(f"No se ha podido leer {url}: {e}") from e

        rp = RobotFileParser(url)
        if r.estado in (404, 410):
            rp.parse([])  # sin robots.txt: no hay reglas
        elif r.estado == 200 and not _es_html(r):
            rp.parse(r.cuerpo.decode("utf-8", errors="replace").splitlines())
        else:
            # Errores del servidor, 401/403, o HTML (una página de mantenimiento
            # servida en lugar del robots.txt): en la duda, no se pide nada
            raise FuenteNoPermitida(
                f"{url} no da reglas legibles ({r.estado}, {r.tipo or 'sin tipo'})."
            )
        self._robots[host] = rp
        return rp


def _es_html(r: Respuesta) -> bool:
    return "html" in r.tipo.lower() or r.cuerpo.lstrip()[:1] == b"<"
