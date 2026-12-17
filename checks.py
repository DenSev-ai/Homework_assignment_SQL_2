"""Мой проверочный скрипт по домашнему заданию (неинтерактивный прогон).

Последовательно выполняет все сценарии ДЗ и печатает отчёт:

1. состояние базы после импорта CSV;
2. пункт 1 ДЗ — поиск фильма по слову в названии;
3. пункт 2 ДЗ — топ-10 фильмов после 2015 года по рейтингу;
4. пункт 3 ДЗ — сравнение ``=`` и ``LIKE``;
5. пункт 4 ДЗ — удаление фильмов старше 2005 года и ``VACUUM``;
6. контрольные проверки (``COUNT``, ``integrity_check``, размер файла).

Запуск::

    python checks.py                # база base.db
    python checks.py --db base.db
"""

from __future__ import annotations

import argparse
import contextlib
import logging
import sys

import database
import main as app

TABLE_NAME = app.TABLE_NAME


class Tee:
    """Пишет вывод одновременно в консоль и в файл отчёта."""

    def __init__(self, *streams) -> None:
        self.streams = streams

    def write(self, data: str) -> int:
        """Дублирует строку во все потоки."""
        for stream in self.streams:
            stream.write(data)
        return len(data)

    def flush(self) -> None:
        """Сбрасывает буферы всех потоков."""
        for stream in self.streams:
            stream.flush()


def section(title: str) -> None:
    """Печатает заголовок раздела отчёта."""
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def run_checks(db_path: str) -> None:
    """Выполняет все проверки ДЗ и печатает результат в консоль."""
    app.DB_PATH = db_path
    manager = database.DatabaseManager(db_path)

    section("0. Состояние базы после импорта CSV")
    with manager:
        total = manager.count_records(TABLE_NAME)
        columns = manager.get_table_columns(TABLE_NAME)
        years = manager.select_query(
            f"SELECT MIN(year) AS min_year, MAX(year) AS max_year, "
            f"MIN(rating) AS min_rating, MAX(rating) AS max_rating FROM {TABLE_NAME}"
        )[0]
    print(f"Таблица:            {TABLE_NAME}")
    print(f"Столбцы:            {', '.join(columns)}")
    print(f"Всего фильмов:      {total}")
    print(f"Годы:               {years['min_year']}..{years['max_year']}")
    print(f"Рейтинги:           {years['min_rating']}..{years['max_rating']}")
    print(f"Размер файла базы:  {manager.db_size_bytes()} байт")

    section("1. ДЗ-1: поиск фильма по слову в названии ('godfather')")
    rows = app.search_movies_by_title_word("godfather")
    app.print_movies(rows, ("name", "year", "rating"))
    print(f"Проверка: в каждом названии есть подстрока -> "
          f"{all('godfather' in row['name'].lower() for row in rows)}")

    section("2. ДЗ-2: топ-10 фильмов после 2015 года по рейтингу")
    top10 = app.top_movies_after_2015()
    app.print_movies(top10, ("name", "year", "rating", "votes"))
    print(f"Проверка: строк == 10                       -> {len(top10) == 10}")
    print(f"Проверка: все годы > 2015                   -> "
          f"{all(row['year'] > 2015 for row in top10)}")
    ratings = [row["rating"] for row in top10]
    print(f"Проверка: рейтинг по убыванию               -> {ratings == sorted(ratings, reverse=True)}")

    section("3. ДЗ-3: сравнение = и LIKE (слово 'Matrix')")
    comparison = app.compare_equals_vs_like("Matrix")
    print(f"name = 'Matrix'                -> {comparison['equals']} строк")
    print(f"name LIKE 'Matrix'             -> {comparison['like_no_wildcards']} строк")
    print(f"name LIKE '%Matrix%'           -> {comparison['like_substring']} строк")
    print(f"name = '%Matrix%'              -> {comparison['equals_with_percent']} строк")
    print("Примеры из LIKE '%Matrix%':")
    app.print_movies(comparison["sample"], ("name", "year"))

    section("4. ДЗ-4: удаление фильмов старше 2005 года + VACUUM")
    result = app.delete_movies_older_than_2005_and_vacuum()
    print(f"Было фильмов:            {result['count_before']}")
    print(f"Удалено (year < 2005):   {result['deleted']}")
    print(f"Осталось фильмов:        {result['count_after']}")
    print(f"Размер файла до VACUUM:  {result['file_size_before']} байт")
    print(f"Размер файла после:      {result['file_size_after']} байт "
          f"(освобождено {result['file_size_before'] - result['file_size_after']})")
    print(f"Страниц:                 {result['pages_after']['page_count']} x "
          f"{result['pages_after']['page_size']} байт = {result['pages_after']['bytes']} байт")
    print(f"integrity_check:         {result['integrity']}")

    section("5. Контрольные проверки после всех изменений")
    with manager:
        remaining = manager.count_records(TABLE_NAME)
        old_left = manager.count_records(TABLE_NAME, "year < ?", (2005,))
        integrity = manager.integrity_check()
        stats = manager.page_stats()
    print(f"Фильмов в базе:                 {remaining}")
    print(f"Фильмов старше 2005 года:       {old_left}")
    print(f"integrity_check:                {integrity}")
    print(f"Размер по страницам:            {stats['bytes']} байт "
          f"({stats['page_count']} x {stats['page_size']})")
    print(f"Размер файла на диске:          {manager.db_size_bytes()} байт")
    print("\nПроверки завершены.")


def main() -> None:
    """Разбирает аргументы и запускает проверки."""
    parser = argparse.ArgumentParser(description="Проверки по ДЗ VPc05")
    parser.add_argument("--db", default="base.db", help="путь к файлу базы")
    parser.add_argument("--out", default=None, help="файл для сохранения отчёта (UTF-8)")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.out:
        with open(args.out, "w", encoding="utf-8") as report, \
                contextlib.redirect_stdout(Tee(sys.stdout, report)):
            run_checks(args.db)
        print(f"\nОтчёт сохранён: {args.out}")
    else:
        run_checks(args.db)


if __name__ == "__main__":
    main()
