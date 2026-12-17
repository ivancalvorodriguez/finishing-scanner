# Hot finishers at the halfway point: did it last?

*Finishing scanner, first list · Data: Hudl Statsbomb open data, 2015/16 · December 2026*

Every winter, clubs look at a striker who has scored more than his chances deserved and have to decide: is he a great finisher, or is he on a lucky run? I went back to a season where we already know what happened next.

I took 2015/16 in the big five leagues and compared each forward's goals with his expected goals (xG), without penalties. Then I split the season in two. Who was furthest above or below his xG at the halfway point, and what did he do next?

![Goals minus xG in each half of the season, with 95% intervals](img/first-list.png)

**At the halfway point, nobody had proved anything.** Of the 98 forwards with at least 20 shots in each half, not one had a first half that luck alone could not explain: every 95% interval crosses zero. Not even Karim Benzema, top of the list with 14 goals from 8.5 xG.

**As a group, though, the top ten did stay above their xG.** They were 39.5 goals over in the first half and 23.1 over in the second. Luck alone would usually leave them between −13 and +13.

**But three names carry almost all of it.** Luis Suárez, Gonzalo Higuaín and Antoine Griezmann add up to +19.5 of that +23.1. The other seven went from +27.3 to +3.6. Lucas Pérez went from +4.4 to −1.9. And the forward who beat his xG by most in the second half, Zlatan Ibrahimović (+11.3), was not in the top ten at the break.

So there is probably some real finishing skill in the list. What the list cannot do in January is tell you who has it.

## What this list cannot tell you

- **Small samples lie.** Give an average forward 14 shots, worth about 1.9 xG. One time in ten he will score four or more, and one time in seven he will score none. Same player, same skill.
- **The xG is my own model, not Statsbomb's.** Statsbomb's model uses a snapshot of where the goalkeeper and the defenders are when the shot is taken. Mine has no tracking data and no player positions, not even the goalkeeper's. It only knows the shot itself: distance, angle, body part, whether it was first time, type of play and how the pass arrived. Its error is about 6% larger. A forward who is often alone in front of the goalkeeper can look like a better finisher than he is. With Statsbomb's xG, the same ten go from +38.2 to +20.2.
- **The 98 forwards together score about 7% more than my model expects** (1,072 goals from 1,006 xG). A small part of every plus belongs to the whole group, not to the player.
- **You need 20 shots in both halves to be here.** 29 forwards reached 20 in the first half but not in the second, and I have not checked why. Imanol Agirretxe (+4.8) would have been second.
- **The season is ten years old.** Understat, the source I had planned to use for this season, has been offline since early November, and I found no other open source that allows downloading shot data with xG. Statsbomb offers 2015/16 for free, for the five big leagues. That is why it is five leagues and no more.

## Where the shots come from

Finishing is noisy, but where a forward shoots from is much more stable: between the two halves, xG per shot has a correlation of 0.60, against 0.12 for goals minus xG per shot.

| How the move started | Shots | xG per shot | Goals per shot | Median distance |
|---|--:|--:|--:|--:|
| Counter-attack | 926 | 0.18 | 0.18 | 16.5 m |
| Corner | 1,371 | 0.15 | 0.12 | 9.3 m |
| Open play | 5,312 | 0.14 | 0.14 | 14.6 m |
| Free kick, not direct | 1,914 | 0.12 | 0.13 | 12.7 m |
| Throw-in | 2,289 | 0.11 | 0.13 | 13.4 m |
| Direct free kick | 263 | 0.07 | 0.07 | 25.7 m |

*All 329 forwards, 12,075 shots. After corners my model is too generous: 0.15 xG per shot for 0.12 goals.*

Two forwards from the top ten show the difference. Suárez took 134 shots at 0.18 xG each, 2% of them from 25 metres or more. Hatem Ben Arfa took 87 at 0.07, 36% of them from that far.

## What comes next

In January I will shrink these numbers: pull each forward towards the average, and pull harder when he has fewer shots. Then I will use the same method on five forwards from this season's LaLiga, with every shot noted by me from live matches.

## The full list

Goals minus xG, without penalties, with its 95% interval. In each table, the first four numbers are the first half of the season and the last four, the second half.

**Furthest above their xG in the first half**

