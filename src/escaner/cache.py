"""Caché local de lo descargado, en bruto y validado antes de guardarlo.

Cada entrada son dos ficheros bajo `raiz/fuente/`:

- `clave.json.gz`: los bytes tal como llegaron de la fuente, comprimidos. Nunca un
  `DataFrame` ni nada procesado: el lector de `soccerdata` pierde los penaltis, los
  remates de cabeza y `lastAction`, y lo que se tira al guardar no vuelve.
- `clave.meta.json`: URL, hora de descarga (UTC) y SHA-256 de los bytes en bruto.
  Es lo que luego va a la tabla `download` como procedencia.

Reglas:

- **Se valida antes de escribir.** Si el validador rechaza el contenido, no se
  escribe nada. Es el fallo de `soccerdata` con Understat caído: guardó la página de
  mantenimiento como si fuera JSON, y esa caché no caduca.
- **Se descarga una vez.** Una clave guardada no se sobrescribe con otro contenido:
  si la fuente cambia, va con otra clave (por ejemplo, con la fecha).
- **La caché no va al repo.** Vive en `ESCANER_CACHE`, fuera de él.
"""

import gzip
import hashlib
import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

CLAVE_VALIDA = re.compile(r"^[A-Za-z0-9_-]+(/[A-Za-z0-9_.-]+)*$")


class PayloadInvalido(ValueError):
    """La fuente ha devuelto algo que no son los datos esperados."""


class ConflictoCache(RuntimeError):
    """La clave ya está guardada con otro contenido."""


Validador = Callable[[bytes], None]


@dataclass(frozen=True)
class Entrada:
    fuente: str
    clave: str
    url: str
    descargado_en: datetime
    sha256: str
    ruta: Path

    def leer(self) -> bytes:
        return gzip.decompress(self.ruta.read_bytes())


def raiz_por_defecto() -> Path:
    """`ESCANER_CACHE` si está definida; si no, `futbol_datos/cache-escaner`."""
    if valor := os.environ.get("ESCANER_CACHE"):
        return Path(valor)
    return Path(__file__).resolve().parents[3] / "cache-escaner"


