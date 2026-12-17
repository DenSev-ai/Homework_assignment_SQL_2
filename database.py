"""Модуль для работы с базой данных SQLite3, который я написал для домашнего задания.

Содержит класс :class:`DatabaseManager` — обёртку над стандартным модулем
``sqlite3``. Класс умеет:

* подключаться к файлу базы и корректно закрывать соединение;
* работать через контекстный менеджер (``with db:``): транзакция открывается
  автоматически, при ошибке выполняется ``rollback``, при успехе — ``commit``;
* читать, вставлять, обновлять и удалять записи;
* выполнять служебные операции: ``VACUUM``, ``PRAGMA integrity_check``,
  подсчёт размера файла базы.

Пример использования::

    db = DatabaseManager("base.db")
    with db:
        rows = db.select_records(
            table_name="imdb_movies",
            where_clause="year > ?",
            params=(2015,),
            order_by="rating DESC",
            limit=10,
        )

Важно: ``VACUUM`` в SQLite нельзя выполнять внутри транзакции, поэтому метод
:meth:`DatabaseManager.vacuum` вызывается **после** выхода из блока ``with``.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
from typing import Any, Iterable, Sequence

logger = logging.getLogger(__name__)

# Простые имена (таблицы, столбцы) — только латиница, цифры и подчёркивание.
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _check_ident(value: str, kind: str) -> str:
    """Проверяет, что имя таблицы/столбца безопасно для подстановки в SQL."""
    if not _IDENT_RE.match(value):
        raise ValueError(f"Недопустимое имя {kind}: {value!r}")
    return value


class DatabaseManager:
    """Менеджер подключения и типовых операций с базой SQLite."""

    def __init__(self, db_path: str = "base.db") -> None:
        """Запоминает путь к файлу базы и создаёт пустые поля соединения.

        :param db_path: путь к файлу SQLite. Файл создаётся при подключении,
            если его ещё нет.
        """
        self.db_path = db_path
        self.connection: sqlite3.Connection | None = None
        self.cursor: sqlite3.Cursor | None = None
        self._in_transaction = False

    # ------------------------------------------------------------------
    # Контекстный менеджер и управление соединением
    # ------------------------------------------------------------------
    def __enter__(self) -> "DatabaseManager":
        """Открывает соединение и начинает транзакцию."""
        self.connect()
        self.begin()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        """Завершает транзакцию и закрывает соединение.

        Если внутри блока ``with`` возникло исключение — выполняется
        ``rollback``, иначе ``commit``.
        """
        try:
            if exc_type is None:
                self.commit()
            else:
                logger.error("Ошибка внутри блока with, откат транзакции: %s", exc_value)
                self.rollback()
        finally:
            self.close()
        return False

    def connect(self) -> "DatabaseManager":
        """Открывает соединение с базой (повторный вызов безопасен)."""
        if self.connection is not None:
            return self
        self.connection = sqlite3.connect(self.db_path, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.cursor = self.connection.cursor()
        logger.info("Подключение к базе открыто: %s", self.db_path)
        return self

    def close(self) -> None:
        """Закрывает курсор и соединение, если они были открыты."""
        if self.connection is None:
            return
        try:
            if self.cursor is not None:
                self.cursor.close()
        except sqlite3.ProgrammingError:  # курсор уже закрыт
            pass
        finally:
            self.connection.close()
            self.connection = None
            self.cursor = None
            self._in_transaction = False
            logger.info("Соединение с базой закрыто")

    def begin(self) -> None:
        """Явно открывает транзакцию (если она ещё не открыта)."""
        if self.connection is None:
            raise RuntimeError("Нет соединения: сначала вызовите connect()")
        if not self._in_transaction:
            self.connection.execute("BEGIN")
            self._in_transaction = True
            logger.debug("Транзакция открыта")

    def commit(self) -> None:
        """Фиксирует изменения текущей транзакции."""
        if self.connection is not None and self._in_transaction:
            self.connection.execute("COMMIT")
            self._in_transaction = False
            logger.info("Транзакция зафиксирована (commit)")

    def rollback(self) -> None:
        """Откатывает изменения текущей транзакции."""
        if self.connection is not None and self._in_transaction:
            self.connection.execute("ROLLBACK")
            self._in_transaction = False
            logger.warning("Транзакция откачена (rollback)")

    def _require_connection(self) -> None:
        """Бросает ошибку, если соединение не открыто."""
        if self.connection is None:
            raise RuntimeError("Нет соединения: используйте блок with или connect()")

    # ------------------------------------------------------------------
    # Низкоуровневые операции и метаданные
    # ------------------------------------------------------------------
    def execute(self, query: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        """Выполняет произвольный SQL-запрос с параметрами.

        :param query: SQL-запрос с плейсхолдерами ``?``.
        :param params: кортеж/список значений для подстановки.
        :return: курсор после выполнения запроса.
        """
        self._require_connection()
        logger.debug("SQL: %s | params=%s", query, tuple(params))
        return self.connection.execute(query, tuple(params))

    def execute_script(self, script: str) -> None:
        """Выполняет несколько SQL-инструкций подряд (DDL-скрипты и т. п.).

        ``executescript`` внутри sqlite3 неявно фиксирует активную транзакцию,
        поэтому если транзакция была открыта, она коммитится перед запуском
        скрипта и открывается заново после — так блок ``with`` остаётся
        согласованным.
        """
        self._require_connection()
        resume_transaction = self._in_transaction
        if resume_transaction:
            self.commit()
        self.connection.executescript(script)
        if resume_transaction:
            self.begin()
        logger.info("Выполнен SQL-скрипт (%d символов)", len(script))

    def table_exists(self, table_name: str) -> bool:
        """Проверяет, существует ли таблица в базе."""
        rows = self.select_records(
            table_name="sqlite_master",
            columns="name",
            where_clause="type = 'table' AND name = ?",
            params=(table_name,),
        )
        return bool(rows)

    def get_table_columns(self, table_name: str) -> list[str]:
        """Возвращает список столбцов таблицы в порядке объявления."""
        _check_ident(table_name, "таблицы")
        rows = self.execute(f"PRAGMA table_info({table_name})").fetchall()
        return [row["name"] for row in rows]

    def count_records(
        self,
        table_name: str,
        where_clause: str | None = None,
        params: Sequence[Any] = (),
    ) -> int:
        """Считает количество строк в таблице (можно с условием WHERE)."""
        _check_ident(table_name, "таблицы")
        query = f"SELECT COUNT(*) AS cnt FROM {table_name}"
        if where_clause:
            query += f" WHERE {where_clause}"
        row = self.execute(query, params).fetchone()
        return int(row["cnt"]) if row else 0

    # ------------------------------------------------------------------
    # Чтение
    # ------------------------------------------------------------------
    def select_records(
        self,
        table_name: str,
        columns: str = "*",
        where_clause: str | None = None,
        params: Sequence[Any] = (),
        order_by: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Возвращает строки таблицы в виде списка словарей.

        :param table_name: имя таблицы.
        :param columns: список столбцов через запятую или ``*``.
        :param where_clause: условие без слова WHERE, например ``"year > ?"``.
        :param params: значения для плейсхолдеров условия.
        :param order_by: сортировка без ORDER BY, например ``"rating DESC"``.
        :param limit: максимальное количество строк.
        :return: список словарей «столбец → значение».
        """
        _check_ident(table_name, "таблицы")
        query = f"SELECT {columns} FROM {table_name}"
        if where_clause:
            query += f" WHERE {where_clause}"
        if order_by:
            query += f" ORDER BY {order_by}"
        if limit is not None:
            query += " LIMIT ?"
            params = tuple(params) + (int(limit),)

        cursor = self.execute(query, params)
        rows = [dict(row) for row in cursor.fetchall()]
        logger.info("Прочитано записей из %s: %d", table_name, len(rows))
        return rows

    def select_one(
        self,
        table_name: str,
        columns: str = "*",
        where_clause: str | None = None,
        params: Sequence[Any] = (),
    ) -> dict[str, Any] | None:
        """Возвращает одну (первую) строку или ``None``."""
        rows = self.select_records(
            table_name=table_name,
            columns=columns,
            where_clause=where_clause,
            params=params,
            limit=1,
        )
        return rows[0] if rows else None

    def select_query(self, query: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        """Выполняет произвольный SELECT и возвращает строки словарями."""
        rows = [dict(row) for row in self.execute(query, params).fetchall()]
        logger.info("Выполнен SELECT, строк: %d", len(rows))
        return rows

    # ------------------------------------------------------------------
    # Запись
    # ------------------------------------------------------------------
    def insert_record(self, table_name: str, data: dict[str, Any]) -> int:
        """Вставляет одну строку и возвращает её ``rowid``."""
        _check_ident(table_name, "таблицы")
        if not data:
            raise ValueError("Словарь data не должен быть пустым")
        for column in data:
            _check_ident(column, "столбца")
        columns = ", ".join(data.keys())
        placeholders = ", ".join("?" for _ in data)
        query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
        cursor = self.execute(query, tuple(data.values()))
        logger.info("Вставлена запись в %s, rowid=%s", table_name, cursor.lastrowid)
        return int(cursor.lastrowid or 0)

    def insert_many(self, table_name: str, rows: Iterable[dict[str, Any]]) -> int:
        """Массово вставляет строки, возвращает количество вставленных."""
        _check_ident(table_name, "таблицы")
        rows = list(rows)
        if not rows:
            logger.warning("insert_many: пустой список строк, вставка пропущена")
            return 0
        columns = list(rows[0].keys())
        for column in columns:
            _check_ident(column, "столбца")
        placeholders = ", ".join("?" for _ in columns)
        query = (
            f"INSERT INTO {table_name} ({', '.join(columns)}) "
            f"VALUES ({placeholders})"
        )
        values = [tuple(row.get(column) for column in columns) for row in rows]
        self._require_connection()
        self.connection.executemany(query, values)
        logger.info("Вставлено записей в %s: %d", table_name, len(values))
        return len(values)

    def update_records(
        self,
        table_name: str,
        data: dict[str, Any],
        where_clause: str,
        params: Sequence[Any] = (),
    ) -> int:
        """Обновляет строки по условию, возвращает количество изменённых."""
        _check_ident(table_name, "таблицы")
        if not data:
            raise ValueError("Словарь data не должен быть пустым")
        if not where_clause:
            raise ValueError("UPDATE без WHERE запрещён: можно потерять все данные")
        for column in data:
            _check_ident(column, "столбца")
        assignments = ", ".join(f"{column} = ?" for column in data)
        query = f"UPDATE {table_name} SET {assignments} WHERE {where_clause}"
        cursor = self.execute(query, tuple(data.values()) + tuple(params))
        logger.info("Обновлено записей в %s: %d", table_name, cursor.rowcount)
        return cursor.rowcount

    def delete_records(
        self,
        table_name: str,
        where_clause: str | None = None,
        params: Sequence[Any] = (),
    ) -> int:
        """Удаляет строки по условию, возвращает количество удалённых.

        Если ``where_clause`` не передан, будет очищена вся таблица — об этом
        предупреждаем в логе, чтобы удаление не стало неожиданным.
        """
        _check_ident(table_name, "таблицы")
        query = f"DELETE FROM {table_name}"
        if where_clause:
            query += f" WHERE {where_clause}"
        else:
            logger.warning("DELETE без WHERE: очищается вся таблица %s", table_name)
        cursor = self.execute(query, params)
        logger.info("Удалено записей из %s: %d", table_name, cursor.rowcount)
        return cursor.rowcount

    # ------------------------------------------------------------------
    # Служебные операции
    # ------------------------------------------------------------------
    def db_size_bytes(self) -> int:
        """Возвращает размер файла базы в байтах (0, если файла ещё нет)."""
        return os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0

    def vacuum(self) -> dict[str, int]:
        """Сжимает файл базы командой ``VACUUM``.

        SQLite не позволяет выполнять ``VACUUM`` внутри транзакции, поэтому
        метод вызывают после выхода из блока ``with``. Если соединение уже
        открыто, используется оно (при условии, что транзакция закрыта),
        иначе открывается собственное соединение в режиме автокоммита.

        :return: словарь с размером файла до и после сжатия.
        """
        size_before = self.db_size_bytes()
        if self.connection is not None and self._in_transaction:
            raise RuntimeError(
                "VACUUM нельзя выполнять внутри транзакции — "
                "вызовите его после выхода из блока with"
            )

        own_connection = False
        connection = self.connection
        if connection is None:
            connection = sqlite3.connect(self.db_path, isolation_level=None)
            own_connection = True
        try:
            logger.info("VACUUM: сжатие базы %s", self.db_path)
            connection.execute("VACUUM")
        finally:
            if own_connection:
                connection.close()

        size_after = self.db_size_bytes()
        logger.info(
            "VACUUM завершён: %d -> %d байт (освобождено %d)",
            size_before,
            size_after,
            size_before - size_after,
        )
        return {"before": size_before, "after": size_after}

    def integrity_check(self) -> str:
        """Возвращает результат ``PRAGMA integrity_check`` (обычно ``ok``)."""
        row = self.execute("PRAGMA integrity_check").fetchone()
        result = row[0] if row else "unknown"
        logger.info("integrity_check: %s", result)
        return str(result)

    def page_stats(self) -> dict[str, int]:
        """Возвращает статистику страниц базы: количество и размер страницы."""
        page_count = int(self.execute("PRAGMA page_count").fetchone()[0])
        page_size = int(self.execute("PRAGMA page_size").fetchone()[0])
        return {
            "page_count": page_count,
            "page_size": page_size,
            "bytes": page_count * page_size,
        }


