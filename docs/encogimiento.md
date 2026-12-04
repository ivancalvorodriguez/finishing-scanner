# El encogimiento de la finalización

> Hoja de la S9 (2 dic 2026), a partir de la clase B01 de Statistical Rethinking («Multilevel Models») y de los renacuajos del cap. 13. Se vuelve a abrir el jueves de la S14 (7 ene 2027), cuando toque estimar α.

La pregunta del escáner es la métrica 8 del radar: goles sin penalti menos npxG, **encogido**. Esta hoja dice qué significa «encogido» y por qué.

## El modelo

Para cada delantero *j*:

```
G_j ~ Poisson(θ_j · X_j)      G = goles sin penalti, X = npxG acumulado
θ_j ~ Gamma(α, α)             media 1, desviación 1/√α
```

- **θ es la finalización.** θ = 1: marca lo que le da el xG. θ = 1,2: un 20 % más.
- **Gamma(α, α) es el grupo.** Todos los delanteros salen de la misma distribución, centrada en 1. α dice cuánto se parecen entre sí: con α = 40, la desviación de θ entre delanteros es 0,16; con α = 5, 0,45.
- **Después de ver sus tiros** (la gamma y la Poisson se llevan bien, y no hace falta muestrear):

  ```
  θ_j | datos ~ Gamma(α + G_j, α + X_j)
  ```

- **La media, leída como una mezcla:**

  ```
  E[θ_j] = (α + G_j) / (α + X_j) = w · (G_j / X_j) + (1 − w) · 1,    con  w = X_j / (α + X_j)
  ```

  Lo que dice esa fórmula es lo que importa: la estimación es una media ponderada entre lo que marca el jugador (G ÷ X) y la media del grupo (1). El peso de su propio dato, *w*, solo crece cuando su xG acumulado se acerca a α. **α funciona como un xG ficticio que todos traen de casa.**

## Lo mismo que los renacuajos

| Renacuajos (cap. 13) | Escáner |
|---|---|
| Un tanque | Un delantero |
| Renacuajos que sobreviven, S | Goles sin penalti, G |
| Renacuajos en el tanque, N | npxG acumulado, X (la exposición) |
| `a[tanque]`, en log-odds | θ, la finalización |
| `a ~ Normal(a_bar, sigma)` | θ ~ Gamma(α, α) |
| `a_bar`, se estima | La media es 1, fija: el xG ya está calibrado a la media de la liga |
| `sigma` grande → encoge poco | α grande → encoge **mucho** (al revés: α es como 1/sigma²) |
| `m_13_1`, un parámetro suelto por tanque | G ÷ X en bruto: sobreajuste |
| Una sola tasa para todos | θ = 1 para todos, «nadie finaliza mejor»: infraajuste |

## Las tres preguntas que quedaron del 30/11

1. **¿Qué es el grupo?** Los delanteros de las cinco ligas juntos, sin penaltis, de StatsBomb 2015/16, que es de donde se estima α. No va por liga: con una temporada por liga habría pocos delanteros para estimar cinco α, y nada dice todavía que la finalización se reparta distinto en cada liga. Si se quiere mirar, es un α por liga con un α común encima: otro nivel, más adelante.
2. **¿Hacia qué media se encoge un delantero con 14 tiros?** Hacia θ = 1: marcar lo que le da el xG. Con 14 tiros tendrá alrededor de 1,5 de xG, mucho menos que cualquier α razonable, así que *w* es casi 0 y se queda casi en 1.
3. **¿Cómo entra el xG?** Como exposición, multiplicando a θ, igual que N en los renacuajos. No es una variable más del modelo: es el «cuántas oportunidades tuvo». Un delantero con poco xG acumulado pesa poco y se encoge mucho; uno con mucho xG se mueve casi solo.

## El caso de los 14 tiros, con números

Dos delanteros inventados: uno con 5 goles y 1,5 de xG en 14 tiros, y otro con 20 goles y 15 de xG. Media de θ y su intervalo del 80 %:

| | 5 G / 1,5 xG (14 tiros) | 20 G / 15 xG |
|---|---|---|
| En bruto (G ÷ X) | 3,33 | 1,33 |
| α = 40 (w = 0,04 y 0,27) | 1,08 (0,88-1,30) | 1,09 (0,91-1,27) |
| α = 5 (w = 0,23 y 0,75) | 1,54 (0,96-2,19) | 1,25 (0,94-1,58) |