class Cache:
    def __init__(self, raiz: Path) -> None:
        self.raiz = Path(raiz)

    def _rutas(self, fuente: str, clave: str) -> tuple[Path, Path]:
        for parte, nombre in ((fuente, "fuente"), (clave, "clave")):
            if not CLAVE_VALIDA.match(parte) or ".." in parte:
                raise ValueError(f"{nombre} no válida: {parte!r}")
        base = self.raiz / fuente / clave
        return base.with_name(base.name + ".json.gz"), base.with_name(
            base.name + ".meta.json"
        )

    def get(self, fuente: str, clave: str) -> Entrada | None:
        """La entrada guardada, o `None`. Sin metadatos no hay entrada."""
        datos, meta = self._rutas(fuente, clave)
        if not meta.exists() or not datos.exists():
            return None
        m = json.loads(meta.read_text(encoding="utf-8"))
        return Entrada(
            fuente=fuente,
            clave=clave,
            url=m["url"],
            descargado_en=datetime.fromisoformat(m["descargado_en"]),
            sha256=m["sha256"],
            ruta=datos,
        )

    def guardar(
        self,
        fuente: str,
        clave: str,
        url: str,
        contenido: bytes,
        validar: Validador,
        descargado_en: datetime | None = None,
    ) -> Entrada:
        """Valida `contenido` y, si pasa, lo guarda en bruto con su procedencia."""
        validar(contenido)  # lanza PayloadInvalido: no se escribe nada

        sha = hashlib.sha256(contenido).hexdigest()
        if (previa := self.get(fuente, clave)) is not None:
            if previa.sha256 == sha:
                return previa
            raise ConflictoCache(
                f"{fuente}/{clave} ya está guardada con otro contenido "
                f"({previa.sha256[:12]} frente a {sha[:12]}). Usa otra clave."
            )

        cuando = (descargado_en or datetime.now(UTC)).astimezone(UTC)
        datos, meta = self._rutas(fuente, clave)
        datos.parent.mkdir(parents=True, exist_ok=True)
        # Primero los datos y después los metadatos, los dos con renombrado
        # atómico: si algo se corta a medias, no queda una entrada que parezca
        # buena (sin metadatos, `get` no la ve)
        _escribir_atomico(datos, gzip.compress(contenido, mtime=0))
        _escribir_atomico(
            meta,
            json.dumps(
                {"url": url, "descargado_en": cuando.isoformat(), "sha256": sha},
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8"),
        )
        return Entrada(fuente, clave, url, cuando, sha, datos)


def _escribir_atomico(ruta: Path, contenido: bytes) -> None:
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_bytes(contenido)
    os.replace(tmp, ruta)


# Validadores ----------------------------------------------------------------


def json_valido(contenido: bytes) -> object:
    """Comprueba que es JSON y lo devuelve. Rechaza el HTML con un mensaje claro."""
    try:
        texto = contenido.decode("utf-8")
    except UnicodeDecodeError as e:
        raise PayloadInvalido(f"No es texto UTF-8: {e}") from e
    if texto.lstrip()[:1] == "<":
        raise PayloadInvalido(
            "La fuente ha devuelto HTML, no JSON (¿página de mantenimiento o de "
            "bloqueo?). No se guarda."
        )
    try:
        return json.loads(texto)
    except json.JSONDecodeError as e:
        raise PayloadInvalido(f"No es JSON válido: {e}") from e


CAMPOS_TIRO_UNDERSTAT = frozenset(
    {
        "id",
        "minute",
        "result",
        "X",
        "Y",
        "xG",
        "player",
        "h_a",
        "player_id",
        "situation",
        "season",
        "shotType",
        "match_id",
        "date",
        "player_assisted",
        "lastAction",
    }
)


def understat_tiros(contenido: bytes) -> None:
    """Tiros de Understat: una lista, o `{"h": [...], "a": [...]}` por partido.

    Solo comprueba la forma (que cada tiro trae todos sus campos). Los valores los
    comprueba Postgres al cargarlos, con los `CHECK` del esquema.
    """
    datos = json_valido(contenido)
    if isinstance(datos, dict) and set(datos) == {"h", "a"}:
        tiros = [*datos["h"], *datos["a"]]
    elif isinstance(datos, list):
        tiros = datos
    else:
        raise PayloadInvalido(
            "Se esperaba una lista de tiros o un objeto con 'h' y 'a'."
        )
    _comprobar_tiros(tiros)


def _comprobar_tiros(tiros: list) -> None:
    for i, tiro in enumerate(tiros):
        if not isinstance(tiro, dict):
            raise PayloadInvalido(f"El tiro {i} no es un objeto.")
        if faltan := CAMPOS_TIRO_UNDERSTAT - tiro.keys():
            raise PayloadInvalido(f"Al tiro {i} le faltan campos: {sorted(faltan)}")


CAMPOS_PARTIDO_UNDERSTAT = frozenset(
    {"id", "h", "a", "team_h", "team_a", "date", "season", "h_goals", "a_goals"}
)
CAMPOS_ALINEACION_UNDERSTAT = frozenset(
    {"player_id", "player", "team_id", "position", "time"}
)


def understat_partido(contenido: bytes) -> None:
    """Un partido de Understat: `match_info`, `rosters` y `shots`, cada uno con lo
    que necesita la ingesta.

    **Forma sin comprobar contra la API actual** (Understat está caído desde el 3
    nov 2026): son los tres bloques que Understat lleva años sirviendo por partido,
    con los campos que usa `soccerdata`. Cuando vuelva, se confirma con un partido
    real antes de cargar nada.
    """
    datos = json_valido(contenido)
    if not isinstance(datos, dict) or not {"match_info", "rosters", "shots"} <= set(
        datos
    ):
        raise PayloadInvalido("Se esperaba un objeto con match_info, rosters y shots.")
    info = datos["match_info"]
    if not isinstance(info, dict):
        raise PayloadInvalido("match_info no es un objeto.")
    if faltan := CAMPOS_PARTIDO_UNDERSTAT - info.keys():
        raise PayloadInvalido(f"A match_info le faltan campos: {sorted(faltan)}")
    for bloque in ("rosters", "shots"):
        if not isinstance(datos[bloque], dict) or set(datos[bloque]) != {"h", "a"}:
            raise PayloadInvalido(f"{bloque} tiene que traer 'h' y 'a'.")
    for lado in ("h", "a"):
        alineacion = datos["rosters"][lado]
        if not isinstance(alineacion, dict):
            raise PayloadInvalido(f"rosters.{lado} no es un objeto.")
        for clave, fila in alineacion.items():
            if not isinstance(fila, dict):
                raise PayloadInvalido(f"rosters.{lado}.{clave} no es un objeto.")
            if faltan := CAMPOS_ALINEACION_UNDERSTAT - fila.keys():
                raise PayloadInvalido(
                    f"A rosters.{lado}.{clave} le faltan campos: {sorted(faltan)}"
                )
        if not isinstance(datos["shots"][lado], list):
            raise PayloadInvalido(f"shots.{lado} no es una lista.")
        _comprobar_tiros(datos["shots"][lado])
