---
name: pw-docs-llm
description: >-
  Архитектура компилятора tools/docs-llm/, настройка topics.json, excluded.json
  и split_sections, отладка ошибок валидаторов (topic_size, unresolved_anchors,
  Uncovered file), запуск тестов и проверка опубликованного bundle.txt.
  Использовать при работе с tools/docs-llm/, диагностике падений docs-llm build
  или добавлении новых тем для встроенного AI-ассистента PrintWizard.
---

# Работа с генератором `/docs-llm`

`tools/docs-llm/` — детерминированный трёхпроходный компилятор на Python (stdlib, 3.9+), превращающий `src/content/docs/` в артефакты `docs-llm/` для встроенного AI-ассистента PrintWizard в 1С.

> **Не правьте файлы в `docs-llm/` руками** — они перезаписываются при сборке. После merge в `master` workflow `.github/workflows/docs-llm-build.yml` пересобирает `docs-llm/` и автоматически мержит бот-PR `bot/docs-llm-auto-update`.

## Архитектура компилятора (`tools/docs-llm/builder.py`)

1. **Проход 1 (`build_topics`)**:
   - Для каждого `.md` применяет шаги `transform/` строго по порядку: `frontmatter` → `toc` → `callouts` → `images` → `links.inline_references`.
   - Разбивает тело по заголовкам H2 и создаёт один **topic** на каждую H2-секцию.
   - Секция, перечисленная в `split_sections` файла, дополнительно делится: подразделы (H3, у H3 — H4) становятся отдельными темами, а у исходной темы остаются вводная часть и перечень подтем.
   - Строит `anchor_index` вида `(файл, якорь) → topic_key` (включая якоря H3–H6 и запись `None` для первого topic'а файла).
2. **Проход 2 (`resolve_links`)**:
   - Переписывает внутренние ссылки в `(см. topic: <key>)` через `anchor_index` и извлекает `see_also`.
3. **Проход 3 (`write_outputs`)**:
   - Записывает `topics/{key}.md` (полное тело, удобно для review в PR — на сайт не публикуется).
   - Записывает рантайм-артефакты: `bundle.txt` (склеенные тела с маркерами `### TOPIC: <key> ###`), `index.json` (`key → {file, anchor, summary, see_also}`), `listing.txt` (плоский индекс для `PW_GetDocs("список")`).
   - `remove_orphan_topics` удаляет устаревшие `topics/*.md`.

## Ключевые инварианты и типовые ошибки

- **Классификация всех файлов (`Uncovered file`)**:
  - [tools/docs-llm/config.py](../../../tools/docs-llm/config.py) читает [topics.json](../../../tools/docs-llm/topics.json) (индексируемые файлы: `prefix`, `explicit_topics`, `exclude_h2`, `split_sections`) и [excluded.json](../../../tools/docs-llm/excluded.json) (пути, префиксы директорий, `fnmatch`-globs).
  - Файл, отсутствующий в обоих списках, валит сборку. Если файл указан в обоих — побеждает `topics.json`.
- **Лимит размера темы (`topic_size`, `TOPIC_CAP = 6000` символов)**:
  - В рантайме 1С `PW_GetDocs` обрезает тему на 6000 символов (хотя `bundle.txt` и `topics/*.md` хранят полный текст).
  - Лечите ошибку не урезанием документации, а делением длинного раздела через `split_sections` в `topics.json`.
- **Битые якоря (`unresolved_anchors`)**:
  - Слаг якоря обязан совпадать со слагом Starlight (`github-slugger`): подряд идущие дефисы значимы.
  - Ссылка на несуществующий якорь валит сборку — проверьте точный текст целевого заголовка.
- **Формат ключей (`TOPIC_KEY_RE`)**:
  - Иерархические ключи с точкой-разделителем: lower-case префикс + хвост в PascalCase из H2 (`heading_to_topic_name`), например `макрос.ПередИнициализацией`, `api.схема.Загрузить`. Кириллица ожидаема.
- **Сравнение в `--check`**:
  - Строки `pw_public_commit_sha` и `build_timestamp` в шапке `bundle.txt` недетерминированы и исключаются из сравнения синхронности.

## Команды

```bash
python3 tools/docs-llm/build.py --output /tmp/pw-docs-llm-check           # безопасная проверка сборки без правки docs-llm/
python3 tools/docs-llm/build.py --check                                   # проверить синхронность docs-llm/ с src/content/docs/
python3 tools/docs-llm/build.py                                           # полная пересборка docs-llm/ (только если нужно намеренно)
python3 -m unittest discover -s tools/docs-llm/tests -t tools/docs-llm    # все unit-тесты
python3 -m unittest discover -s tools/docs-llm/tests -t tools/docs-llm -p test_build.py  # один модуль тестов
```

После проверки во временном каталоге обязательно удалите `/tmp/pw-docs-llm-check`.

## Проверка выкладки на printwizard.ru

`bundle.txt` копируется в `public/docs-llm/` хуком `prebuild` ([scripts/copy-docs-llm.mjs](../../../scripts/copy-docs-llm.mjs)) и деплоится вместе с сайтом. Базы 1С получают обновление при нажатии команды «Обновить документацию». Проверить актуальность на сайте можно по шапке файла:

```bash
curl -s https://printwizard.ru/docs-llm/bundle.txt | head -4
```
