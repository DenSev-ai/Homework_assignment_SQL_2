-- ============================================================
-- Схему базы фильмов (SQLite) я держу в этом файле: его использует мой import_csv.py.
-- ============================================================

CREATE TABLE IF NOT EXISTS imdb_movies (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,  -- суррогатный ключ
    name      TEXT    NOT NULL,                   -- название фильма
    year      INTEGER NOT NULL,                   -- год выпуска
    genre     TEXT,                               -- жанры через ' | '
    duration  TEXT,                               -- длительность строкой (2h 22min)
    country   TEXT,                               -- страна производства
    director  TEXT,                               -- режиссёр
    rating    REAL,                               -- рейтинг IMDb (0..10)
    votes     INTEGER,                            -- количество голосов
    link      TEXT UNIQUE                         -- ссылка на карточку IMDb
);

-- Индексы под запросы домашнего задания.
CREATE INDEX IF NOT EXISTS idx_imdb_movies_year   ON imdb_movies(year);
CREATE INDEX IF NOT EXISTS idx_imdb_movies_rating ON imdb_movies(rating);

-- Так я проверял содержимое после импорта.
SELECT COUNT(*) AS movies_total FROM imdb_movies;
