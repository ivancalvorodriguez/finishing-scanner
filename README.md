# escaner

**Which forwards finish better than their chances, and how much of it is luck?** A finishing scanner for the big five leagues: no penalties, and always with the number of shots and the interval next to the name.

[![First list: goals minus xG in each half of 2015/16](docs/img/first-list.png)](docs/first-list.md)

**First list (2015/16):** at the halfway point, luck alone could explain every one of the 98 forwards. As a group, the top ten did stay above their xG, but three names carry almost all of it. [Read it, with its limits →](docs/first-list.md) · [En español](docs/first-list_es.md)

*Data: Hudl Statsbomb open data. No data in this repository. The rest of this page is in Spanish.*

---

> ¿Quién está finalizando por encima o por debajo de lo esperable, y cuánto de eso es habilidad y cuánto es ruido? Delanteros de las cinco grandes ligas, sin penaltis, con los tiros y el intervalo siempre al lado.

## Estado

En construcción. **Desde el 30 nov 2026, el escáner aprende de StatsBomb 2015/16 de las cinco ligas** (1.823 partidos, en la caché desde el 3 dic) y se aplica a tiros de partidos actuales apuntados a mano. Understat, la fuente prevista, está caído desde el 3 nov 2026 y entra si vuelve y sus condiciones lo permiten. Lo que hay hoy:

- `migrations/0001_esquema.sql`: el esquema de destino en Postgres.
- `src/escaner/cache.py`: la caché en bruto, que valida antes de guardar.
- `src/escaner/descarga.py`: las descargas, que respetan las normas de cada fuente.
- `src/escaner/ingesta.py`: un partido de Understat, de la caché a Postgres, tal cual.
- `migrations/0002_radar.sql`: la vista `player_finishing`, el radar del finalizador sin penaltis.
- `src/escaner/statsbomb.py`: StatsBomb 2015/16 de las cinco ligas, del clon de `git` a la caché (ver *StatsBomb 2015/16: de qué versión sale*).
- `migrations/0003_statsbomb.sql`: el esquema `statsbomb`, con las vistas `player_season` (quién es delantero) y `model_shot` (lo que usa el modelo de xG).
- `src/escaner/ingesta_statsbomb.py`: StatsBomb, de la caché a Postgres. **Cargados el 3 dic 2026 en la base local:** 1.823 partidos, 45.719 tiros (486 penaltis) y 50.579 apariciones.
- `src/escaner/xg.py` y `modelo/xg_coef.csv`: el modelo de xG con lo que se apunta viendo la tele (ver *Modelo de xG*).
- `src/escaner/finalizacion.py`: la finalización en bruto de los delanteros de la 2015/16, sin encoger: goles menos xG, xG por tiro y G ÷ xG, con el xG del escáner (con la liga del delantero fuera del ajuste) y el de StatsBomb lado a lado, y la dispersión que daría el puro azar. La tabla entera va a `<ESCANER_CACHE>/salidas/`, fuera del repo.
- `src/escaner/vueltas.py`: los tiros por delantero de la 2015/16 y la primera vuelta frente a la segunda: goles menos xG por tiro en cada una y su correlación, al lado de la que daría el puro azar y de la del xG por tiro. La vuelta sale de la jornada, no de la fecha. La tabla y tres gráficos (`src/escaner/graficos_vueltas.py`, con matplotlib), a `<ESCANER_CACHE>/salidas/`, fuera del repo.
- `src/escaner/lista.py` y `docs/first-list.md`: la primera lista, en inglés. Los diez delanteros más por encima de su xG en la primera vuelta y los diez más por debajo, con 20 tiros o más en cada una, su intervalo y lo que hicieron en la segunda; y la calidad de tiro por situación. La figura (`src/escaner/graficos_lista.py`) lleva el logo de StatsBomb con `--logo`.
- `datos/tiros_apuntados.csv` y `src/escaner/apuntados.py`: los tiros de partidos actuales apuntados a mano, una fila por tiro, y su xG con el modelo. Los códigos y las columnas, en `docs/chuleta-tiros.md`. Son observaciones propias: pueden ir al repo.

