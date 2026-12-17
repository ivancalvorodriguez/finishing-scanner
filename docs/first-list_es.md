# Los delanteros en racha a mitad de temporada: ¿les duró?

*Escáner de finalización, primera lista · Datos: Hudl Statsbomb open data, 2015/16 · Diciembre de 2026*

Cada invierno, los clubes miran a un delantero que ha marcado más de lo que merecían sus ocasiones y tienen que decidir: ¿es un gran finalizador o está en una racha de suerte? He vuelto a una temporada en la que ya sabemos qué pasó después.

Cogí la 2015/16 en las cinco grandes ligas y comparé los goles de cada delantero con sus goles esperados (xG), sin penaltis. Después partí la temporada en dos. ¿Quién estaba más por encima o por debajo de su xG a mitad de temporada, y qué hizo después?

![Goles menos xG en cada mitad de la temporada, con intervalos del 95 %](img/first-list_es.png)

**A mitad de temporada, nadie había demostrado nada.** De los 98 delanteros con al menos 20 tiros en cada vuelta, ninguno tuvo una primera vuelta que la suerte no pudiera explicar por sí sola: todos los intervalos del 95 % cruzan el cero. Ni siquiera el de Karim Benzema, primero de la lista con 14 goles y 8,5 de xG.

**Eso sí, como grupo, los diez primeros siguieron por encima de su xG.** Estaban 39,5 goles por encima en la primera vuelta y 23,1 en la segunda. Solo por suerte, lo normal sería que quedaran entre −13 y +13.

**Pero tres nombres cargan con casi todo.** Luis Suárez, Gonzalo Higuaín y Antoine Griezmann suman +19,5 de esos +23,1. Los otros siete pasaron de +27,3 a +3,6. Lucas Pérez pasó de +4,4 a −1,9. Y el delantero que más superó su xG en la segunda vuelta, Zlatan Ibrahimović (+11,3), no estaba entre los diez primeros a mitad de temporada.

Así que probablemente haya algo de habilidad real para finalizar en la lista. Lo que la lista no puede hacer en enero es decirte quién la tiene.

## Lo que esta lista no puede decirte

- **Las muestras pequeñas mienten.** Dale a un delantero medio 14 tiros, que valen más o menos 1,9 de xG. Una de cada diez veces marcará cuatro goles o más, y una de cada siete no marcará ninguno. El mismo jugador, la misma habilidad.
- **El xG es de mi propio modelo, no el de Statsbomb.** El de Statsbomb usa una instantánea de dónde están el portero y los defensas en el momento del tiro. El mío no tiene datos de tracking ni posiciones de los jugadores, ni siquiera la del portero. Solo conoce el tiro: distancia, ángulo, parte del cuerpo, si es de primeras, tipo de jugada y cómo llega el pase. Su error es más o menos un 6 % mayor. Un delantero que se queda a menudo solo ante el portero puede parecer mejor finalizador de lo que es. Con el xG de Statsbomb, los mismos diez pasan de +38,2 a +20,2.
- **Los 98 delanteros juntos marcan un 7 % más de lo que espera mi modelo** (1.072 goles con 1.006 de xG). Una pequeña parte de cada «más» es de todo el grupo, no del jugador.
- **Para estar aquí hacen falta 20 tiros en las dos vueltas.** 29 delanteros llegaron a 20 en la primera pero no en la segunda, y no he comprobado por qué. Imanol Agirretxe (+4,8) habría sido segundo.
- **La temporada es de hace diez años.** Understat, la fuente que pensaba usar para esta temporada, lleva caído desde principios de noviembre, y no he encontrado otra fuente abierta que permita descargar tiros con xG. Statsbomb ofrece gratis la 2015/16 de las cinco grandes ligas. Por eso son cinco ligas y no más.

## Desde dónde llegan los tiros

La finalización tiene mucho ruido, pero desde dónde tira un delantero es mucho más estable: entre las dos vueltas, el xG por tiro tiene una correlación de 0,60, frente a 0,12 de los goles menos xG por tiro.

| Cómo empezó la jugada | Tiros | xG por tiro | Goles por tiro | Distancia mediana |
|---|--:|--:|--:|--:|
| Contraataque | 926 | 0,18 | 0,18 | 16,5 m |
| Córner | 1.371 | 0,15 | 0,12 | 9,3 m |
| Juego abierto | 5.312 | 0,14 | 0,14 | 14,6 m |
| Falta, no directa | 1.914 | 0,12 | 0,13 | 12,7 m |
| Saque de banda | 2.289 | 0,11 | 0,13 | 13,4 m |
| Falta directa | 263 | 0,07 | 0,07 | 25,7 m |

*Los 329 delanteros, 12.075 tiros. Después de un córner, mi modelo es demasiado generoso: 0,15 de xG por tiro para 0,12 goles.*

Dos delanteros de los diez primeros enseñan la diferencia. Suárez hizo 134 tiros de 0,18 de xG cada uno, el 2 % desde 25 metros o más. Hatem Ben Arfa hizo 87 de 0,07, el 36 % desde esa distancia.

## Lo que viene ahora

