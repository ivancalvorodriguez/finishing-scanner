"""StatsBomb 2015/16: del clon de `hudl/open-data` a la caché, con su procedencia.

Los datos no se bajan fichero a fichero (GitHub está en `POLITICAS` como no
permitida): se clona una vez, a mano y fuera del repo, y este módulo copia a la
caché lo que hace falta. Ver el README, *StatsBomb 2015/16: de qué versión sale*.

- **Los bytes salen de git, no de la carpeta.** Con `core.autocrlf=true`, Windows
  cambia los saltos de línea al sacar los ficheros, y el SHA-256 ya no sería el del
  repositorio. `git cat-file` da los bytes exactos del commit.
- **Sin peticiones a la red.** Se pone `GIT_NO_LAZY_FETCH=1`: si falta algo en el
  clon parcial, falla y dice qué, en lugar de pedírselo a GitHub fichero a fichero.
- **Cada índice, de su commit.** El de la Bundesliga sale de `b878744c` (18 ago
  2023), el último con los 306 partidos: el export del 26 may 2026 lo dejó en los 34
  del Leverkusen (issues #59 y #86, PR #81). Sus `events` y `lineups` siguen en el
  commit clonado.
- **Todo se comprueba antes de copiar nada:** partidos por liga, y que estén los
  `events` y `lineups` de cada uno. Después se copian de uno en uno, sin cargarlos
  todos en memoria (son varios GB).

Claves en la caché, bajo la fuente `statsbomb`: `<commit12>/matches/<liga>/27`,
`<commit12>/events/<id>` y `<commit12>/lineups/<id>`.

Uso: `python -m escaner.statsbomb C:\\ruta\\al\\clon`.
"""

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from escaner.cache import Cache, PayloadInvalido, json_valido, raiz_por_defecto

FUENTE = "statsbomb"
REPO = "https://github.com/hudl/open-data"
TEMPORADA = 27  # 2015/2016 en las cinco ligas
# El commit clonado el 3 dic 2026: de él salen los `events` y `lineups` de la caché
COMMIT_DATOS = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"

# Liga → (commit del que sale su índice de partidos, o None para el clonado;
#          partidos esperados). Decidido el 3 dic 2026.
INDICE_BUNDESLIGA = "b878744c829ac326f4560fbab37e084b03abe44d"
LIGAS: dict[int, tuple[str | None, int]] = {
    2: (None, 380),  # Premier League
    11: (None, 380),  # LaLiga
    12: (None, 380),  # Serie A
    9: (INDICE_BUNDESLIGA, 306),  # 1. Bundesliga: índice anterior al recorte
    7: (None, 377),  # Ligue 1: nunca ha tenido los 380 (faltan 3, ver README)
}

GIT_ENV = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}


class ClonIncompleto(RuntimeError):
    """Al clon le falta algo, o lo que tiene no es lo esperado."""


# Validadores ----------------------------------------------------------------


def _lista_de_objetos(contenido: bytes, que: str) -> list[dict]:
    datos = json_valido(contenido)
    if not isinstance(datos, list) or not all(isinstance(x, dict) for x in datos):
        raise PayloadInvalido(f"{que}: se esperaba una lista de objetos.")
    return datos


def statsbomb_partidos(contenido: bytes) -> None:
    for i, m in enumerate(_lista_de_objetos(contenido, "matches")):
        if faltan := {"match_id", "home_team", "away_team", "season"} - m.keys():
            raise PayloadInvalido(f"Al partido {i} le faltan campos: {sorted(faltan)}")


def statsbomb_eventos(contenido: bytes) -> None:
    eventos = _lista_de_objetos(contenido, "events")
    if not eventos:
        raise PayloadInvalido("events: el partido no tiene eventos.")
    for i, e in enumerate(eventos):
        if faltan := {"id", "type", "period"} - e.keys():
            raise PayloadInvalido(f"Al evento {i} le faltan campos: {sorted(faltan)}")


def statsbomb_alineaciones(contenido: bytes) -> None:
    equipos = _lista_de_objetos(contenido, "lineups")
    if len(equipos) != 2:
        raise PayloadInvalido(f"lineups: {len(equipos)} equipos en lugar de 2.")
    for e in equipos:
        if faltan := {"team_id", "lineup"} - e.keys():
            raise PayloadInvalido(f"lineups: le faltan campos: {sorted(faltan)}")


# Lectura del clon -----------------------------------------------------------


@dataclass(frozen=True)
class Fichero:
    commit: str
    ruta: str  # dentro del repositorio, p. ej. data/events/3890.json
    validar: Callable[[bytes], None]

    @property
    def ref(self) -> str:
        return f"{self.commit}:{self.ruta}"

    @property
    def clave(self) -> str:
        sin_ext = self.ruta.removeprefix("data/").removesuffix(".json")
        return f"{self.commit[:12]}/{sin_ext}"

    @property
    def url(self) -> str:
        return f"{REPO}/blob/{self.commit}/{self.ruta}"


def _git(clon: Path, *args: str, entrada: bytes | None = None) -> bytes:
    r = subprocess.run(
        ["git", "-C", str(clon), *args],
        input=entrada,
        capture_output=True,
        env=GIT_ENV,
    )
    if r.returncode != 0:
        raise ClonIncompleto(
            f"git {' '.join(args)}: {r.stderr.decode(errors='replace').strip()}"
        )
    return r.stdout