La ingesta de Understat está probada contra un partido inventado (`tests/fixtures/understat/`), con la forma que Understat lleva años sirviendo. **La forma exacta de su API actual está sin comprobar**: cuando vuelva, se confirma con un partido real antes de cargar nada. La de StatsBomb, contra un partido inventado en su formato (`tests/fixtures/statsbomb/`), y después con los 1.823 partidos reales.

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

**StatsBomb, en su propio esquema (`statsbomb`)**, con sus ids y sus valores tal cual (`Left Foot`, `From Corner`, `Off T`...), sin mezclarlos con los de Understat. Comparte `source`, `download`, `league` (con `statsbomb_competition_id`) y `season`.

| Tabla o vista | Una fila por | Notas |
|---|---|---|
| `statsbomb.team`, `statsbomb.player` | equipo, jugador | Con el id de StatsBomb |
| `statsbomb.match` | partido | Con la duración real de cada parte (`Half End`) y tres procedencias: índice, `events` y `lineups` |
| `statsbomb.appearance` | jugador y partido | Minutos de las posiciones de la alineación y si fue titular. El convocado que no juega no tiene fila |
| `statsbomb.position_time` | jugador, partido y posición | Minutos en cada posición: de aquí sale quién es delantero |
| `statsbomb.shot` | tiro | Solo lo que se puede apuntar desde la tele, más `statsbomb_xg`. `pass_category`, `is_penalty` e `is_goal`, calculadas |
| `statsbomb.player_season` | jugador, liga y temporada | Minutos, minutos de delantero e `is_forward` |
| `statsbomb.model_shot` | tiro sin penalti | Con `distance` y `angle` a la portería: lo que usa el modelo de xG |

**Delantero (regla 2):** más de la mitad de sus minutos de la temporada en esa liga como `Center Forward`, `Left Center Forward`, `Right Center Forward` o `Secondary Striker` (segunda punta, que en la 2015/16 no aparece). Los extremos (`Left Wing`, `Right Wing`) y el mediapunta (`Center Attacking Midfield`) no cuentan, aunque marquen mucho. En la 2015/16 salen 352 delanteros: 59 en la Bundesliga, 62 en LaLiga, 76 en la Ligue 1, 74 en la Premier y 81 en la Serie A; con 900 minutos o más, 195.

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
| StatsBomb: tiro, `x`, `y` | StatsBomb 2015/16 | Campo de 120 × 80 yardas, se ataca hacia x = 120. Tres tiros directos de córner están en x = 120,2 y 120,4, detrás de la línea: se dejan tal cual, y su `angle` sale un poco negativo |
| StatsBomb: `body_part`, `shot_type`, `play_pattern`, `technique`, `outcome` | StatsBomb 2015/16 | Tal cual. Los penaltis salen de `shot_type = 'Penalty'` (486). Los goles en propia puerta no son tiros en StatsBomb (157, todos los goles sin tiro) |
| StatsBomb: `first_time` | StatsBomb 2015/16 | StatsBomb solo escribe el verdadero: sin el campo, se guarda falso |
| StatsBomb: `pass_category` | Del pase que da el tiro (`key_pass_id`) | `Cut Back`, `Through Ball`, `Cross`, `Other` o `None` (sin pase: rechace, regate...). Si el pase lleva varias marcas, gana el pase atrás (578 van marcados también como centro), después el pase al hueco y después el centro |
| StatsBomb: `statsbomb_xg` | StatsBomb 2015/16 | Su modelo, con *freeze frames*. Solo para comparar: no es comparable con el de Understat, y el modelo del escáner no puede usar lo que él usa |
| StatsBomb: minutos | De las posiciones de `lineups` | Cada tramo, de su entrada a su salida, o al final del partido si no tiene salida; las partes duran lo que dice su `Half End`. Los tramos no se solapan: algún cambio en el añadido de la primera parte viene etiquetado como de la segunda. **En 38 de 3.646 equipo-partido hay más de 11 jugadores a la vez** por errores de la alineación (un `Player On` y un cambio a la vez, y los dos siguen): 1.549 minutos de más, el 0,04 % del total. Se dejan, sin corregir a mano |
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

