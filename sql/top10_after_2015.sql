-- ============================================================
-- Пункт 2 моего домашнего задания: топ-10 фильмов после 2015 года
-- База: base.db, таблица: imdb_movies
-- Этот запрос я выполнял в DBeaver при проверке задания.
-- ============================================================
SELECT id, name, year, rating, votes
FROM imdb_movies
WHERE year > 2015
ORDER BY rating DESC, votes DESC
LIMIT 10;

-- Дополнительные проверки, которые я сделал для отчёта:
-- 1) Ни один фильм из выборки не должен быть выпущен в 2015 году или раньше.
SELECT COUNT(*) AS wrong_years
FROM (
    SELECT year
    FROM imdb_movies
    WHERE year > 2015
    ORDER BY rating DESC, votes DESC
    LIMIT 10
)
WHERE year <= 2015;

-- 2) Ровно 10 строк в выборке (если в базе достаточно фильмов после 2015).
SELECT COUNT(*) AS total_after_2015
FROM imdb_movies
WHERE year > 2015;

-- 3) План запроса: используется ли индекс по году.
EXPLAIN QUERY PLAN
SELECT id, name, year, rating
FROM imdb_movies
WHERE year > 2015
ORDER BY rating DESC
LIMIT 10;