def comprobar_que_estan(clon: Path, ficheros: list[Fichero]) -> None:
    """Que todos estén en el clon, sin leer su contenido."""
    salida = _git(
        clon,
        "cat-file",
        "--batch-check",
        entrada="".join(f"{f.ref}\n" for f in ficheros).encode(),
    ).decode()
    faltan = [
        f.ruta
        for f, linea in zip(ficheros, salida.splitlines(), strict=True)
        if linea.endswith("missing")
    ]
    if faltan:
        raise ClonIncompleto(
            f"Faltan {len(faltan)} ficheros en el clon (el primero, {faltan[0]}). "
            "¿Falta el `git sparse-checkout add` de esos ficheros, o el `git fetch` "
            "del commit del índice?"
        )


def leer_blobs(clon: Path, ficheros: list[Fichero]) -> Iterator[bytes]:
    """Los bytes exactos de cada fichero, de uno en uno, con un solo proceso git."""
    proc = subprocess.Popen(
        ["git", "-C", str(clon), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=GIT_ENV,
    )
    assert proc.stdin is not None and proc.stdout is not None
    try:
        for f in ficheros:
            proc.stdin.write(f"{f.ref}\n".encode())
            proc.stdin.flush()
            cabecera = proc.stdout.readline().decode().strip()
            if cabecera.endswith("missing"):
                raise ClonIncompleto(f"{f.ruta} no está en el clon.")
            tam = int(cabecera.rsplit(" ", 1)[1])
            contenido = proc.stdout.read(tam)
            proc.stdout.read(1)  # el salto de línea que sigue al contenido
            yield contenido
    finally:
        proc.stdin.close()
        proc.wait()


@dataclass(frozen=True)
class Plan:
    indices: list[tuple[Fichero, bytes]]
    resto: list[Fichero]
    por_liga: dict[int, int]


def planificar(clon: Path, ligas: dict[int, tuple[str | None, int]] = LIGAS) -> Plan:
    """Lee los índices, comprueba que las ligas están completas y que están todos
    sus `events` y `lineups`. No escribe nada."""
    head = _git(clon, "rev-parse", "HEAD").decode().strip()
    indices = [
        Fichero(
            commit or head, f"data/matches/{liga}/{TEMPORADA}.json", statsbomb_partidos
        )
        for liga, (commit, _) in ligas.items()
    ]
    comprobar_que_estan(clon, indices)

    leidos: list[tuple[Fichero, bytes]] = []
    por_liga: dict[int, int] = {}
    ids: list[int] = []
    errores: list[str] = []
    for (liga, (_, esperados)), f, contenido in zip(
        ligas.items(), indices, leer_blobs(clon, indices), strict=True
    ):
        f.validar(contenido)
        partidos = json.loads(contenido)
        por_liga[liga] = len(partidos)
        if len(partidos) != esperados:
            errores.append(
                f"liga {liga}: {len(partidos)} partidos, se esperaban {esperados}"
            )
        ids += [m["match_id"] for m in partidos]
        leidos.append((f, contenido))
    if len(set(ids)) != len(ids):
        errores.append("hay partidos repetidos entre índices")
    if errores:
        raise ClonIncompleto("; ".join(errores))

    resto = [
        Fichero(head, f"data/{carpeta}/{i}.json", validar)
        for i in ids
        for carpeta, validar in (
            ("events", statsbomb_eventos),
            ("lineups", statsbomb_alineaciones),
        )
    ]
    comprobar_que_estan(clon, resto)
    return Plan(leidos, resto, por_liga)


def importar(
    clon: Path,
    cache: Cache,
    ligas: dict[int, tuple[str | None, int]] = LIGAS,
    avance: Callable[[int, int], None] | None = None,
) -> dict[str, int]:
    """Copia a la caché los índices y los `events` y `lineups` de cada partido.

    Se puede repetir: lo que ya está con el mismo contenido no se reescribe, y con
    otro distinto falla (`ConflictoCache`). Si un fichero no pasa el validador, se
    para ahí; lo copiado antes queda, y es bueno.
    """
    plan = planificar(clon, ligas)
    total_bytes = 0
    for f, contenido in plan.indices:
        cache.guardar(FUENTE, f.clave, f.url, contenido, f.validar)
        total_bytes += len(contenido)
    for n, (f, contenido) in enumerate(
        zip(plan.resto, leer_blobs(clon, plan.resto), strict=True), 1
    ):
        cache.guardar(FUENTE, f.clave, f.url, contenido, f.validar)
        total_bytes += len(contenido)
        if avance:
            avance(n, len(plan.resto))
    return {
        "partidos": sum(plan.por_liga.values()),
        "ficheros": len(plan.indices) + len(plan.resto),
        "bytes": total_bytes,
        **{f"liga_{k}": v for k, v in plan.por_liga.items()},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="StatsBomb 2015/16, del clon a la caché.")
    p.add_argument("clon", type=Path, help="carpeta del clon de hudl/open-data")
    p.add_argument(
        "--cache",
        type=Path,
        default=None,
        help="raíz de la caché (por defecto, ESCANER_CACHE o ../cache-escaner)",
    )
    a = p.parse_args(argv)
    cache = Cache(a.cache or raiz_por_defecto())

    def avance(n: int, total: int) -> None:
        if n % 250 == 0 or n == total:
            print(f"  {n}/{total}", flush=True)

    try:
        resumen = importar(a.clon, cache, avance=avance)
    except (ClonIncompleto, PayloadInvalido) as e:
        print(f"Parado: {e}", file=sys.stderr)
        return 1
    for k, v in resumen.items():
        print(f"{k}: {v:,}".replace(",", "."))
    print(f"Caché: {cache.raiz / FUENTE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
