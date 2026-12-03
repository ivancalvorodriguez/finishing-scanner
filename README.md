# escaner

> ¿Quién está finalizando por encima o por debajo de lo esperable, y cuánto de eso es habilidad y cuánto es ruido? Delanteros de las cinco grandes ligas, sin penaltis, con los tiros y el intervalo siempre al lado.

## Estado

En construcción. **Desde el 30 nov 2026, el escáner aprende de StatsBomb 2015/16 de las cinco ligas** (1.823 partidos, en la caché desde el 3 dic) y se aplica a tiros de partidos actuales apuntados a mano. Understat, la fuente prevista, está caído desde el 3 nov 2026 y entra si vuelve y sus condiciones lo permiten. Lo que hay hoy:

- `migrations/0001_esquema.sql`: el esquema de destino en Postgres.
- `src/escaner/cache.py`: la caché en bruto, que valida antes de guardar.
- `src/escaner/descarga.py`: las descargas, que respetan las normas de cada fuente.
- `src/escaner/ingesta.py`: un partido de Understat, de la caché a Postgres, tal cual.
- `migrations/0002_radar.sql`: la vista `player_finishing`, el radar del finalizador sin penaltis.
- `src/escaner/statsbomb.py`: StatsBomb 2015/16 de las cinco ligas, del clon de `git` a la caché (ver *StatsBomb 2015/16: de qué versión sale*).

La ingesta de Understat está probada contra un partido inventado (`tests/fixtures/understat/`), con la forma que Understat lleva años sirviendo. **La forma exacta de su API actual está sin comprobar**: cuando vuelva, se confirma con un partido real antes de cargar nada. La ingesta de StatsBomb (migración `0003`) y la tabla de procedencia de sus campos, más abajo, están por hacer.

## Cuatro reglas

1. **Ningún número sin su n al lado.** Si la ficha no enseña los tiros acumulados y el intervalo, miente.
2. **Cinco ligas y un perfil: delanteros, sin penaltis.** No hay más dato.
3. **Caché local.** Se descarga una vez, se guarda en Postgres y se trabaja contra Postgres.
4. **Di de dónde sale cada dato y qué le falta.**

## Esquema

| Tabla | Una fila por | Notas |
|---|---|---|
| `source` | fuente | Con lo que le falta (`limitations`) |
| `download` | fichero descargado | URL, hora de descarga y SHA-256 del fichero en bruto: la procedencia de todo lo demás |
| `league`, `season` | liga, temporada | Las dimensiones. Solo las cinco ligas |
| `team`, `player` | equipo, jugador | Con el id de Understat. La fecha de nacimiento es opcional y lleva su propia procedencia |
| `match` | partido | Liga, temporada, equipos y resultado |
| `shot` | tiro | Valores de Understat tal cual (`Penalty`, `Head`, `Throughball`...). `is_penalty`, calculada |
| `appearance` | jugador y partido | Minutos y posición |

Cada fila de datos apunta a `download` y no puede entrar sin ella.

## De dónde sale cada dato y qué le falta

La fecha de descarga de cualquier fila es `download.fetched_at`, por su `download_id`.

| Campo | Fuente | Limitación conocida |
|---|---|---|
| Tiro: minuto, resultado, jugador, asistente | Understat | Caído desde el 3 nov 2026 |
| Tiro: `x`, `y` | Understat | De 0 a 1, sin las medidas del campo: «desde el área» es una aproximación con 105 × 68 m |
| Tiro: `xg` | Understat | Modelo de xG propio, ni el de Opta ni el de StatsBomb. No es comparable con otros proveedores |
| Tiro: `situation` (`Penalty`...) | Understat | Los penaltis se quitan con ella. `soccerdata` los pierde: por eso se guarda el JSON en bruto |
| Tiro: `shot_type` (`Head`...) | Understat | Igual: `soccerdata` pierde `Head` |
| Tiro: `last_action` | Understat | Cómo llega el tiro. `soccerdata` lo tira, y sin él no hay métricas 6 y 7 del radar |
| Minutos y posición por partido | Understat | Posición del partido (`FW`, `AMR`, `Sub`...), no la del jugador |
| Equipos, partido, resultado | Understat | Hora del partido sin zona horaria |
| Fecha de nacimiento | Wikidata (consulta a mano), cruzada por el id de reep o, si no lo hay, por nombre y club | Opcional. Hay jugadores con dos fechas y fechas con solo el año. Transfermarkt no permite la descarga automática |
| Contrato, valor de mercado | **Sin fuente** | Fuera de la ficha, que funciona sin ellos |
| Ligas | Las cinco grandes | Solo esas: ni Segunda, ni RFEF, ni otras ligas (regla 2) |

## Caché y descargas

