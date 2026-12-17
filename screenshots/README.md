# Скриншоты (если сдаёте отчёт вместо/вместе с .db)

Формат сдачи по заданию — **база `.db`**, поэтому скриншоты не обязательны.
Если преподаватель попросит отчёт, снять в DBeaver (SQLite-соединение с `base.db`)
следующие кадры и положить их сюда:

| Файл | Что должно быть на кадре |
|---|---|
| `01_menu.png` | консоль с меню `main.py` (пункты 1–9) |
| `02_search_by_word.png` | пункт 6: `Search 'Godfather'` → 2 строки |
| `03_top10_after_2015.png` | пункт 7 / `sql/top10_after_2015.sql`: 10 строк, `year > 2015` |
| `04_equals_vs_like.png` | `sql/equals_vs_like.sql`: `= 'Matrix'` → 0, `LIKE '%Matrix%'` → 1 |
| `05_delete_before_after.png` | `COUNT(*)` до и после `DELETE ... WHERE year < 2005` (250 → 64) |
| `06_vacuum.png` | `PRAGMA page_count` / размер файла до и после `VACUUM` (73 728 → 36 864 байт) |

Готовые текстовые доказательства уже лежат в `docs/console_output.txt` и `docs/menu_demo.txt`.