| Forward | League | Shots | Goals | xG | Goals − xG [95%] | Shots | Goals | xG | Goals − xG [95%] |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Karim Benzema | LaLiga | 51 | 14 | 8.5 | +5.5 [−0.8, +15.0] | 47 | 10 | 8.8 | +1.2 [−4.0, +9.6] |
| Gonzalo Higuaín | Serie A | 96 | 17 | 12.4 | +4.6 [−2.5, +14.8] | 83 | 16 | 10.2 | +5.8 [−1.1, +15.7] |
| Lucas Pérez | LaLiga | 54 | 11 | 6.6 | +4.4 [−1.1, +13.1] | 43 | 5 | 6.9 | −1.9 [−5.3, +4.8] |
| Cédric Bakambu | LaLiga | 21 | 8 | 3.6 | +4.4 [−0.2, +12.1] | 28 | 4 | 3.8 | +0.2 [−2.7, +6.4] |
| Luis Suárez | LaLiga | 69 | 15 | 10.8 | +4.2 [−2.4, +14.0] | 65 | 22 | 13.5 | +8.5 [+0.3, +19.8] |
| Hatem Ben Arfa | Ligue 1 | 48 | 6 | 2.5 | +3.5 [−0.3, +10.6] | 39 | 6 | 3.3 | +2.7 [−1.1, +9.8] |
| Antoine Griezmann | LaLiga | 43 | 10 | 6.6 | +3.4 [−1.8, +11.8] | 47 | 11 | 5.8 | +5.2 [−0.3, +13.9] |
| Javier Hernández | Bundesliga | 38 | 11 | 7.7 | +3.3 [−2.2, +12.0] | 25 | 5 | 3.2 | +1.8 [−1.6, +8.4] |
| Federico Dionisi | Serie A | 49 | 6 | 2.9 | +3.1 [−0.7, +10.2] | 36 | 2 | 2.3 | −0.3 [−2.1, +4.9] |
| Massimo Maccarone | Serie A | 46 | 8 | 5.0 | +3.0 [−1.6, +10.7] | 35 | 4 | 4.0 | −0.0 [−2.9, +6.2] |

**Furthest below**

| Forward | League | Shots | Goals | xG | Goals − xG [95%] | Shots | Goals | xG | Goals − xG [95%] |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Edin Džeko | Serie A | 43 | 1 | 5.1 | −4.1 [−5.0, +0.5] | 43 | 5 | 7.2 | −2.2 [−5.6, +4.4] |
| Giampaolo Pazzini | Serie A | 30 | 0 | 3.2 | −3.2 [−3.2, +0.5] | 46 | 3 | 5.2 | −2.2 [−4.6, +3.6] |
| Martin Braithwaite | Ligue 1 | 66 | 5 | 8.1 | −3.1 [−6.5, +3.5] | 39 | 4 | 4.9 | −0.9 [−3.8, +5.4] |
| Andrea Belotti | Serie A | 32 | 2 | 4.8 | −2.8 [−4.6, +2.4] | 37 | 6 | 6.1 | −0.1 [−3.9, +7.0] |
| Luca Toni | Serie A | 31 | 1 | 3.8 | −2.8 [−3.7, +1.8] | 27 | 2 | 4.5 | −2.5 [−4.3, +2.7] |
| Guido Carrillo | Ligue 1 | 25 | 1 | 3.5 | −2.5 [−3.5, +2.1] | 23 | 3 | 3.6 | −0.6 [−3.0, +5.2] |
| Nolan Roux | Ligue 1 | 32 | 2 | 4.5 | −2.5 [−4.2, +2.8] | 26 | 6 | 3.8 | +2.2 [−1.6, +9.2] |
| Cameron Jerome | Premier League | 28 | 3 | 5.4 | −2.4 [−4.8, +3.4] | 21 | 0 | 2.4 | −2.4 [−2.4, +1.3] |
| Timo Werner | Bundesliga | 34 | 3 | 5.1 | −2.1 [−4.5, +3.7] | 30 | 3 | 4.3 | −1.3 [−3.7, +4.5] |
| Fabio Quagliarella | Serie A | 49 | 4 | 6.0 | −2.0 [−4.9, +4.3] | 51 | 3 | 4.3 | −1.3 [−3.6, +4.5] |

The interval is the exact Poisson interval for the goals, minus the xG. The halves are split by matchday: 19 and 19, or 17 and 17 in the Bundesliga. A forward is a player who spent more than half of his minutes as a striker, so wingers are out. Ligue 1 has 377 of its 380 matches. To reproduce it, run `python -m escaner.lista`; the data is not in this repository, because its licence does not allow it.

**Data: Hudl Statsbomb open data.**

Iván Calvo Rodríguez
