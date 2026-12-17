"""Мой текстовый интерфейс (CLI) для управления базой фильмов IMDb.

Пункты 1–5 повторяют меню из урока VPc05, пункты 6–9 — домашнее задание:

* 6 — поиск фильма по слову в названии (``LIKE``);
* 7 — топ-10 фильмов после 2015 года по рейтингу;
* 8 — сравнение работы ``=`` и ``LIKE`` в запросах;
* 9 — удаление фильмов старше 2005 года и оптимизация базы ``VACUUM``.

Запуск::

    python main.py                 # база base.db по умолчанию
    python main.py --db base.db
"""

from __future__ import annotations

import argparse
import logging

import database

TABLE_NAME = "imdb_movies"

# Константы задания
YEAR_BEFORE_2005 = 2005   # «старше 2005 года» = year < 2005
YEAR_AFTER_2015 = 2015    # «после 2015 года»  = year > 2015
TOP_LIMIT = 10

DB_PATH = "base.db"
logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Вспомогательные функции вывода
# ----------------------------------------------------------------------
def get_manager() -> database.DatabaseManager:
    """Возвращает менеджер базы, привязанный к текущему пути ``DB_PATH``."""
    return database.DatabaseManager(DB_PATH)


def print_movies(rows: list[dict], columns: tuple[str, ...] = ("name", "year", "rating")) -> None:
    """Печатает строки таблицы компактным списком (без «сырых» словарей)."""
    if not rows:
        print("  (ничего не найдено)")
        return
    for index, row in enumerate(rows, 1):
        parts = [f"{column}={row.get(column)}" for column in columns]
        print(f"  {index:>2}. " + " | ".join(parts))
    print(f"  Всего строк: {len(rows)}")


# ----------------------------------------------------------------------
# 1. Поиск фильмов по жанру (из урока)
# ----------------------------------------------------------------------
def search_movies_by_genre(genre: str) -> list[dict]:
    """Ищет фильмы, в жанре которых встречается указанное слово."""
    manager = get_manager()
    with manager:
        return manager.select_records(
            table_name=TABLE_NAME,
            columns="id, name, year, genre, rating",
            where_clause="genre LIKE ?",
            params=(f"%{genre}%",),
            order_by="rating DESC",
        )


# ----------------------------------------------------------------------
# 2. Удаление фильмов старше указанного года (из урока)
# ----------------------------------------------------------------------
def delete_movies_older_than_year(year: int) -> int:
    """Удаляет фильмы, выпущенные раньше указанного года."""
    manager = get_manager()
    with manager:
        return manager.delete_records(
            table_name=TABLE_NAME,
            where_clause="year < ?",
            params=(year,),
        )


# ----------------------------------------------------------------------
# 3. Добавление фильма (из урока)
# ----------------------------------------------------------------------
def add_movie(movie: dict) -> int:
    """Добавляет один фильм в базу и возвращает его rowid."""
    manager = get_manager()
    with manager:
        return manager.insert_record(TABLE_NAME, movie)


def ask_movie_from_input() -> dict:
    """Опрашивает пользователя через ``input()`` и собирает словарь фильма."""
    print("\nВведите данные нового фильма:")
    return {
        "name": input("  Название фильма: ").strip(),
        "year": int(input("  Год выпуска: ").strip() or 0),
        "genre": input("  Жанр: ").strip(),
        "country": input("  Страна: ").strip(),
        "director": input("  Режиссёр: ").strip(),
        "rating": float(input("  Рейтинг: ").strip() or 0),
        "votes": int(input("  Количество голосов: ").strip() or 0),
        "link": input("  Ссылка: ").strip() or None,
    }


# ----------------------------------------------------------------------
# 4. Количество фильмов в базе (из урока)
# ----------------------------------------------------------------------
def count_movies() -> int:
    """Возвращает общее количество фильмов в базе."""
    manager = get_manager()
    with manager:
        return manager.count_records(TABLE_NAME)


