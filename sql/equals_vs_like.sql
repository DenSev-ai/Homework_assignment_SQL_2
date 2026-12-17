-- ============================================================
-- Сравнение операторов = и LIKE (пункт 3 моего домашнего задания)
-- База: base.db, таблица: imdb_movies
-- Эти запросы я выполнял в DBeaver (SQLite) по блокам, сверху вниз.
-- ============================================================

-- 1) '=' сравнивает строку ЦЕЛИКОМ и требует точного совпадения.
--    Название с уточнением ('The Matrix' vs 'Matrix') уже не совпадёт.
SELECT id, name, year
FROM imdb_movies
WHERE name = 'The Matrix';

SELECT id, name, year
FROM imdb_movies
WHERE name = 'Matrix';            -- 0 строк: '=' не ищет подстроку

-- 2) LIKE без масок ведёт себя как '=', но для латиницы не учитывает регистр.
SELECT id, name, year
FROM imdb_movies
WHERE name LIKE 'the matrix';

-- 3) LIKE с маской % (любая последовательность символов) ищет ПОДСТРОКУ.
SELECT id, name, year
FROM imdb_movies
WHERE name LIKE '%Matrix%'
ORDER BY year DESC;

-- 4) Маска _ (ровно один символ).
SELECT id, name, year
FROM imdb_movies
WHERE name LIKE 'The Matr_x';

-- 5) В '=' символ % — это обычный символ, а не маска: строка не найдётся.
SELECT COUNT(*) AS equals_with_percent
FROM imdb_movies
WHERE name = '%Matrix%';

-- 6) В LIKE символ % — маска, поэтому тот же шаблон даёт несколько строк.
SELECT COUNT(*) AS like_substring
FROM imdb_movies
WHERE name LIKE '%Matrix%';

-- Вывод, который я сделал по результатам этих запросов:
--   '='  — точное сравнение всей строки, маски не поддерживает;
--   LIKE — сравнение по шаблону: % = любая последовательность (в т.ч. пустая),
--          _ = ровно один символ; регистр для латиницы не важен;
--   для «поиска по слову в названии» нужен LIKE '%слово%', а '=' для этого не годится.
