"""Мой скрипт импорта CSV с топ-250 фильмов IMDb в базу SQLite.

Читает файл ``data/imdb_top_250.csv`` и наполняет таблицу ``imdb_movies``
через модуль :mod:`database` (класс ``DatabaseManager``), то есть без
«сырых» запросов в этом файле.

Запуск::

    python import_csv.py
    python import_csv.py --db base.db --csv data/imdb_top_250.csv --force
"""

from __future__ import annotations

import argparse
import csv
import logging

import database

TABLE_NAME = "imdb_movies"

SCHEMA_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT    NOT NULL,
    year      INTEGER NOT NULL,
    genre     TEXT,
    duration  TEXT,
    country   TEXT,
    director  TEXT,
    rating    REAL,
    votes     INTEGER,
    link      TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS idx_imdb_movies_year   ON {TABLE_NAME}(year);
CREATE INDEX IF NOT EXISTS idx_imdb_movies_rating ON {TABLE_NAME}(rating);
"""

COLUMN_MAP = {
    "Title": "name",
    "Year": "year",
    "Genre": "genre",
    "Duration": "duration",
    "Origin": "country",
    "Director": "director",
    "IMDB rating": "rating",
    "Rating count": "votes",
    "IMDB link": "link",
}


def clean(value: str) -> str:
    """Убирает лишние пробелы и неразрывные пробелы из значения CSV."""
    return (value or "").replace("\xa0", " ").strip()


def read_csv_rows(csv_path: str) -> list[dict]:
    """Читает CSV и приводит строки к структуре таблицы ``imdb_movies``."""
    rows: list[dict] = []
    with open(csv_path, encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for raw in reader:
            title = clean(raw.get("Title", ""))
            if not title:
                continue
            rows.append(
                {
                    "name": title,
                    "year": int(clean(raw.get("Year", "0")) or 0),
                    "genre": clean(raw.get("Genre", "")),
                    "duration": clean(raw.get("Duration", "")),
                    "country": clean(raw.get("Origin", "")),
                    "director": clean(raw.get("Director", "")),
                    "rating": float(clean(raw.get("IMDB rating", "0")) or 0),
                    "votes": int(clean(raw.get("Rating count", "0")).replace(",", "") or 0),
                    "link": clean(raw.get("IMDB link", "")) or None,
                }
            )
    return rows


def import_csv(db_path: str, csv_path: str, force: bool = False) -> int:
    """Создаёт таблицу (если нужно) и вставляет в неё все строки CSV.

    :param db_path: путь к файлу базы.
    :param csv_path: путь к CSV с фильмами.
    :param force: если ``True``, таблица пересоздаётся с нуля.
    :return: количество вставленных строк.
    """
    rows = read_csv_rows(csv_path)
    logging.info("Прочитано строк из CSV: %d", len(rows))

    manager = database.DatabaseManager(db_path)
    if force:
        with manager:
            manager.execute(f"DROP TABLE IF EXISTS {TABLE_NAME}")
        logging.info("Старая таблица %s удалена (--force)", TABLE_NAME)

    with manager:
        manager.execute_script(SCHEMA_SQL)
        inserted = manager.insert_many(TABLE_NAME, rows)
        total = manager.count_records(TABLE_NAME)

    logging.info("В таблице %s теперь %d записей", TABLE_NAME, total)
    return inserted


def main() -> None:
    """Точка входа: разбирает аргументы и запускает импорт."""
    parser = argparse.ArgumentParser(description="Импорт IMDb Top-250 в SQLite")
    parser.add_argument("--db", default="base.db", help="путь к файлу базы")
    parser.add_argument(
        "--csv", default="data/imdb_top_250.csv", help="путь к CSV с фильмами"
    )
    parser.add_argument(
        "--force", action="store_true", help="пересоздать таблицу перед импортом"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S",
    )

    inserted = import_csv(args.db, args.csv, force=args.force)
    print(f"Импорт завершён: вставлено {inserted} фильмов в {args.db}")


if __name__ == "__main__":
    main()