- Con α = 40, la racha de 14 tiros desaparece: pasa de 3,33 a 1,08, y su intervalo cruza el 1. El de 15 de xG queda en el mismo sitio, pero con un intervalo más estrecho: lo que separa a los dos es la incertidumbre, no la media.
- Con α = 5, el de 14 tiros sigue pareciendo un finalizador de élite (1,54).
- **Quien decide es α, y por eso no se elige a mano:** se estima con los datos, como `sigma` en `m_13_2`.

Para repetir las cuentas (en el `.venv` de `futbol_datos`, que tiene scipy; el `.venv-escaner` no):

```python
from scipy import stats
a, G, X = 40, 5, 1.5
post = stats.gamma(a + G, scale=1 / (a + X))
post.mean(), post.ppf([0.1, 0.9])   # 1.08, [0.88, 1.30]
```

## Con mis palabras

**¿Por qué la racha de 14 tiros casi desaparece?**

Con 14 tiros, el delantero solo ha acumulado unos 1,5 de xG. Es muy poca información, comparada con lo que ya sabemos de cómo se reparte la finalización entre todos los delanteros. El modelo mezcla su dato (3,33) con la media del grupo (1), y su dato pesa `w = X/(α+X)`: con α = 40, un 4 %. Por eso la estimación se queda en 1,08. Cinco goles en 14 tiros es justo lo que el azar produce a menudo, como el 5 de 5 en una charca de 5 renacuajos. Para que la racha cuente, tendría que mantenerse mientras su xG acumulado se acerca a α.

**¿Por qué el valor de α lo decide todo?**

α dice cuánto se parecen los delanteros entre sí: la desviación de θ en el grupo es 1/√α. Si α es grande, casi todos finalizan igual, así que una racha es más probablemente ruido y se encoge mucho. Si α es pequeño, de verdad hay delanteros muy distintos y una racha puede ser habilidad, así que se encoge poco. Con los mismos 5 goles y 1,5 de xG, α = 40 da 1,08 y α = 5 da 1,54: el delantero cambia de normal a élite solo por α. Por eso α no se elige a mano. Se estima con los datos (StatsBomb 2015/16), como `sigma` en el multinivel de los renacuajos.

**Infraajuste, sobreajuste y encogimiento, en tres líneas:**

- **Modelo único para todos:** la misma tasa para todos ignora las diferencias reales entre grupos. Es infraajuste: decir que todos los delanteros finalizan igual.
- **Modelo por grupo:** cada grupo solo aprende de sus datos y, con pocos datos, se cree el ruido. Es sobreajuste: creerse la racha de 14 tiros.
- **Cuánto se encoge:** depende de lo que se parecen los grupos (`sigma` en los renacuajos, α en el escáner), de cuántos datos tiene el grupo (`N` o el xG acumulado) y de lo lejos que esté de la media.

## Avisos

- **Poisson es una aproximación.** Los goles salen de tiros, cada uno con su probabilidad: en rigor, una suma de Bernoullis. Con xG por tiro pequeños (casi todos por debajo de 0,3), la Poisson se le parece mucho. Si un delantero vive de penaltis o de tiros a puerta vacía, deja de valer, y por eso los penaltis van fuera.
- **α depende del xG con el que se mida.** α es lo que se separan los delanteros *de ese* xG. Si los tiros de la temporada en curso van con el modelo de xG propio (la regresión logística entrenada con StatsBomb 2015/16), α se estima con ese mismo modelo, no con el xG de StatsBomb.

## Pendiente (S14, 7 ene 2027)

- [ ] Estimar α con StatsBomb 2015/16: los delanteros de las cinco ligas, G y X de cada uno, y α por máxima verosimilitud (la marginal de G es una binomial negativa) o con PyMC, `θ ~ Gamma(α, α)` y un prior para α.
- [ ] Contrastarlo: con el α de la primera vuelta, ¿el θ encogido predice la segunda mejor que G ÷ X en bruto?
- [ ] Elegir PyMC o NumPyro antes (lunes 4 ene) y no cambiar.