# ----------------------------------------------------------------------
# 5. Топ-5 фильмов по рейтингу (из урока)
# ----------------------------------------------------------------------
def top_movies_by_rating(limit: int = 5) -> list[dict]:
    """Возвращает ``limit`` самых рейтинговых фильмов базы."""
    manager = get_manager()
    with manager:
        return manager.select_records(
            table_name=TABLE_NAME,
            columns="name, year, rating, votes",
            order_by="rating DESC, votes DESC",
            limit=limit,
        )


# ----------------------------------------------------------------------
# 6. ДОМАШНЕЕ ЗАДАНИЕ: поиск фильма по слову в названии
# ----------------------------------------------------------------------
def search_movies_by_title_word(word: str) -> list[dict]:
    """Ищет фильмы, в названии которых встречается указанное слово.

    Используется ``LIKE`` с шаблоном ``%слово%``: подстрока ищется в любом
    месте названия, регистр для латиницы в SQLite не важен.
    """
    manager = get_manager()
    with manager:
        return manager.select_records(
            table_name=TABLE_NAME,
            columns="id, name, year, genre, rating",
            where_clause="name LIKE ?",
            params=(f"%{word}%",),
            order_by="rating DESC",
        )


# ----------------------------------------------------------------------
# 7. ДОМАШНЕЕ ЗАДАНИЕ: топ-10 фильмов после 2015 года по рейтингу
# ----------------------------------------------------------------------
def top_movies_after_2015(limit: int = TOP_LIMIT) -> list[dict]:
    """Возвращает топ фильмов с годом выпуска позже 2015, по убыванию рейтинга."""
    manager = get_manager()
    with manager:
        return manager.select_records(
            table_name=TABLE_NAME,
            columns="name, year, rating, votes",
            where_clause="year > ?",
            params=(YEAR_AFTER_2015,),
            order_by="rating DESC, votes DESC",
            limit=limit,
        )


# ----------------------------------------------------------------------
# 8. ДОМАШНЕЕ ЗАДАНИЕ: сравнение `=` и `LIKE`
# ----------------------------------------------------------------------
def compare_equals_vs_like(word: str) -> dict:
    """Сравнивает поведение операторов ``=`` и ``LIKE`` на одном и том же слове.

    Возвращает словарь с количествами найденных строк для четырёх вариантов
    запросов и пример названий для наглядности.
    """
    manager = get_manager()
    with manager:
        exact = manager.execute(
            f"SELECT COUNT(*) AS cnt FROM {TABLE_NAME} WHERE name = ?", (word,)
        ).fetchone()["cnt"]
        like_no_wildcards = manager.execute(
            f"SELECT COUNT(*) AS cnt FROM {TABLE_NAME} WHERE name LIKE ?", (word,)
        ).fetchone()["cnt"]
        like_substring = manager.execute(
            f"SELECT COUNT(*) AS cnt FROM {TABLE_NAME} WHERE name LIKE ?",
            (f"%{word}%",),
        ).fetchone()["cnt"]
        percent_literal = manager.execute(
            f"SELECT COUNT(*) AS cnt FROM {TABLE_NAME} WHERE name = ?",
            (f"%{word}%",),
        ).fetchone()["cnt"]
        sample = manager.select_records(
            table_name=TABLE_NAME,
            columns="name, year",
            where_clause="name LIKE ?",
            params=(f"%{word}%",),
            order_by="year DESC",
            limit=5,
        )

    return {
        "word": word,
        "equals": exact,
        "like_no_wildcards": like_no_wildcards,
        "like_substring": like_substring,
        "equals_with_percent": percent_literal,
        "sample": sample,
    }


