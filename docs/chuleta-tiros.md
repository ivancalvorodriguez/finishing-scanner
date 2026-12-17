# Chuleta para apuntar tiros desde la tele

> Hoja de la S10 (10 dic 2026). Cada código es una variable del modelo de xG del escáner (`src/escaner/xg.py`), que aprendió de StatsBomb 2015/16. Para que el xG de un tiro apuntado valga, hay que apuntarlo **como lo habría apuntado StatsBomb**, no como lo contaría un comentarista. Los porcentajes de esta hoja salen de los 45.233 tiros sin penalti de la 2015/16 de las cinco ligas (Data: Hudl Statsbomb).

## Qué es un tiro

- **Sí:** cualquier intento de marcar, también el bloqueado. Tras un bloqueo, un rechace o un palo, mira si hay otro tiro: cada remate, su fila.
- **No:** un centro que entra sin querer, un gol en propia puerta (StatsBomb no los cuenta como tiro) ni los **penaltis**, que van con un palote abajo de la hoja (regla 2).
- **Tiro o pase, decide la intención, no cómo salió el balón.** Un remate mordido que acaba en un compañero, aunque en la práctica haga de pase, es tiro de quien remató. El punto es donde golpeó él; el resultado, `Fu` si lo primero que toca es el compañero (`Pa` o `Bl` si antes lo toca el portero o un defensa), porque el gol, si llega, es del otro. En la nota, quién acabó la jugada. Es la otra cara del centro que entra sin querer, que no es tiro. Si no distingues la intención, decide al comprobar con Sofascore y escribe en la nota que dudaste. Caso del 12 dic 2026: Raphinha, de cabeza, en el 15' del Málaga - Barça, acabó en gol de Fermín y se había apuntado como pase.

## Cada campo

| Campo | Códigos | Cómo lo apunta StatsBomb |
|---|---|---|
| **Cuerpo** | PD · PI · Ca · O | Pie derecho, pie izquierdo, cabeza, otra (pecho, rodilla, espalda...). |
| **1.ª** (de primeras) | S · N | S si remata sin controlar antes: el balón le llega y lo golpea en el mismo toque. **De cabeza, siempre N:** StatsBomb no marca ningún cabezazo como de primeras (0 de 7.521), y el cargador lo corrige solo. Con el pie, el 38 % de los tiros son de primeras. |
| **Jugada** | J · Co · Cr · Fa · Fd · Ba · O | **Cómo empezó la posesión** del equipo que tira, no lo que pasó justo antes del tiro. Ver abajo. |
| **Pase** | Ce · H · At · Ot · Sin | El **último pase** antes del tiro, el que StatsBomb llama *key pass*. Ver abajo. |
| **Result.** | G · Pa · Fu · Bl · Po | Lo primero que toca el balón: gol, parada (el portero, aunque luego vaya al palo o fuera), fuera, bloqueado (un defensa), poste (directo). Al modelo solo le importa si es gol. |
| **El punto** | En el campo de la hoja | Dónde golpea el balón. Cada cuadro, 5 m; las líneas del área, a 5,5, 11 y 16,5 m. |

### Jugada: cómo empezó la posesión

La posesión dura hasta que el **rival se hace con el balón**. Un despeje que vuelve a tu equipo o un rechace no la cortan. Por eso un tiro puede venir «de banda» aunque el saque fuera hace medio minuto.

| Código | Cuándo | En la 2015/16 |
|---|---|---|
| **Fd** | **El tiro es el lanzamiento de la falta.** Gana a todo lo demás. | 2.124 tiros. Vale más que «venir de falta»: coeficiente +0,81 frente a −0,30 |
| **Cr** | La posesión empezó en un **córner**, también las segundas jugadas mientras el rival no se haga con el balón. Un tiro directo de córner, también. | Mediana de 3 s del saque al tiro; el 11 % llega pasados 15 s |
| **Fa** | Empezó en una **falta que no se tira a puerta**: colgada al área, jugada en corto, sacada rápido. | Con las directas dentro, mediana de 5 s |
| **Ba** | Empezó en un **saque de banda**, aunque haya pasado mucho. | Mediana de 16 s; **el 23 % llega pasados 30 s**. Es el 18 % de todos los tiros |
| **Co** | **Contragolpe:** la posesión empieza con un robo o un despeje en campo propio y se ataca rápido, antes de que el rival se ordene. | Mediana de 9 s del inicio al tiro; casi nunca pasa de 30 s (1 %) |
| **O** | Empezó en un saque de puerta, del portero o de centro. | Mediana de 24-27 s |
| **J** | El resto: la posesión empezó con el balón en juego, sin ataque rápido. | Mediana de 19 s |

**Si no viste cómo empezó la posesión** (estabas apuntando el tiro anterior, la realización volvía de una repetición): rodea los dos más probables o déjalo en blanco (el modelo toma J y el tiro cuenta como incompleto). **La confusión del 2 dic, Co frente a Cr:** si hubo córner y nadie del rival controló el balón después, es Cr, por rápido que se jugara.