En enero encogeré estos números: acercaré a cada delantero a la media, y más cuantos menos tiros tenga. Después usaré el mismo método con cinco delanteros de LaLiga de esta temporada, con todos los tiros apuntados por mí en partidos en directo.

## La lista completa

Goles menos xG, sin penaltis, con su intervalo del 95 %. En cada tabla, los cuatro primeros números son de la primera vuelta y los cuatro últimos, de la segunda.

**Los que más por encima de su xG estaban en la primera vuelta**

| Delantero | Liga | Tiros | Goles | xG | Goles − xG [95 %] | Tiros | Goles | xG | Goles − xG [95 %] |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Karim Benzema | LaLiga | 51 | 14 | 8,5 | +5,5 [−0,8; +15,0] | 47 | 10 | 8,8 | +1,2 [−4,0; +9,6] |
| Gonzalo Higuaín | Serie A | 96 | 17 | 12,4 | +4,6 [−2,5; +14,8] | 83 | 16 | 10,2 | +5,8 [−1,1; +15,7] |
| Lucas Pérez | LaLiga | 54 | 11 | 6,6 | +4,4 [−1,1; +13,1] | 43 | 5 | 6,9 | −1,9 [−5,3; +4,8] |
| Cédric Bakambu | LaLiga | 21 | 8 | 3,6 | +4,4 [−0,2; +12,1] | 28 | 4 | 3,8 | +0,2 [−2,7; +6,4] |
| Luis Suárez | LaLiga | 69 | 15 | 10,8 | +4,2 [−2,4; +14,0] | 65 | 22 | 13,5 | +8,5 [+0,3; +19,8] |
| Hatem Ben Arfa | Ligue 1 | 48 | 6 | 2,5 | +3,5 [−0,3; +10,6] | 39 | 6 | 3,3 | +2,7 [−1,1; +9,8] |
| Antoine Griezmann | LaLiga | 43 | 10 | 6,6 | +3,4 [−1,8; +11,8] | 47 | 11 | 5,8 | +5,2 [−0,3; +13,9] |
| Javier Hernández | Bundesliga | 38 | 11 | 7,7 | +3,3 [−2,2; +12,0] | 25 | 5 | 3,2 | +1,8 [−1,6; +8,4] |
| Federico Dionisi | Serie A | 49 | 6 | 2,9 | +3,1 [−0,7; +10,2] | 36 | 2 | 2,3 | −0,3 [−2,1; +4,9] |
| Massimo Maccarone | Serie A | 46 | 8 | 5,0 | +3,0 [−1,6; +10,7] | 35 | 4 | 4,0 | −0,0 [−2,9; +6,2] |

**Los que más por debajo**

| Delantero | Liga | Tiros | Goles | xG | Goles − xG [95 %] | Tiros | Goles | xG | Goles − xG [95 %] |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Edin Džeko | Serie A | 43 | 1 | 5,1 | −4,1 [−5,0; +0,5] | 43 | 5 | 7,2 | −2,2 [−5,6; +4,4] |
| Giampaolo Pazzini | Serie A | 30 | 0 | 3,2 | −3,2 [−3,2; +0,5] | 46 | 3 | 5,2 | −2,2 [−4,6; +3,6] |
| Martin Braithwaite | Ligue 1 | 66 | 5 | 8,1 | −3,1 [−6,5; +3,5] | 39 | 4 | 4,9 | −0,9 [−3,8; +5,4] |
| Andrea Belotti | Serie A | 32 | 2 | 4,8 | −2,8 [−4,6; +2,4] | 37 | 6 | 6,1 | −0,1 [−3,9; +7,0] |
| Luca Toni | Serie A | 31 | 1 | 3,8 | −2,8 [−3,7; +1,8] | 27 | 2 | 4,5 | −2,5 [−4,3; +2,7] |
| Guido Carrillo | Ligue 1 | 25 | 1 | 3,5 | −2,5 [−3,5; +2,1] | 23 | 3 | 3,6 | −0,6 [−3,0; +5,2] |
| Nolan Roux | Ligue 1 | 32 | 2 | 4,5 | −2,5 [−4,2; +2,8] | 26 | 6 | 3,8 | +2,2 [−1,6; +9,2] |
| Cameron Jerome | Premier League | 28 | 3 | 5,4 | −2,4 [−4,8; +3,4] | 21 | 0 | 2,4 | −2,4 [−2,4; +1,3] |
| Timo Werner | Bundesliga | 34 | 3 | 5,1 | −2,1 [−4,5; +3,7] | 30 | 3 | 4,3 | −1,3 [−3,7; +4,5] |
| Fabio Quagliarella | Serie A | 49 | 4 | 6,0 | −2,0 [−4,9; +4,3] | 51 | 3 | 4,3 | −1,3 [−3,6; +4,5] |

El intervalo es el exacto de Poisson para los goles, menos el xG. Las vueltas se separan por jornada: 19 y 19, o 17 y 17 en la Bundesliga. Delantero es quien jugó más de la mitad de sus minutos de punta, así que los extremos quedan fuera. La Ligue 1 tiene 377 de sus 380 partidos. Para repetirlo, ejecuta `python -m escaner.lista`; los datos no están en este repositorio, porque su licencia no lo permite.

**Datos: Hudl Statsbomb open data.**

Iván Calvo Rodríguez
