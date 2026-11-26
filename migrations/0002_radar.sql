-- El radar del finalizador (cuaderno, 20/11), por jugador, liga y temporada.
--
-- Sin penaltis y sin goles en propia puerta, que no son finalización de nadie.
-- Cada fila lleva sus tiros y sus minutos al lado (regla 1). La métrica 8 (goles sin
-- penalti − npxG) va en bruto: el encogimiento llega en la S9 y no se hace aquí.
--
-- Área grande, aproximada: Understat da X e Y de 0 a 1 sin decir las medidas del
-- campo. Con 105 × 68 m, el área va de X ≥ 88,5/105 y de Y entre 13,84/68 y 54,16/68.

CREATE VIEW player_finishing AS
WITH tiros AS (
    SELECT s.*, m.season, m.league_id
    FROM shot s
    JOIN match m ON m.id = s.match_id
    WHERE NOT s.is_penalty
      AND s.result <> 'OwnGoal'
),
minutos AS (
    SELECT a.player_id, m.season, m.league_id,
           sum(a.minutes) AS minutes,
           count(*)       AS matches
    FROM appearance a
    JOIN match m ON m.id = a.match_id
    GROUP BY a.player_id, m.season, m.league_id
),
agregado AS (
    SELECT mi.player_id, mi.season, mi.league_id, mi.minutes, mi.matches,
           count(t.id)                                          AS np_shots,
           coalesce(sum(t.xg), 0)                               AS npxg,
           count(t.id) FILTER (WHERE t.result = 'Goal')         AS np_goals,
           count(t.id) FILTER (WHERE t.shot_type = 'Head')      AS headers,
           count(t.id) FILTER (WHERE t.last_action = 'Throughball') AS after_throughball,
           count(t.id) FILTER (WHERE t.last_action = 'Cross')   AS after_cross,
           count(t.id) FILTER (
               WHERE t.x >= 88.5 / 105 AND t.y BETWEEN 13.84 / 68 AND 54.16 / 68
           )                                                    AS in_box
    FROM minutos mi
    LEFT JOIN tiros t
           ON t.player_id = mi.player_id
          AND t.season = mi.season
          AND t.league_id = mi.league_id
    GROUP BY mi.player_id, mi.season, mi.league_id, mi.minutes, mi.matches
)
SELECT a.player_id, p.name, a.season, a.league_id, a.minutes, a.matches,
       a.np_shots, a.npxg, a.np_goals,
       -- 1-2: volumen y peligro, por 90
       round(a.np_shots * 90.0 / nullif(a.minutes, 0), 2)        AS np_shots_p90,
       round(a.npxg * 90.0 / nullif(a.minutes, 0), 3)            AS npxg_p90,
       -- 3: calidad media de la ocasión
       round(a.npxg / nullif(a.np_shots, 0), 3)                  AS npxg_per_shot,
       -- 4-7: dónde y cómo llega, en proporción de sus tiros
       round(a.in_box::numeric / nullif(a.np_shots, 0), 3)       AS pct_in_box,
       round(a.headers::numeric / nullif(a.np_shots, 0), 3)      AS pct_headers,
       round(a.after_throughball::numeric / nullif(a.np_shots, 0), 3) AS pct_after_throughball,
       round(a.after_cross::numeric / nullif(a.np_shots, 0), 3)  AS pct_after_cross,
       -- 8: en bruto, sin encoger
       a.np_goals - a.npxg                                       AS np_goals_minus_npxg
FROM agregado a
JOIN player p ON p.id = a.player_id;

INSERT INTO schema_migration (version) VALUES ('0002');