### Pase: el último antes del tiro

Si un pase encaja en dos, gana **At**, después **H** y después **Ce**, como en la ingesta del escáner.

| Código | Cuándo | En la 2015/16 |
|---|---|---|
| **At** pase atrás | Desde muy cerca de la línea de fondo, hacia atrás, al punto de penalti o al borde del área. | Sale a unos 4 m de la línea de fondo, el 74 % desde dentro del área. El 15 % acaba en gol |
| **H** al hueco | Entre los defensas o a su espalda, al espacio, para que el delantero llegue corriendo. | Sale por dentro, a unos 35 m de la portería. **El 30 % acaba en gol**: el pase que más pesa en el modelo (+1,06) |
| **Ce** centro | Desde la banda hacia el área, por alto o raso. **Una falta lateral colgada al área, sí suele ser Ce** (650 de 1.654). | Sale a unos 11 m de la línea de banda. El 14 % acaba en gol |
| **Ot** otro | Cualquier otro pase. **El saque de córner que acaba en tiro, siempre Ot:** StatsBomb no lo llama centro (3.142 frente a 2). | El 7 % acaba en gol |
| **Sin** | No hay pase: regate, rechace, robo, pérdida del rival o falta directa. | El 9 % acaba en gol |

## El CSV: `datos/tiros_apuntados.csv`

Una fila por tiro, sin penaltis. Son observaciones propias: pueden ir al repo, a diferencia del dato de StatsBomb.

**Solo cuentan los partidos vistos enteros en directo (decidido el 10 dic 2026).** Ningún resumen enseña todos los tiros: enseñan siempre los goles y solo parte de los fallos, así que con resúmenes el xG se queda corto, los goles no, y cualquier delantero parecería rendir por encima de su xG. Los tiros de un resumen se pueden apuntar para probar la hoja (`fuente = resumen`), pero `escaner.apuntados` los deja fuera de la cuenta. **Del delantero, solo sus tiros**, aunque la jugada se mira entera para saber cómo empezó la posesión.

| Columna | Qué va | Ejemplo |
|---|---|---|
| `fecha` | Fecha del partido, AAAA-MM-DD | `2026-12-05` |
| `competicion` | Liga o copa | `LaLiga` |
| `local`, `visitante` | Los equipos | `Local FC`, `Visitante CF` |
| `fuente` | `directo`; `resumen`, solo para probar la hoja | `directo` |
| `parte` | 1 o 2 (3 y 4, la prórroga) | `1` |
| `minuto` | El del reloj de la tele | `27` |
| `equipo` | El que tira | `Visitante CF` |
| `jugador` | Siempre escrito igual | `Delantero Uno` |
| `lateral_m` | Metros desde el eje del campo, negativo a la izquierda del que ataca (I en la hoja) | `-6` |
| `fondo_m` | Metros desde la línea de fondo | `14` |
| `cuerpo`, `primera`, `jugada`, `pase` | Los códigos de arriba; si dudaste entre dos, con barra (`H/Sin`); en blanco si no lo viste | `PD`, `S`, `J`, `H/Sin` |
| `resultado` | Un código, sin dudas | `Pa` |
| `tarde` | `S` si seguías escribiendo cuando empezó la jugada siguiente; si no, en blanco | |
| `nota` | Libre, sin comas | `rechace del portero` |

Una fila inventada, de ejemplo:

```
fecha,competicion,local,visitante,fuente,parte,minuto,equipo,jugador,lateral_m,fondo_m,cuerpo,primera,jugada,pase,resultado,tarde,nota
2026-12-05,LaLiga,Local FC,Visitante CF,directo,1,27,Visitante CF,Delantero Uno,-6,14,PD,S,J,H/Sin,Pa,,rechace del portero
```

En el propio CSV, debajo de la cabecera, van esta fila y lo que va en cada columna como comentarios: las líneas que empiezan por `#` no cuentan.

`python -m escaner.apuntados` lo comprueba (dice la línea de cada error) y da por jugador los tiros, los goles, el xG y cuántos tiros llevan dudas, campos en blanco o se apuntaron tarde. Las dudas promedian: el xG de `H/Sin` es la media del de `H` y el de `Sin`. Con `--fecha AAAA-MM-DD`, en lugar del resumen, el xG de cada tiro de los partidos de ese día, para el test del ojo tiro a tiro.

**Del punto al modelo:** los metros pasan a yardas sin estirar el campo (`x = 120 − fondo_m / 0,9144`, `y = 40 + lateral_m / 0,9144`), porque en StatsBomb las líneas del área están en sus medidas reales (18, 12 y 6 yardas) y casi todos los tiros caen cerca de ellas: solo el 1,4 % sale de más de 35 m.

## Lo que se dice siempre (regla 4)

- El modelo aprendió de la temporada 2015/16, de hace diez años, y la posición sale de la tele: un punto en una cuadrícula de 5 m.
- La muestra es la que tú ves: los partidos que eliges ver en directo, no todos los del delantero.
- Se vigila que el xG total de lo apuntado no se aleje de los goles reales.
