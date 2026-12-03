"""De la caché a Postgres: un partido de Understat, tal cual.

Lee el JSON en bruto de una entrada de la caché y lo carga en el esquema:

- **Nada se traduce.** `Penalty`, `Head`, `Throughball` entran como los escribe
  Understat; los números, como `Decimal`, sin pasar por `float`.
- **Procedencia en cada fila:** se registra la descarga (URL, hora, SHA-256) en
  `download` y todo lo que entra apunta a ella.
- **Se puede repetir:** lo que ya está no se duplica (`ON CONFLICT DO NOTHING`).
- **Todo o nada:** un partido va en una transacción; si un valor no cabe en el
  esquema (un `CHECK`), no queda nada a medias.
"""

import json
from dataclasses import dataclass
from decimal import Decimal

import psycopg

from escaner.cache import Entrada, understat_partido

FUENTE_UNDERSTAT = 1  # `source.id`, de la migración 0001


@dataclass(frozen=True)
class Cargado:
    tiros: int
    minutos: int
    jugadores: int


def registrar_descarga(
    conn: psycopg.Connection, entrada: Entrada, fuente: int = FUENTE_UNDERSTAT
) -> int:
    """Id de `download` para esta entrada de la caché; la crea si no está."""
    fila = conn.execute(
        "INSERT INTO download (source_id, url, fetched_at, sha256, cache_key) "
        "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (url, sha256) DO NOTHING "
        "RETURNING id",
        (
            fuente,
            entrada.url,
            entrada.descargado_en,
            entrada.sha256,
            f"{entrada.fuente}/{entrada.clave}",
        ),
    ).fetchone()
    if fila is None:
        fila = conn.execute(
            "SELECT id FROM download WHERE url = %s AND sha256 = %s",
            (entrada.url, entrada.sha256),
        ).fetchone()
    return fila[0]


def _id(
    conn: psycopg.Connection, tabla: str, understat_id: int, columnas: dict
) -> tuple[int, bool]:
    """Id interno de la fila con ese `understat_id`; la crea si no está.

    Devuelve también si es nueva. `tabla` y las columnas son siempre literales de
    este módulo, nunca datos de la fuente.
    """
    nombres = ", ".join(["understat_id", *columnas])
    marcas = ", ".join(["%s"] * (len(columnas) + 1))
    fila = conn.execute(
        f"INSERT INTO {tabla} ({nombres}) VALUES ({marcas}) "
        "ON CONFLICT (understat_id) DO NOTHING RETURNING id",
        (understat_id, *columnas.values()),
    ).fetchone()
    if fila is not None:
        return fila[0], True
    return conn.execute(
        f"SELECT id FROM {tabla} WHERE understat_id = %s", (understat_id,)
    ).fetchone()[0], False


def cargar_partido(conn: psycopg.Connection, entrada: Entrada, liga: str) -> Cargado:
    """Carga un partido de Understat de la caché. `liga` es el código de Understat
    (`EPL`, `La_liga`...): solo las cinco de `league`."""
    contenido = entrada.leer()
    understat_partido(contenido)  # lo guardado ya pasó por aquí; por si acaso
    datos = json.loads(contenido, parse_float=Decimal)
    info = datos["match_info"]

    with conn.transaction():
        fila = conn.execute(
            "SELECT id FROM league WHERE understat_code = %s", (liga,)
        ).fetchone()
        if fila is None:
            raise ValueError(f"Liga fuera del escáner: {liga!r} (regla 2)")
        league_id = fila[0]
        descarga = registrar_descarga(conn, entrada)

        temporada = int(info["season"])
        conn.execute(
            "INSERT INTO season (start_year) VALUES (%s) ON CONFLICT DO NOTHING",
            (temporada,),
        )

        equipos = {
            lado: _id(
                conn,
                "team",
                int(info[lado]),
                {"name": info[f"team_{lado}"], "download_id": descarga},
            )[0]
            for lado in ("h", "a")
        }
        jugado = info["h_goals"] is not None and info["a_goals"] is not None
        partido = _id(
            conn,
            "match",
            int(info["id"]),
            {
                "league_id": league_id,
                "season": temporada,
                "kickoff": info["date"],
                "home_team_id": equipos["h"],
                "away_team_id": equipos["a"],
                "home_goals": int(info["h_goals"]) if jugado else None,
                "away_goals": int(info["a_goals"]) if jugado else None,
                "download_id": descarga,
            },
        )[0]

        jugadores_nuevos = 0

        def jugador(understat_id: str, nombre: str) -> int:
            nonlocal jugadores_nuevos
            id_, nuevo = _id(
                conn,
                "player",
                int(understat_id),
                {"name": nombre, "download_id": descarga},
            )
            jugadores_nuevos += nuevo
            return id_

        minutos = 0
        for lado in ("h", "a"):
            for r in datos["rosters"][lado].values():
                cur = conn.execute(
                    "INSERT INTO appearance (match_id, player_id, team_id, position, "
                    "minutes, download_id) VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT DO NOTHING",
                    (
                        partido,
                        jugador(r["player_id"], r["player"]),
                        equipos[lado],
                        r["position"],
                        int(r["time"]),
                        descarga,
                    ),
                )
                minutos += cur.rowcount

        tiros = 0
        for lado in ("h", "a"):
            for s in datos["shots"][lado]:
                cur = conn.execute(
                    "INSERT INTO shot (understat_id, match_id, player_id, side, "
                    "minute, x, y, xg, result, situation, shot_type, last_action, "
                    "assisted_by, "
                    "download_id) VALUES "
                    "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (understat_id) DO NOTHING",
                    (
                        int(s["id"]),
                        partido,
                        jugador(s["player_id"], s["player"]),
                        s["h_a"],
                        int(s["minute"]),
                        Decimal(s["X"]),
                        Decimal(s["Y"]),
                        Decimal(s["xG"]),
                        s["result"],
                        s["situation"],
                        s["shotType"],
                        s["lastAction"],
                        s["player_assisted"],
                        descarga,
                    ),
                )
                tiros += cur.rowcount

    return Cargado(tiros=tiros, minutos=minutos, jugadores=jugadores_nuevos)