## Base de datos local

Los datos de StatsBomb no se redistribuyen (1.2.1): la base vive en un Postgres 18 en Docker, en esta máquina, con un volumen. La cadena de conexión, en `.env` (fuera del repo), como `ESCANER_DB_URL`.

```
docker run --detach --name escaner-db --restart unless-stopped --env POSTGRES_USER=escaner --env POSTGRES_DB=escaner --env POSTGRES_PASSWORD=<la de .env> --publish 127.0.0.1:5433:5432 --volume escaner_pgdata:/var/lib/postgresql postgres:18
```

Migraciones, en orden, con el `psql` del contenedor (en cmd, una por una):

```
docker exec -i escaner-db psql -U escaner -d escaner -v ON_ERROR_STOP=1 --single-transaction -f - < migrations\0001_esquema.sql
docker exec -i escaner-db psql -U escaner -d escaner -v ON_ERROR_STOP=1 --single-transaction -f - < migrations\0002_radar.sql
docker exec -i escaner-db psql -U escaner -d escaner -v ON_ERROR_STOP=1 --single-transaction -f - < migrations\0003_statsbomb.sql
```

Carga de StatsBomb (unos 5 minutos; se puede repetir, no duplica):

```
python -m escaner.ingesta_statsbomb
```

## Modelo de xG

Las fichas usan el xG de este modelo, no el de StatsBomb, porque los tiros actuales se apuntan a mano viendo la tele. Es una regresión logística, como la de la *Lesson 2* de Soccermatics, con lo que se puede apuntar desde la tele: distancia y ángulo, cabeza u otra parte del cuerpo (la referencia es el pie), de primeras, tipo de jugada (falta directa, después de un balón parado, contraataque; la referencia es el juego normal) y cómo llega el pase (pase atrás, al hueco, centro u otro; la referencia es sin pase). **No usa *tracking* ni *freeze frames*:** no sabe dónde están el portero ni los defensas. En la tele el portero se ve muchas veces, pero no siempre, y apuntar a mano su posición y la de los defensas en cada tiro no sería fiable.

`python -m escaner.xg` valida dejando fuera una liga cada vez y guarda en `modelo/xg_coef.csv` los coeficientes ajustados con las cinco: xG = 1 / (1 + e^(−Σ coef·variable)), con la distancia en yardas y el ángulo en radianes.

**Validación (4 dic 2026, 45.233 tiros sin penalti, 4.338 goles):**

- **Log loss:** 0,2626 el modelo y 0,2482 el de StatsBomb, un 6 % peor. Sin ninguna variable, el log loss sería 0,3160, así que el modelo consigue el 79 % de la mejora del de StatsBomb.
- **xG total:** 4.342 para 4.338 goles. Por liga, la peor es la Premier: 989 de xG para 914 goles.
- **Calibración:** buena hasta 0,5. Por encima, exagera: 0,65 de media para un 59 % de goles. Es justo donde StatsBomb ve al portero.

**Qué le falta (regla 4):** el modelo aprende de la temporada 2015/16, de hace diez años, y se aplica a tiros de hoy apuntados a mano, con el error que eso trae.

**Para que valga con tiros apuntados**, hay que apuntarlos como StatsBomb: la jugada es cómo empezó la posesión, no lo último que pasó; de cabeza nunca es de primeras; y el saque de córner no es un centro. Todo, en `docs/chuleta-tiros.md`.

## Tests

```
python -m pip install -e .[dev]
python -m pytest
```

Los tests del esquema, de las ingestas y del radar levantan un Postgres 18 de usar y tirar con Docker: hace falta Docker en marcha. Los de la caché y las descargas no salen a la red: todo lo de fuera son dobles y datos inventados.
