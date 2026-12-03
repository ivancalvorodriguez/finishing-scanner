"""De la caché a Postgres: StatsBomb 2015/16, partido a partido, en `statsbomb.*`.

Lee los `matches`, `events` y `lineups` que `escaner.statsbomb` dejó en la caché y
los carga como la ingesta de Understat:

- **Nada se traduce.** `Left Foot`, `From Corner` u `Off T` entran como los escribe
  StatsBomb; las coordenadas y el xG, como `Decimal`, sin pasar por `float`.
- **Solo lo que se puede apuntar desde la tele**, más el `statsbomb_xg` para
  comparar. Sin *freeze frames*.
- **Minutos de las alineaciones:** cada tramo en una posición, de su entrada a su
  salida. Si no tiene salida, hasta el final del partido. Las partes duran lo que
  dice su `Half End`, con el añadido: el reloj de StatsBomb vuelve a 45:00 al
  empezar la segunda, aunque la primera acabe en el 47.
- **Procedencia en cada fila** (`download`), **se puede repetir** (`ON CONFLICT DO
  NOTHING`) y **todo o nada** por partido.

Uso: `python -m escaner.ingesta_statsbomb`, con la base en `ESCANER_DB_URL` (del
entorno o, si no está, del `.env` del repo, que no se sube).
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import psycopg

from escaner.cache import Cache, Entrada, raiz_por_defecto
from escaner.ingesta import registrar_descarga
from escaner.statsbomb import (
    COMMIT_DATOS,
    FUENTE,
    LIGAS,
    TEMPORADA,
    statsbomb_alineaciones,
    statsbomb_eventos,
    statsbomb_partidos,
)

FUENTE_STATSBOMB = 2  # `source.id`, de la migración 0003


@dataclass(frozen=True)
class Cargado:
    tiros: int
    apariciones: int


def _segundos(reloj: str) -> int:
    """`'47:30'` → 2850. El reloj de StatsBomb pasa de 59 minutos sin horas."""
    minutos, segundos = reloj.split(":")
    return int(minutos) * 60 + int(segundos)


@dataclass(frozen=True)
class Partes:
    """Duración real de cada parte, en segundos, de los eventos `Half End`."""

    primera: int
    segunda: int

    def transcurrido(self, reloj: str, parte: int) -> int:
        """Segundos jugados desde el inicio hasta ese momento del reloj."""
        s = _segundos(reloj)
        if parte == 1:
            return min(s, self.primera)
        if parte == 2:
            return self.primera + min(max(s - 45 * 60, 0), self.segunda)
        raise ValueError(f"Parte {parte}: la 2015/16 no tiene prórrogas.")

    @property
    def total(self) -> int:
        return self.primera + self.segunda


def partes(eventos: list[dict]) -> Partes:
    fin: dict[int, int] = {}
    for e in eventos:
        if e["type"]["name"] == "Half End":
            # Hay un `Half End` por equipo; vale el más tardío
            t = e["minute"] * 60 + e["second"]
            fin[e["period"]] = max(fin.get(e["period"], 0), t)
    if set(fin) != {1, 2}:
        raise ValueError(f"Se esperaban dos partes y hay {sorted(fin)}.")
    return Partes(primera=fin[1], segunda=fin[2] - 45 * 60)


def minutos_por_posicion(jugador: dict, p: Partes) -> tuple[dict[str, Decimal], bool]:
    """Minutos en cada posición y si fue titular. Sin posiciones, no jugó.

    Los tramos van en orden y no se solapan: uno no empieza antes de que acabe el
    anterior. StatsBomb etiqueta a veces con la parte equivocada un cambio en el
    añadido de la primera (`'45:03'` de la segunda en lugar de la primera), y sin
    esto esos minutos se contarían dos veces.
    """
    por_posicion: dict[str, int] = defaultdict(int)
    titular = False
    fin_anterior = 0
    for tramo in jugador["positions"]:
        desde = max(p.transcurrido(tramo["from"], tramo["from_period"]), fin_anterior)
        if tramo["to"] is None:
            hasta = p.total
        else:
            hasta = p.transcurrido(tramo["to"], tramo["to_period"])
        hasta = max(hasta, desde)
        por_posicion[tramo["position"]] += hasta - desde
        fin_anterior = hasta
        titular |= tramo["start_reason"] == "Starting XI"
    return {
        pos: (Decimal(s) / 60).quantize(Decimal("0.01"))
        for pos, s in por_posicion.items()
    }, titular


def cargar_partido(
    conn: psycopg.Connection,
    partido: dict,
    indice: Entrada,
    eventos: Entrada,
    alineaciones: Entrada,
) -> Cargado:
    """Carga un partido. `partido` es su entrada en el índice `indice`."""
    contenido_ev = eventos.leer()
    contenido_al = alineaciones.leer()
    statsbomb_eventos(contenido_ev)  # lo guardado ya pasó por aquí; por si acaso
    statsbomb_alineaciones(contenido_al)
    evs = json.loads(contenido_ev, parse_float=Decimal)
    equipos_al = json.loads(contenido_al)
    p = partes(evs)

    competicion = partido["competition"]["competition_id"]
    temporada = int(partido["season"]["season_name"][:4])

    with conn.transaction():
        fila = conn.execute(
            "SELECT id FROM league WHERE statsbomb_competition_id = %s",
            (competicion,),
        ).fetchone()
        if fila is None:
            raise ValueError(f"Competición fuera del escáner: {competicion} (regla 2)")
        league_id = fila[0]
        d_indice = registrar_descarga(conn, indice, FUENTE_STATSBOMB)
        d_eventos = registrar_descarga(conn, eventos, FUENTE_STATSBOMB)
        d_alineaciones = registrar_descarga(conn, alineaciones, FUENTE_STATSBOMB)
        conn.execute(
            "INSERT INTO season (start_year) VALUES (%s) ON CONFLICT DO NOTHING",
            (temporada,),
        )

        for lado in ("home", "away"):
            conn.execute(
                "INSERT INTO statsbomb.team (id, name, download_id) "
                "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (
                    partido[f"{lado}_team"][f"{lado}_team_id"],
                    partido[f"{lado}_team"][f"{lado}_team_name"],
                    d_indice,
                ),
            )
        conn.execute(
            "INSERT INTO statsbomb.match (id, league_id, season, match_date, "
            "kick_off, match_week, home_team_id, away_team_id, home_score, "
            "away_score, first_half_seconds, second_half_seconds, download_id, "
            "events_download_id, lineups_download_id) VALUES "
            "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (
                partido["match_id"],
                league_id,
                temporada,
                partido["match_date"],
                partido.get("kick_off"),
                partido.get("match_week"),
                partido["home_team"]["home_team_id"],
                partido["away_team"]["away_team_id"],
                partido["home_score"],
                partido["away_score"],
                p.primera,
                p.segunda,
                d_indice,
                d_eventos,
                d_alineaciones,
            ),
        )

        def jugador(id_: int, nombre: str, apodo: str | None, descarga: int) -> int:
            conn.execute(
                "INSERT INTO statsbomb.player (id, name, nickname, download_id) "
                "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                (id_, nombre, apodo, descarga),
            )
            return id_

        apariciones = 0
        for equipo in equipos_al:
            for j in equipo["lineup"]:
                if not j["positions"]:
                    continue  # convocado sin jugar
                por_posicion, titular = minutos_por_posicion(j, p)
                pid = jugador(
                    j["player_id"],
                    j["player_name"],
                    j.get("player_nickname"),
                    d_alineaciones,
                )
                cur = conn.execute(
                    "INSERT INTO statsbomb.appearance (match_id, player_id, team_id, "
                    "started, minutes, download_id) VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT DO NOTHING",
                    (
                        partido["match_id"],
                        pid,
                        equipo["team_id"],
                        titular,
                        sum(por_posicion.values(), Decimal(0)),
                        d_alineaciones,
                    ),
                )
                apariciones += cur.rowcount
                with conn.cursor() as c:
                    c.executemany(
                        "INSERT INTO statsbomb.position_time (match_id, player_id, "
                        "position, minutes) VALUES (%s, %s, %s, %s) "
                        "ON CONFLICT DO NOTHING",
                        [
                            (partido["match_id"], pid, pos, m)
                            for pos, m in por_posicion.items()
                        ],
                    )

        por_id = {e["id"]: e for e in evs}
        tiros = 0
        for e in evs:
            if e["type"]["name"] != "Shot":
                continue
            s = e["shot"]
            pase = (
                por_id[s["key_pass_id"]].get("pass", {}) if "key_pass_id" in s else None
            )
            hay_pase = pase is not None
            cur = conn.execute(
                "INSERT INTO statsbomb.shot (id, match_id, player_id, team_id, "
                "period, minute, second, x, y, body_part, shot_type, play_pattern, "
                "technique, first_time, outcome, statsbomb_xg, key_pass_id, "
                "pass_height, pass_technique, pass_cross, pass_through_ball, "
                "pass_cut_back, download_id) VALUES (%s, %s, %s, %s, %s, %s, %s, "
                "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT DO NOTHING",
                (
                    e["id"],
                    partido["match_id"],
                    jugador(e["player"]["id"], e["player"]["name"], None, d_eventos),
                    e["team"]["id"],
                    e["period"],
                    e["minute"],
                    e["second"],
                    e["location"][0],
                    e["location"][1],
                    s["body_part"]["name"],
                    s["type"]["name"],
                    e["play_pattern"]["name"],
                    s.get("technique", {}).get("name", "Normal"),
                    s.get("first_time", False),
                    s["outcome"]["name"],
                    s["statsbomb_xg"],
                    s.get("key_pass_id"),
                    pase.get("height", {}).get("name") if hay_pase else None,
                    pase.get("technique", {}).get("name") if hay_pase else None,
                    pase.get("cross", False) if hay_pase else None,
                    pase.get("through_ball", False) if hay_pase else None,
                    pase.get("cut_back", False) if hay_pase else None,
                    d_eventos,
                ),
            )
            tiros += cur.rowcount

    return Cargado(tiros=tiros, apariciones=apariciones)


def cargar_todo(
    conn: psycopg.Connection,
    cache: Cache,
    avance: Callable[[int, int], None] | None = None,
) -> dict[str, int]:
    """Las cinco ligas de `LIGAS`, de la caché a Postgres. Se puede repetir."""
    datos = COMMIT_DATOS[:12]
    trabajo: list[tuple[dict, Entrada]] = []
    for liga, (commit, esperados) in LIGAS.items():
        clave = f"{(commit or COMMIT_DATOS)[:12]}/matches/{liga}/{TEMPORADA}"
        indice = cache.get(FUENTE, clave)
        if indice is None:
            raise FileNotFoundError(
                f"{FUENTE}/{clave} no está en la caché: lanza antes escaner.statsbomb"
            )
        contenido = indice.leer()
        statsbomb_partidos(contenido)
        partidos = json.loads(contenido)
        if len(partidos) != esperados:
            raise ValueError(f"Liga {liga}: {len(partidos)} partidos de {esperados}.")
        trabajo += [(m, indice) for m in partidos]

    totales = {"partidos": 0, "tiros": 0, "apariciones": 0}
    for n, (m, indice) in enumerate(trabajo, 1):
        entradas = [
            cache.get(FUENTE, f"{datos}/{carpeta}/{m['match_id']}")
            for carpeta in ("events", "lineups")
        ]
        if None in entradas:
            raise FileNotFoundError(f"Faltan los events o lineups de {m['match_id']}.")
        cargado = cargar_partido(conn, m, indice, *entradas)
        totales["partidos"] += 1
        totales["tiros"] += cargado.tiros
        totales["apariciones"] += cargado.apariciones
        if avance:
            avance(n, len(trabajo))
    return totales


ENV = Path(__file__).resolve().parents[2] / ".env"


def url_del_env(env: Path = ENV) -> str | None:
    """`ESCANER_DB_URL` del `.env` del repo, si lo hay."""
    if not env.exists():
        return None
    for linea in env.read_text(encoding="utf-8").splitlines():
        clave, _, valor = linea.partition("=")
        if clave.strip() == "ESCANER_DB_URL":
            return valor.strip() or None
    return None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="StatsBomb 2015/16, de la caché a Postgres."
    )
    p.add_argument(
        "--db",
        default=os.environ.get("ESCANER_DB_URL") or url_del_env(),
        help="cadena de conexión (por defecto, ESCANER_DB_URL)",
    )
    p.add_argument("--cache", default=None, help="raíz de la caché")
    a = p.parse_args(argv)
    if not a.db:
        print("Falta la base: define ESCANER_DB_URL o pasa --db.", file=sys.stderr)
        return 1
    cache = Cache(a.cache or raiz_por_defecto())

    def avance(n: int, total: int) -> None:
        if n % 100 == 0 or n == total:
            print(f"  {n}/{total}", flush=True)

    with psycopg.connect(a.db) as conn:
        totales = cargar_todo(conn, cache, avance)
    for k, v in totales.items():
        print(f"{k} nuevos: {v:,}".replace(",", "."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
