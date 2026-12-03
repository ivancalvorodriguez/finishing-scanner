-- StatsBomb 2015/16 de las cinco ligas: de lo que aprende el escáner (30 nov 2026).
--
-- Un esquema aparte, `statsbomb`, con los valores tal cual los escribe StatsBomb
-- (`Left Foot`, `From Corner`, `Off T`...): nada se traduce, y no se mezclan con
-- los de Understat en las mismas columnas. Se comparten `source`, `download`,
-- `league` y `season`. Los ids son los de StatsBomb.
--
-- Solo entra lo que también se puede apuntar viendo la tele: el modelo de xG se
-- aplica después a tiros apuntados a mano, así que no usa *freeze frames*, presión
-- ni nada que desde la tele no se vea bien. `statsbomb_xg` va al lado, para
-- comparar.
--
-- El dato no se redistribuye (cláusula 1.2.1 del acuerdo): esta base vive en local.

INSERT INTO source (id, code, name, url, limitations) VALUES
    (2, 'statsbomb', 'StatsBomb open data', 'https://github.com/hudl/open-data',
     'Temporada 2015/16, hace diez años. xG de StatsBomb, no comparable con el de '
     'Understat. Ligue 1 con 377 partidos de 380 (nunca publicados: Troyes - '
     'Bordeaux, Saint-Étienne - PSG y Bastia - Gazélec Ajaccio). Bundesliga con el '
     'índice de partidos de b878744c (18 ago 2023): el export del 26 may 2026 lo '
     'dejó en los 34 del Leverkusen (issues #59 y #86). No se redistribuye (1.2.1) '
     'ni se usa con fines comerciales (1.2.2); lo publicado lleva su logo (1.4).');

ALTER TABLE league ADD COLUMN statsbomb_competition_id smallint UNIQUE;
UPDATE league SET statsbomb_competition_id = c.id
FROM (VALUES ('EPL', 2), ('La_liga', 11), ('Bundesliga', 9), ('Serie_A', 12),
             ('Ligue_1', 7)) AS c (code, id)
WHERE league.understat_code = c.code;

INSERT INTO season (start_year) VALUES (2015) ON CONFLICT DO NOTHING;

CREATE SCHEMA statsbomb;

CREATE TABLE statsbomb.team (
    id           integer PRIMARY KEY,  -- team_id de StatsBomb
    name         text    NOT NULL,
    download_id  bigint  NOT NULL REFERENCES download (id) ON DELETE RESTRICT
);

CREATE TABLE statsbomb.player (
    id           integer PRIMARY KEY,  -- player_id de StatsBomb
    name         text    NOT NULL,
    nickname     text,
    download_id  bigint  NOT NULL REFERENCES download (id) ON DELETE RESTRICT
);

CREATE TABLE statsbomb.match (
    id                   integer  PRIMARY KEY,  -- match_id de StatsBomb
    league_id            smallint NOT NULL REFERENCES league (id) ON DELETE RESTRICT,
    season               smallint NOT NULL REFERENCES season (start_year)
                                  ON DELETE RESTRICT,
    match_date           date     NOT NULL,
    kick_off             time,     -- sin zona horaria: StatsBomb no la da
    match_week           smallint,
    home_team_id         integer  NOT NULL REFERENCES statsbomb.team (id)
                                  ON DELETE RESTRICT,
    away_team_id         integer  NOT NULL REFERENCES statsbomb.team (id)
                                  ON DELETE RESTRICT,
    home_score           smallint NOT NULL CHECK (home_score >= 0),
    away_score           smallint NOT NULL CHECK (away_score >= 0),
    -- Duración real de cada parte, con el añadido, del evento `Half End`
    first_half_seconds   integer  NOT NULL CHECK (first_half_seconds > 0),
    second_half_seconds  integer  NOT NULL CHECK (second_half_seconds > 0),
    download_id          bigint   NOT NULL REFERENCES download (id)
                                  ON DELETE RESTRICT,  -- el índice de partidos
    events_download_id   bigint   NOT NULL REFERENCES download (id)
                                  ON DELETE RESTRICT,
    lineups_download_id  bigint   NOT NULL REFERENCES download (id)
                                  ON DELETE RESTRICT,
    CHECK (home_team_id <> away_team_id)
);

