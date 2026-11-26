# escaner

> ¿Quién está finalizando por encima o por debajo de lo esperable, y cuánto de eso es habilidad y cuánto es ruido? Delanteros de las cinco grandes ligas, sin penaltis, con los tiros y el intervalo siempre al lado.

## Estado

En construcción. **Understat, la fuente de los tiros, está caído desde el 3 nov 2026.** Lo que hay hoy no depende de él:

- `migrations/0001_esquema.sql`: el esquema de destino en Postgres.
- `src/escaner/cache.py`: la caché en bruto, que valida antes de guardar.
- `src/escaner/descarga.py`: las descargas, que respetan las normas de cada fuente.
- `src/escaner/ingesta.py`: un partido de Understat, de la caché a Postgres, tal cual.
- `migrations/0002_radar.sql`: la vista `player_finishing`, el radar del finalizador sin penaltis.

Todo probado contra un partido inventado (`tests/fixtures/understat/`), con la forma que Understat lleva años sirviendo. **La forma exacta de su API actual está sin comprobar**: cuando vuelva, se confirma con un partido real antes de cargar nada.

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

## Tests

```
python -m pip install -e .[dev]
python -m pytest
```

Los tests del esquema, de la ingesta y del radar levantan un Postgres 18 de usar y tirar con Docker: hace falta Docker en marcha. Los de la caché y las descargas no salen a la red: todo lo de fuera son dobles y datos inventados.