# ----------------------------------------------------------------------
# 9. ДОМАШНЕЕ ЗАДАНИЕ: удаление старше 2005 года + VACUUM
# ----------------------------------------------------------------------
def delete_movies_older_than_2005_and_vacuum(year: int = YEAR_BEFORE_2005) -> dict:
    """Удаляет фильмы старше указанного года и сжимает файл базы (``VACUUM``).

    ``VACUUM`` вызывается строго **после** выхода из блока ``with`` —
    внутри транзакции SQLite такую команду не выполняет.
    """
    manager = get_manager()
    with manager:
        count_before = manager.count_records(TABLE_NAME)
        deleted = manager.delete_records(
            table_name=TABLE_NAME,
            where_clause="year < ?",
            params=(year,),
        )
        count_after = manager.count_records(TABLE_NAME)

    sizes = manager.vacuum()

    with manager:
        pages_after = manager.page_stats()
        integrity = manager.integrity_check()

    return {
        "year_limit": year,
        "count_before": count_before,
        "deleted": deleted,
        "count_after": count_after,
        "file_size_before": sizes["before"],
        "file_size_after": sizes["after"],
        "pages_after": pages_after,
        "integrity": integrity,
    }


# ----------------------------------------------------------------------
# Меню и обработчики пунктов
# ----------------------------------------------------------------------
def show_menu() -> None:
    """Печатает меню в консоль."""
    print(
        """
=============== МЕНЕДЖЕР БАЗЫ ФИЛЬМОВ ===============
 1. Поиск фильмов по жанру
 2. Удалить фильмы старше года
 3. Добавить новый фильм
 4. Показать количество фильмов в базе
 5. Топ-5 фильмов по рейтингу
-----------------------------------------------------
 6. ДЗ: поиск фильма по слову в названии
 7. ДЗ: топ-10 фильмов после 2015 года по рейтингу
 8. ДЗ: сравнить работу = и LIKE
 9. ДЗ: удалить фильмы старше 2005 года + VACUUM
-----------------------------------------------------
 0. Выход
====================================================="""
    )


def handle_search_by_genre() -> None:
    """Пункт 1: поиск фильмов по жанру."""
    genre = input("  Жанр (например Thriller): ").strip()
    if not genre:
        print("  Жанр не введён — отмена.")
        return
    print_movies(search_movies_by_genre(genre), ("name", "year", "genre", "rating"))


def handle_delete_older() -> None:
    """Пункт 2: удаление фильмов старше указанного года."""
    raw = input("  Удалить фильмы старше года (например 2010): ").strip()
    if not raw.isdigit():
        print("  Нужен год числом — отмена.")
        return
    deleted = delete_movies_older_than_year(int(raw))
    print(f"  Удалено записей: {deleted}. Осталось: {count_movies()}")


def handle_add_movie() -> None:
    """Пункт 3: добавление фильма через опрос input()."""
    try:
        movie = ask_movie_from_input()
    except ValueError:
        print("  Год, рейтинг и голоса должны быть числами — отмена.")
        return
    if not movie["name"]:
        print("  Название пустое — отмена.")
        return
    rowid = add_movie(movie)
    print(f"  Фильм добавлен, rowid={rowid}. Всего фильмов: {count_movies()}")


def handle_count() -> None:
    """Пункт 4: количество фильмов в базе."""
    print(f"  В базе {count_movies()} фильмов.")


def handle_top5() -> None:
    """Пункт 5: топ-5 фильмов по рейтингу."""
    print_movies(top_movies_by_rating(5), ("name", "year", "rating", "votes"))


def handle_search_by_word() -> None:
    """Пункт 6 (ДЗ): поиск фильма по слову в названии."""
    word = input("  Слово в названии (например Godfather): ").strip()
    if not word:
        print("  Слово не введено — отмена.")
        return
    rows = search_movies_by_title_word(word)
    print(f"  Найдено по слову «{word}»: {len(rows)}")
    print_movies(rows, ("name", "year", "rating"))


