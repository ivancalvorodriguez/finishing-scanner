-- Esquema de destino del escáner de finalización.
--
-- Jugador, partido, tiro y minutos, con la liga y la temporada como dimensiones.
-- Procedencia en cada fila: todas las tablas de datos apuntan a `download`, que
-- guarda la fuente, la URL, la hora de descarga y el hash del fichero en bruto de
-- la caché (regla 4). Se descarga una vez, se guarda aquí y se trabaja contra
-- Postgres (regla 3).
--
-- Los nombres de valores (`Penalty`, `Head`, `Throughball`...) son los de la API de
-- Understat, tal cual, sin traducir: así no se pierde nada por el camino.

CREATE TABLE schema_migration (
    version     text        PRIMARY KEY,
    applied_at  timestamptz NOT NULL DEFAULT now()
);

-- De dónde sale cada dato y qué le falta (regla 4)
CREATE TABLE source (
    id          smallint PRIMARY KEY,
    code        text     NOT NULL UNIQUE,
    name        text     NOT NULL,
    url         text     NOT NULL,
    limitations text     NOT NULL
);

-- Una fila por fichero descargado: la procedencia de todo lo demás
CREATE TABLE download (
    id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id   smallint    NOT NULL REFERENCES source (id) ON DELETE RESTRICT,
    url         text        NOT NULL,
    fetched_at  timestamptz NOT NULL,
    sha256      text        NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    cache_key   text        NOT NULL,
    UNIQUE (url, sha256)
);

-- Dimensiones
CREATE TABLE league (
    id            smallint PRIMARY KEY,
    understat_code text    NOT NULL UNIQUE,
    name          text     NOT NULL,
    country       text     NOT NULL
);

CREATE TABLE season (
    start_year  smallint PRIMARY KEY CHECK (start_year BETWEEN 2014 AND 2100),
    label       text GENERATED ALWAYS AS (
        start_year::text || '/' || lpad(((start_year + 1) % 100)::text, 2, '0')
    ) STORED
);

CREATE TABLE team (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    understat_id  integer NOT NULL UNIQUE,
    name          text    NOT NULL,
    download_id   bigint  NOT NULL REFERENCES download (id) ON DELETE RESTRICT
);

CREATE TABLE player (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    understat_id  integer NOT NULL UNIQUE,
    name          text    NOT NULL,
    download_id   bigint  NOT NULL REFERENCES download (id) ON DELETE RESTRICT,
    -- Opcional y con su propia procedencia: la ficha tiene que funcionar sin ella.
    -- Fuente por decidir (Transfermarkt no permite la descarga automática).
    birth_date             date,
    birth_date_download_id bigint REFERENCES download (id) ON DELETE RESTRICT,
    CHECK ((birth_date IS NULL) = (birth_date_download_id IS NULL))
);

-- Hechos
CREATE TABLE match (
    id            integer  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    understat_id  integer  NOT NULL UNIQUE,
    league_id     smallint NOT NULL REFERENCES league (id) ON DELETE RESTRICT,
    season        smallint NOT NULL REFERENCES season (start_year) ON DELETE RESTRICT,
    -- Tal cual la da Understat, sin zona horaria: no dice en cuál está
    kickoff       timestamp NOT NULL,
    home_team_id  integer  NOT NULL REFERENCES team (id) ON DELETE RESTRICT,
    away_team_id  integer  NOT NULL REFERENCES team (id) ON DELETE RESTRICT,
    home_goals    smallint CHECK (home_goals >= 0),
    away_goals    smallint CHECK (away_goals >= 0),
    download_id   bigint   NOT NULL REFERENCES download (id) ON DELETE RESTRICT,
    CHECK (home_team_id <> away_team_id),
    CHECK ((home_goals IS NULL) = (away_goals IS NULL))
);

CREATE INDEX match_league_season ON match (league_id, season);

CREATE TABLE shot (
    id              bigint   GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    understat_id    bigint   NOT NULL UNIQUE,
    match_id        integer  NOT NULL REFERENCES match (id) ON DELETE RESTRICT,
    player_id       integer  NOT NULL REFERENCES player (id) ON DELETE RESTRICT,
    side            char(1)  NOT NULL CHECK (side IN ('h', 'a')),
    minute          smallint NOT NULL CHECK (minute BETWEEN 0 AND 130),
    x               numeric  NOT NULL CHECK (x BETWEEN 0 AND 1),
    y               numeric  NOT NULL CHECK (y BETWEEN 0 AND 1),
    xg              numeric  NOT NULL CHECK (xg BETWEEN 0 AND 1),
    result          text     NOT NULL CHECK (result IN (
        'Goal', 'SavedShot', 'MissedShot', 'BlockedShot', 'ShotOnPost', 'OwnGoal'
    )),
    situation       text     NOT NULL CHECK (situation IN (
        'OpenPlay', 'FromCorner', 'SetPiece', 'DirectFreekick', 'Penalty'
    )),
    shot_type       text     NOT NULL CHECK (shot_type IN (
        'RightFoot', 'LeftFoot', 'Head', 'OtherBodyPart'
    )),
    -- Cómo llega el tiro (Pass, Cross, Throughball, Rebound...). Sin lista cerrada:
    -- Understat tiene muchos valores y 'None' cuando no hay acción previa
    last_action     text     NOT NULL,
    assisted_by     text,
    is_penalty      boolean  GENERATED ALWAYS AS (situation = 'Penalty') STORED,
    download_id     bigint   NOT NULL REFERENCES download (id) ON DELETE RESTRICT
);

CREATE INDEX shot_player ON shot (player_id);
CREATE INDEX shot_match ON shot (match_id);

-- Minutos: una fila por jugador y partido
CREATE TABLE appearance (
    match_id     integer  NOT NULL REFERENCES match (id) ON DELETE RESTRICT,
    player_id    integer  NOT NULL REFERENCES player (id) ON DELETE RESTRICT,
    team_id      integer  NOT NULL REFERENCES team (id) ON DELETE RESTRICT,
    position     text     NOT NULL,
    minutes      smallint NOT NULL CHECK (minutes BETWEEN 0 AND 130),
    download_id  bigint   NOT NULL REFERENCES download (id) ON DELETE RESTRICT,
    PRIMARY KEY (match_id, player_id)
);

CREATE INDEX appearance_player ON appearance (player_id);

-- Datos de referencia
INSERT INTO source (id, code, name, url, limitations) VALUES
    (1, 'understat', 'Understat', 'https://understat.com',
     'Modelo de xG propio, ni el de Opta ni el de StatsBomb. Solo las cinco grandes '
     'ligas y la rusa. Caído desde el 3 nov 2026 («We will come back soon»).');

INSERT INTO league (id, understat_code, name, country) VALUES
    (1, 'EPL',        'Premier League', 'Inglaterra'),
    (2, 'La_liga',    'LaLiga',         'España'),
    (3, 'Bundesliga', 'Bundesliga',     'Alemania'),
    (4, 'Serie_A',    'Serie A',        'Italia'),
    (5, 'Ligue_1',    'Ligue 1',        'Francia');

INSERT INTO schema_migration (version) VALUES ('0001');
