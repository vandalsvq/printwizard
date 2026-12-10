# GEMINI.md

Дополнение к [`AGENTS.md`](AGENTS.md) со спецификой работы в Antigravity. Antigravity загружает оба файла, поэтому правила репозитория из `AGENTS.md` здесь не дублируются.

## Песочница и запуск команд

- **Сборка сайта в песочнице:** запускайте `ASTRO_TELEMETRY_DISABLED=1 npm run build` — без этого флага `@astrojs/telemetry` пытается писать конфиг в домашний каталог пользователя и падает с `EPERM`.
- **Проверка `docs-llm` без правок в рабочем дереве:** собирайте во временный каталог и удаляйте его сразу после проверки:
  ```bash
  python3 tools/docs-llm/build.py --output /tmp/pw-docs-llm-check
  rm -rf /tmp/pw-docs-llm-check
  ```
- **Unit-тесты `docs-llm`:** запускайте одной командой без `cd &&`, чтобы сохранялось автоодобрение по префиксу:
  ```bash
  python3 -m unittest discover -s tools/docs-llm/tests -t tools/docs-llm
  ```
- **`BypassSandbox: true`:** используйте только для команд, которым реально нужен доступ к записи `.git/` или сети (`git fetch`, `git checkout`, `git commit`, `git push`, `gh`). Сборку Astro, тесты и проверки `docs-llm` держите в песочнице.

## Скиллы и субагенты

- Перед правкой статей, меню или истории версий читайте скилл [`.agents/skills/pw-docs-edit/SKILL.md`](.agents/skills/pw-docs-edit/SKILL.md).
- При работе с компилятором `tools/docs-llm/`, ошибках валидаторов (`topic_size`, `unresolved_anchors`, `Uncovered file`) или проверке `bundle.txt` читайте [`.agents/skills/pw-docs-llm/SKILL.md`](.agents/skills/pw-docs-llm/SKILL.md).
- Визуальную проверку локального превью (`npm run dev` на `localhost:4321`) делегируйте субагенту `browser`, а не проверяйте через `curl`.
- Пересъёмку и обновление скриншотов форм 1С для `public/img/` делегируйте субагенту `pw_doc_shots` (если подключён в среде).

## Поддержка файлов правил

- Лимит Antigravity — 24 000 байт на один файл правил. Держите `AGENTS.md` и `GEMINI.md` компактными; пошаговые процедуры и длинные справочники выносите в `.agents/skills/`.
- Не дублируйте правила между `AGENTS.md` и `GEMINI.md`: общие правила репозитория правятся только в `AGENTS.md`.