def handle_top10_after_2015() -> None:
    """Пункт 7 (ДЗ): топ-10 фильмов после 2015 года по рейтингу."""
    rows = top_movies_after_2015()
    print(f"  Топ-{TOP_LIMIT} фильмов после {YEAR_AFTER_2015} года:")
    print_movies(rows, ("name", "year", "rating", "votes"))


def handle_compare_equals_like() -> None:
    """Пункт 8 (ДЗ): сравнение операторов = и LIKE."""
    word = input("  Слово для сравнения (например Matrix): ").strip()
    if not word:
        print("  Слово не введено — отмена.")
        return
    result = compare_equals_vs_like(word)
    print(f"\n  Слово: «{word}»")
    print(f"  name = '{word}'                -> {result['equals']} строк (полное совпадение)")
    print(f"  name LIKE '{word}'             -> {result['like_no_wildcards']} строк (шаблон без %)")
    print(f"  name LIKE '%{word}%'           -> {result['like_substring']} строк (подстрока)")
    print(f"  name = '%{word}%'              -> {result['equals_with_percent']} строк ('=' не понимает %)")
    print("  Примеры найденных названий:")
    print_movies(result["sample"], ("name", "year"))


def handle_delete_2005_vacuum() -> None:
    """Пункт 9 (ДЗ): удаление фильмов старше 2005 года и VACUUM."""
    confirm = input(
        f"  Удалить фильмы старше {YEAR_BEFORE_2005} года и сжать базу? [y/N]: "
    ).strip().lower()
    if confirm not in ("y", "н", "yes", "да"):
        print("  Отмена.")
        return
    result = delete_movies_older_than_2005_and_vacuum()
    print(f"  Было фильмов:                      {result['count_before']}")
    print(f"  Удалено (year < {result['year_limit']}):            {result['deleted']}")
    print(f"  Осталось фильмов:                  {result['count_after']}")
    print(f"  Размер файла до VACUUM:            {result['file_size_before']} байт")
    print(f"  Размер файла после VACUUM:         {result['file_size_after']} байт")
    print(
        "  Страниц после VACUUM:              "
        f"{result['pages_after']['page_count']} x {result['pages_after']['page_size']} байт"
    )
    print(f"  integrity_check:                   {result['integrity']}")


MENU_HANDLERS = {
    "1": handle_search_by_genre,
    "2": handle_delete_older,
    "3": handle_add_movie,
    "4": handle_count,
    "5": handle_top5,
    "6": handle_search_by_word,
    "7": handle_top10_after_2015,
    "8": handle_compare_equals_like,
    "9": handle_delete_2005_vacuum,
}


def run_menu() -> None:
    """Запускает интерактивный цикл меню до выбора «0»."""
    while True:
        show_menu()
        choice = input("Выберите действие: ").strip()
        if choice == "0":
            print("Выход. До встречи!")
            return
        handler = MENU_HANDLERS.get(choice)
        if handler is None:
            print("Нет такого пункта — попробуйте снова.")
            continue
        try:
            handler()
        except Exception as error:  # noqa: BLE001 — CLI не должен падать
            logger.exception("Ошибка при выполнении пункта %s: %s", choice, error)
            print(f"  Ошибка: {error}")


def main() -> None:
    """Разбирает аргументы командной строки и запускает меню."""
    global DB_PATH
    parser = argparse.ArgumentParser(description="CLI-менеджер базы фильмов IMDb")
    parser.add_argument(
        "--db", default="base.db", help="путь к файлу базы (по умолчанию base.db)"
    )
    args = parser.parse_args()
    DB_PATH = args.db

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("database").setLevel(logging.INFO)

    manager = get_manager()
    manager.connect()
    table_ready = manager.table_exists(TABLE_NAME)
    manager.close()

    if not table_ready:
        print(
            f"В базе {DB_PATH} нет таблицы {TABLE_NAME}.\n"
            "Сначала создаю базу командой: python import_csv.py"
        )
        return

    run_menu()


if __name__ == "__main__":
    main()