- **Se guardan los bytes tal como llegan**, comprimidos, con la URL, la hora y el hash al lado. Nunca un `DataFrame`: el lector de `soccerdata` pierde los penaltis, los remates de cabeza y `lastAction`.
- **Se valida antes de escribir.** Una página de mantenimiento servida con un 200 no entra en la caché, que es el fallo de `soccerdata` con Understat caído.
- **Se descarga una vez.** Lo que ya está en la caché no se vuelve a pedir, y una clave no se sobrescribe con otro contenido.
- **La caché no va al repo.** Vive en la carpeta de `ESCANER_CACHE`; si no está definida, en `../cache-escaner`.
- **Solo fuentes aprobadas a mano** (`POLITICAS` en `descarga.py`), con su robots.txt leído antes, una pausa de al menos 5 s entre peticiones (o el `Crawl-delay`, si es mayor) y un agente que dice lo que es. Nada que sirva para saltarse un bloqueo.

| Fuente | Descarga automática | Por qué |
|---|---|---|
| Understat | No, de momento | Caído. Cuando vuelva, se leen su robots.txt y sus condiciones antes de permitirla |
| Transfermarkt | No | Sus condiciones de uso prohíben el acceso automático, y su `license.xml` prohíbe todo uso por IA |
| Sofascore | No | Su API rechaza a los clientes automáticos |
| reep (v1) | Sí | Registro de ids entre proveedores, CC0. Da el id de Understat → Wikidata exacto para parte de los jugadores. No publica fechas de nacimiento |
| Wikidata | No (solo a mano) | Licencia CC0, pero su robots.txt cierra `/sparql` y `/w/api.php` a los robots. Una consulta hecha a mano en su web sí vale |
| StatsBomb open data (GitHub) | No (un clon de `git`, a mano) | Se baja una vez con un clon superficial y parcial, fuera del repo, nunca fichero a fichero. El dato no se redistribuye ni se usa con fines comerciales; lo publicado cita «Data: Hudl Statsbomb» con su logo |

### StatsBomb 2015/16: de qué versión sale

- **Repositorio:** <https://github.com/hudl/open-data> (antes `statsbomb/open-data`), rama `master`.
- **Commit:** `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`, clonado el 3 dic 2026.
- **Qué se baja:** `matches`, `events` y `lineups` de la temporada 2015/16 (`season_id` 27) de la Premier (2), LaLiga (11), Serie A (12), Bundesliga (9) y Ligue 1 (7).
- **Completas o no** (contado el 3 dic 2026 en `matches/<liga>/27.json`): Premier 380 de 380, LaLiga 380 de 380, Serie A 380 de 380, **Ligue 1 377 de 380** y **Bundesliga 34 de 306**. En total, 1.551 partidos de 1.826. La Ligue 1 tiene 377 en todas las versiones del fichero (salvo una en que salió vacío, entre el 14 dic 2023 y el 9 ene 2024, issue #42). Faltan Troyes - Bordeaux, Saint-Étienne - PSG y Bastia - Gazélec Ajaccio; ninguna issue del repositorio lo explica. Los minutos salen de las mismas alineaciones, así que las tasas por 90 minutos no se sesgan: esos seis equipos tienen un partido menos de tiros y también de minutos. **La Bundesliga es un error del índice:** tuvo los 306 hasta que el export del 26 may 2026 (`b0bc9f22dd77c206ddedc1d742893b3bbe64baec`) dejó en `matches/9/27.json` solo los 34 del Bayer Leverkusen. Los `events` y `lineups` de los otros 272 siguen en este commit, y el índice completo está en `b878744c829ac326f4560fbab37e084b03abe44d` (18 ago 2023). Lo cuentan las issues #59 y #86 del repositorio; en la PR #81, que lo arregla, un colaborador del repositorio (`cddr`) lo reconoce como error suyo y la aprueba el 12 nov 2026, y dice que la temporada entera se publicó a propósito. Sigue sin fusionar a 3 dic 2026.
- **Decidido el 3 dic 2026: entran las cinco ligas, 1.823 partidos.** La Bundesliga, con el índice de `b878744c` y los `events` y `lineups` del commit de arriba. La Ligue 1, con sus 377.
- **Del clon a la caché:** `python -m escaner.statsbomb <carpeta del clon>`. Lee los bytes exactos de git, no los de la carpeta (con `core.autocrlf=true` cambian los saltos de línea), no pide nada a la red y no copia nada si falta un partido o un fichero. Claves: `statsbomb/<commit12>/matches|events|lineups/...`, con la URL permanente del fichero en ese commit.
- **Licencia:** `LICENSE.pdf` de ese commit, SHA-256 `a5462e69aeb71a39268b760b110c5c2190a2e0cee3015ba976f66bd71f6c2bb4` (el mismo con `certutil` sobre el fichero y con `git cat-file`). Es el *StatsBomb Public Data User Agreement*, «last updated 8 September 2023»: no redistribuir (1.2.1), sin uso comercial (1.2.2), el logo en lo que se publique (1.4). Comprobado el 3 dic 2026.
- **Sin registro:** la cláusula 2.2 del acuerdo pide registrarse, pero el formulario ya no existe (comprobado el 30 nov 2026) y el README del repositorio no lo pide.

## Tests

```
python -m pip install -e .[dev]
python -m pytest
```

Los tests del esquema, de la ingesta y del radar levantan un Postgres 18 de usar y tirar con Docker: hace falta Docker en marcha. Los de la caché y las descargas no salen a la red: todo lo de fuera son dobles y datos inventados.