CREATE INDEX statsbomb_match_league_season ON statsbomb.match (league_id, season);

-- Minutos: una fila por jugador y partido, de las posiciones de la alineación
CREATE TABLE statsbomb.appearance (
    match_id     integer       NOT NULL REFERENCES statsbomb.match (id)
                               ON DELETE RESTRICT,
    player_id    integer       NOT NULL REFERENCES statsbomb.player (id)
                               ON DELETE RESTRICT,
    team_id      integer       NOT NULL REFERENCES statsbomb.team (id)
                               ON DELETE RESTRICT,
    started      boolean       NOT NULL,
    minutes      numeric(5, 2) NOT NULL CHECK (minutes BETWEEN 0 AND 130),
    download_id  bigint        NOT NULL REFERENCES download (id) ON DELETE RESTRICT,
    PRIMARY KEY (match_id, player_id)
);

CREATE INDEX statsbomb_appearance_player ON statsbomb.appearance (player_id);

-- Tiempo en cada posición del partido: de aquí sale quién es delantero (regla 2)
CREATE TABLE statsbomb.position_time (
    match_id   integer       NOT NULL,
    player_id  integer       NOT NULL,
    position   text          NOT NULL,
    minutes    numeric(5, 2) NOT NULL CHECK (minutes BETWEEN 0 AND 130),
    PRIMARY KEY (match_id, player_id, position),
    FOREIGN KEY (match_id, player_id)
        REFERENCES statsbomb.appearance (match_id, player_id) ON DELETE RESTRICT
);

CREATE TABLE statsbomb.shot (
    id                 uuid     PRIMARY KEY,  -- id del evento
    match_id           integer  NOT NULL REFERENCES statsbomb.match (id)
                                ON DELETE RESTRICT,
    player_id          integer  NOT NULL REFERENCES statsbomb.player (id)
                                ON DELETE RESTRICT,
    team_id            integer  NOT NULL REFERENCES statsbomb.team (id)
                                ON DELETE RESTRICT,
    period             smallint NOT NULL CHECK (period BETWEEN 1 AND 5),
    minute             smallint NOT NULL CHECK (minute BETWEEN 0 AND 130),
    second             smallint NOT NULL CHECK (second BETWEEN 0 AND 59),
    -- Campo de 120 × 80 yardas; se ataca hacia x = 120, con la portería entre
    -- y = 36 e y = 44. Hasta 121: tres tiros directos de córner de la 2015/16
    -- están en x = 120,2 y 120,4, un poco por detrás de la línea de fondo
    x                  numeric  NOT NULL CHECK (x BETWEEN 0 AND 121),
    y                  numeric  NOT NULL CHECK (y BETWEEN 0 AND 80),
    body_part          text     NOT NULL CHECK (body_part IN (
        'Right Foot', 'Left Foot', 'Head', 'Other'
    )),
    shot_type          text     NOT NULL CHECK (shot_type IN (
        'Open Play', 'Free Kick', 'Corner', 'Penalty', 'Kick Off'
    )),
    play_pattern       text     NOT NULL CHECK (play_pattern IN (
        'Regular Play', 'From Corner', 'From Free Kick', 'From Throw In',
        'Other', 'From Counter', 'From Goal Kick', 'From Keeper', 'From Kick Off'
    )),
    technique          text     NOT NULL,  -- Normal, Volley, Half Volley, Lob...
    -- StatsBomb solo escribe `first_time` cuando es verdadero
    first_time         boolean  NOT NULL,
    outcome            text     NOT NULL CHECK (outcome IN (
        'Goal', 'Saved', 'Off T', 'Blocked', 'Wayward', 'Post',
        'Saved Off Target', 'Saved to Post'
    )),
    statsbomb_xg       numeric  NOT NULL CHECK (statsbomb_xg BETWEEN 0 AND 1),
    -- El pase que da el tiro, tal cual. NULL si no lo hay (rechace, regate...)
    key_pass_id        uuid,
    pass_height        text,
    pass_technique     text,     -- Through Ball, Inswinging, Outswinging...
    pass_cross         boolean,
    pass_through_ball  boolean,
    pass_cut_back      boolean,
    CHECK ((key_pass_id IS NULL) = (pass_cross IS NULL)),
    CHECK ((key_pass_id IS NULL) = (pass_through_ball IS NULL)),
    CHECK ((key_pass_id IS NULL) = (pass_cut_back IS NULL)),
    -- Cómo llega el pase, lo que se apunta desde la tele. Si hay varias marcas,
    -- gana el pase atrás (casi siempre va también marcado como centro), después
    -- el pase al hueco y después el centro
    pass_category      text GENERATED ALWAYS AS (
        CASE
            WHEN key_pass_id IS NULL THEN 'None'
            WHEN pass_cut_back THEN 'Cut Back'
            WHEN pass_through_ball OR pass_technique = 'Through Ball'
                THEN 'Through Ball'
            WHEN pass_cross THEN 'Cross'
            ELSE 'Other'
        END
    ) STORED,
    is_penalty         boolean GENERATED ALWAYS AS (shot_type = 'Penalty') STORED,
    is_goal            boolean GENERATED ALWAYS AS (outcome = 'Goal') STORED,
    download_id        bigint   NOT NULL REFERENCES download (id) ON DELETE RESTRICT
);

