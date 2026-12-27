# История изменений / Changelog

## [0.3.0](https://github.com/dimkvin/puskra/releases/tag/v0.3.0) — 2026-12-28 (МСК / UTC+3)

Первый выпуск на [PyPI](https://pypi.org/project/puskra/0.3.0/) · First release on PyPI.

Изменения с [0.2.0](https://github.com/dimkvin/puskra/commit/871f7f5).

### Новые возможности

- В панели появились праздничные темы `christmas` и `new-year` (F6) и необязательный тихий сигнал об успешной сборке или сверке опубликованных файлов (F1).

- `puskra run` готовит окружение и запускает модуль или скрипт. Аргументы после `--` получает приложение. При ошибке можно посмотреть traceback в отдельном терминале.
- `puskra deps` статически разбирает импорты проекта и сверяет их с зависимостями в `pyproject.toml` (включая extras и dependency-groups). Есть `--path`, `--map`, `--unused`, `--json` и настройка `[tool.puskra.deps]`. Идея подсказана py-encase.
- Новое имя проекта — **Puskra**. `puskra init my-app` создаёт новый проект.
- `puskra tui` открывает панель проекта с выбором темы и списком пакетов. Для панели и мастера публикации нужна дополнительная группа зависимостей `puskra[tui]`.
- В Git Sync можно сравнить изменения в двух локальных историях, выбрать диапазон и опробовать перенос во временном клоне. Новая ветка создаётся только после подтверждения.
- `puskra publish` показывает метаданные и содержимое архивов, запускает проверку Twine и пробную установку. По умолчанию выбран TestPyPI. Отправка требует явного подтверждения.

### Что изменилось при обновлении

- Для ранних версий из Git обнови команду и импорт на `puskra`, путь подмодуля на `tools/puskra`, настройки на `[tool.puskra]` (включая вложенные секции), префикс переменных окружения на `PUSKRA_`. Обнови `uv.lock` и окружение. Тему, звук и профили почты можно перенести в `~/.config/puskra/`. Сохранённые токены не переносятся.

- `upgrade` обновляет зависимости Python без проверки подмодулей и генерации Qt. Для подмодулей используй `sync`. Опция `--sync-only` устанавливает зависимости без принудительного обновления версий.
- `uv-path` показывает путь к uv. Для `upgrade` можно задать `--uv` и `--offline`. Заранее подготовь совместимый Python и кэш зависимостей.
- Сборки Windows с PySide6 включают `icuuc.dll`. Отладочные onefile-сборки также встраивают настроенные утилиты. На macOS для преобразования иконок используются системные `sips` и `iconutil`.

### English

- The dashboard adds `christmas` and `new-year` themes (F6) and an optional chime for successful builds and published file verification (F1).

- `puskra run` prepares the environment and runs a module or script. Arguments after `--` go to the application. A separate terminal can display tracebacks.
- `puskra deps` statically scans project imports and compares them with `pyproject.toml` dependencies (including extras and dependency groups). Supports `--path`, `--map`, `--unused`, `--json` and `[tool.puskra.deps]`. Inspired by py-encase.
- The project is now **Puskra**. `puskra init my-app` creates a starter project. For earlier Git installations, switch commands and imports to `puskra`, the submodule to `tools/puskra`, configuration sections to `[tool.puskra]` and environment variables to `PUSKRA_`. Refresh the lockfile and environment. Copy theme, sound and email profiles to `~/.config/puskra/` if needed. Saved tokens are not migrated.
- Install `puskra[tui]` to use the terminal dashboard, themes, package inventory and publishing wizard.
- Git Sync compares two local histories and previews a patch series in a temporary clone before creating a new branch on confirmation.
- `puskra publish` previews metadata and archive contents, checks distributions with Twine and tests installation. It defaults to TestPyPI and requires explicit confirmation to upload.
- `upgrade` now handles Python dependencies independently of Git submodules and Qt generation. Use `sync` for submodules and `upgrade --sync-only` to avoid requesting version upgrades. `uv-path` locates uv. `upgrade --uv` selects an executable; `--offline` requires compatible Python and cached dependencies.
- Windows PySide6 builds include `icuuc.dll`. Debug onefile builds also embed configured utilities. macOS icon conversion uses the system tools `sips` and `iconutil`.