CREATE INDEX statsbomb_shot_player ON statsbomb.shot (player_id);
CREATE INDEX statsbomb_shot_match ON statsbomb.shot (match_id);

-- Quién es delantero (regla 2): más de la mitad de sus minutos de la temporada en
-- esa liga, de delantero centro o de segunda punta. Los extremos (`Left Wing`,
-- `Right Wing`) y el mediapunta (`Center Attacking Midfield`) no cuentan.
-- `Secondary Striker` no aparece en 2015/16, pero es segunda punta.
CREATE VIEW statsbomb.player_season AS
SELECT a.player_id, p.name, m.league_id, m.season,
       count(*)                               AS matches,
       sum(a.minutes)                         AS minutes,
       coalesce(sum(pt.forward_minutes), 0)   AS forward_minutes,
       coalesce(sum(pt.forward_minutes), 0) * 2 > sum(a.minutes) AS is_forward
FROM statsbomb.appearance a
JOIN statsbomb.match m ON m.id = a.match_id
JOIN statsbomb.player p ON p.id = a.player_id
LEFT JOIN (
    SELECT match_id, player_id, sum(minutes) AS forward_minutes
    FROM statsbomb.position_time
    WHERE position IN ('Center Forward', 'Left Center Forward',
                       'Right Center Forward', 'Secondary Striker')
    GROUP BY match_id, player_id
) pt ON pt.match_id = a.match_id AND pt.player_id = a.player_id
GROUP BY a.player_id, p.name, m.league_id, m.season;

-- Lo que usa el modelo de xG: tiros sin penaltis, con distancia y ángulo a la
-- portería (8 yardas de ancho, centro en (120, 40)). El ángulo es el que abre la
-- portería desde el tiro, en radianes, como en la Lesson 2 de Soccermatics.
CREATE VIEW statsbomb.model_shot AS
SELECT s.id, s.match_id, m.league_id, m.season, s.player_id, s.team_id,
       s.x, s.y,
       sqrt(power(120 - s.x, 2) + power(40 - s.y, 2))       AS distance,
       atan2(8 * (120 - s.x),
             power(120 - s.x, 2) + power(40 - s.y, 2) - 16) AS angle,
       s.body_part, s.shot_type, s.play_pattern, s.pass_category, s.first_time,
       s.is_goal, s.statsbomb_xg
FROM statsbomb.shot s
JOIN statsbomb.match m ON m.id = s.match_id
WHERE NOT s.is_penalty;

INSERT INTO schema_migration (version) VALUES ('0003');
