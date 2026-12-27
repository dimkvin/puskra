# Как встроить Puskra в проект

[English](configuration.en.md) · [README](../README.md) · [Полный пример TOML](../example_pyproject.toml) · [Настройки DiskStream](https://github.com/dimkvin/DiskStream/blob/main/pyproject.toml)

**[Только обязательное](#required) · [По условию](#conditional) · [Дополнительные настройки](#optional)**

● Обязательно для указанной задачи · ◆ Нужно при указанном условии · ○ Можно пропустить.

Начни с задачи. Для запуска одного скрипта хватит первого раздела.

| Хочу… | С чего начать |
|---|---|
| Запустить существующий `main.py` | [1. Минимальный проект](#script) |
| Дать коллегам одну команду для запуска после клонирования | [2. Подмодуль и uv](#team) |
| Собрать приложение из `src/` | [3. Пакет и сборка](#build) |
| Найти конкретный ключ, настроить Qt или установщик | [4. Справочник](#settings) |
| Выпускать несколько программ из одного репозитория | [5. Цели](#targets) |

Все команды выполняй из папки с `pyproject.toml`. От неё считаются относительные пути. В Windows вместо `python3` можно писать `py -3`. Запускай только доверенные проекты: установка зависимостей и сборка могут выполнять код.

<a id="script"></a>
## 1. У меня есть `main.py`

Установи отдельную команду через [uv](https://docs.astral.sh/uv/getting-started/installation/) из архива GitHub:

```bash
uv tool install --managed-python --python 3.13 "puskra @ https://github.com/dimkvin/puskra/archive/refs/heads/main.zip"
```

Если начинаешь с нуля, выполни `puskra init hello`, затем `cd hello` и `puskra run`. Команда `init` создаёт новую папку. **В существующем проекте пропусти `init`.**

Положи `pyproject.toml` рядом с `main.py`. Если файл уже есть, сохрани его содержимое и добавь только недостающие ключи. Каждую таблицу, например `[project]`, объявляй один раз.

**● Минимум для `main.py`** — при обычной структуре Puskra найдёт файл сама:

```toml
[project]
name = "hello"
version = "0.1.0"
```

<details>
<summary>○ Показать настройки Python, зависимостей и точки входа</summary>

Вместо короткого примера выше можно взять этот:

```toml
[project]
name = "hello"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[tool.uv]
package = false

[tool.puskra]
run = "main.py"
```

`package = false` подходит для скрипта: uv установит зависимости, а саму программу Puskra запустит из исходников. Если проект уже устанавливается как пакет, сохрани его `[build-system]` и пропусти этот блок `[tool.uv]`.

</details>

```bash
puskra run
```

При первом запуске появятся `.venv/` и `uv.lock`, затем ты увидишь вывод программы. Для `scripts/start.py` поменяй только `run`. Аргументы передавай после `--`, например `puskra run -- --help`.

<a id="team"></a>
## 2. Хочу закрепить версию Puskra для команды

Выбери **один** способ. В Git-репозитории проверь `git rev-parse --show-object-format`. Подмодуль и родительский проект должны использовать одинаковый формат объектов. У Puskra это `sha256`.

<a id="uv-team"></a>
### А. Зависимость для разработки через uv (любой проект, включая `sha1`)

Убедись, что в `[project]` указана совместимая версия Python, например `requires-python = ">=3.11"`. Добавь Puskra из архива конкретного коммита с поддержкой панели:

```bash
uv add --dev "puskra[tui] @ https://github.com/dimkvin/puskra/archive/6fb4a182c8f5e11730e9959eccd331e230df0423d3368c6121618daf6440efb5.zip"
uv run puskra run
```

Закоммить `pyproject.toml` и `uv.lock`. После клонирования достаточно второй команды. Для обновления замени идентификатор коммита в URL. В следующих разделах **пропусти `[tool.uv.workspace]`** для Puskra и замени `python3 -m tools.puskra` на `uv run puskra`. История Git остаётся прежней.

### Б. Подмодуль Git (только `sha256`)

Подмодуль хранит в твоём репозитории ссылку на конкретный коммит Puskra. Коллегам достаточно Git и Python 3.8+ для загрузчика. В окружении проекта Puskra нужен Python 3.11+. Отдельная установка команды из раздела 1 здесь необязательна.

**Один раз в своём Git-репозитории:**

```bash
git submodule add https://github.com/dimkvin/puskra.git tools/puskra
```

**◆ Для общего окружения приложения и подмодуля** добавь в `pyproject.toml` приложения:

```toml
[tool.uv.workspace]
members = ["tools/puskra"]
```

Если `members` уже есть, допиши путь в список, сохранив остальных участников. Так приложение и инструменты сборки получают общие `.venv` и `uv.lock`. Проверь, что `.venv/` и `output/` есть в `.gitignore`.

```bash
python3 -m tools.puskra upgrade --sync-only
python3 -m tools.puskra run
git add .gitmodules tools/puskra pyproject.toml uv.lock
```

Проверь `git diff --cached` и закоммить изменения вместе с правками `.gitignore`. `--sync-only` устанавливает зависимости по lock-файлу, дополняя его при необходимости. Обычный `upgrade` также запрашивает новые версии. Синхронизация включает все пакеты workspace и все extras; укажи зависимости в TOML, чтобы ручные установки в `.venv` не потерялись.

**После клонирования** коллега выполняет:

```bash
git submodule update --init --recursive
python3 -m tools.puskra run
```

Если использовали `git clone --recurse-submodules`, достаточно второй команды. В дальнейшем вместо `puskra …` в примерах можно писать `python3 -m tools.puskra …`.

<a id="build"></a>
## 3. У меня пакет в `src/`

Допустим, в проекте есть `src/hello_app/__init__.py`, `src/hello_app/__main__.py` и `resources/hello.ico`. В `__main__.py` для проверки хватит `print("Привет!")`. В `__init__.py` добавь строку `__version__ = "0.1.0"`: сборка обновляет её из `[project]`.

Ниже — **отдельный пример** для проекта с подмодулем из раздела 2. Существующий способ упаковки Python-пакета можно сохранить. Комментарии с метками можно скопировать вместе с кодом.

```toml
[project]
name = "hello-app"         # ● имя дистрибутива
version = "0.1.0"          # ● версия
requires-python = ">=3.11" # ○ ограничение версий Python

[tool.uv.workspace]
members = ["tools/puskra"] # ◆ общее окружение с подмодулем

[tool.puskra]
modname = "hello_app"      # ◆ отличается от project.name
src_path = "src"           # ● для build
run = "hello_app"          # ○ здесь модуль найдётся и без run
homename = "HelloApp"      # ● для build
icon = "resources/hello.ico" # ● для build

[tool.puskra.nuitka]       # ○ весь блок можно пропустить
windows_console_mode = "attach"
lto = "no"
```

Здесь `hello-app` — имя дистрибутива, `hello_app` — каталог импортируемого пакета, `HelloApp` — имя продукта в сборке. Команда `run` запускает `python -m hello_app`. Для сборки нужен сам каталог пакета с `__main__.py`: одного `run = "main.py"` для этого недостаточно.

```bash
python3 -m tools.puskra run
python3 -m tools.puskra doctor
python3 -m tools.puskra build
```

`doctor` поможет проверить инструменты на целевой ОС. Для Nuitka нужен компилятор C. Результат `build` ищи в `output/`. Для установщика добавь секцию `installer` ниже и выполни `make` (сборка и упаковка) или `installer` (упаковка готовой сборки). Для публикации wheel и sdist используй `publish` и настрой Python-бэкенд сборки в `[build-system]`, как в [полном примере](../example_pyproject.toml).

<a id="settings"></a>
## 4. Что означают настройки

<a id="required"></a>
### ● Только обязательное

| Задача | Что указать |
|---|---|
| `run` для простого `main.py` | `[project]`: `name`, `version` для обычного проекта uv со статической версией. Секция `[tool.puskra]` не нужна. |
| `build` для пакета | К предыдущей строке добавь `[tool.puskra]`: `src_path`, `homename`, `icon`. Нужны существующие пакет и иконка. |
| `make` или `installer` | К настройкам сборки добавь `[tool.puskra.installer]`. Допустима пустая таблица. |
| `publish` | Статические `name` и `version` в `[project]`; проект должен собираться в wheel и sdist. Поля `build` для бинарника здесь не нужны. |

[◆ Проверить условия](#conditional) · [○ Показать дополнительные настройки](#optional)

<a id="conditional"></a>
### ◆ По условию

| Условие | Что добавить |
|---|---|
| Имя пакета при сборке отличается от `project.name` | `[tool.puskra]` → `modname`. |
| Автопоиск не находит нужную точку входа | `[tool.puskra]` → `run`. |
| Приложение импортирует сторонние библиотеки | `[project]` → `dependencies`. Для генерации форм нужен `PySide6`. Проверить соответствие импортов зависимостям поможет `puskra deps`. |
| Инструменты подмодуля нужны в окружении приложения | `[tool.uv.workspace]` → `members` с путём `tools/puskra`. |
| Нужно генерировать код из форм или выпускать несколько программ | `[tool.puskra.convert_ui]` с парами путей или по одной `[[tool.puskra.targets]]` на программу. |

<a id="optional"></a>
### ○ Дополнительные настройки и значения по умолчанию

[● Вернуться к минимуму](#required) · [◆ Проверить условия](#conditional)

Раскрой нужные группы настроек. Повторный щелчок по заголовку свернёт группу.

<details>
<summary><code>[project]</code> — сведения о Python-проекте</summary>

| Ключ | Как выбрать |
|---|---|
| ● `name`, `version` | Имя дистрибутива и версия. Мастеру публикации нужны оба значения прямо в TOML. |
| ○ `requires-python` | Допустимые версии Python, например `">=3.11"`. |
| ◆ `dependencies` | Python-пакеты приложения, например `["PySide6"]`. Дополнительные наборы — в `[project.optional-dependencies]`. |
| ○ `description`, `readme`, `license` | Краткое описание, README и лицензия для публикации. Проверь, что указанные файлы существуют. |
| ○ `authors`, `[project.urls].Author` | Данные авторов и адрес для QR-кода. Публикуй только открытые контакты. |
| ○ `[project.scripts]` | Команды после установки Python-пакета, например `hello = "hello_app.cli:main"`. Для `run` укажи модуль или файл отдельно. |

</details>

<details>
<summary><code>[tool.puskra]</code> — запуск и результат сборки</summary>

| Ключ | Назначение и значение по умолчанию |
|---|---|
| ◆ `run` | Модуль (`"hello_app"`) или файл (`"scripts/start.py"`). Без ключа Puskra ищет модуль по `modname` в `src_path` и корне, затем `main.py` в корне и `src_path`. |
| ◆ `modname` | Имя Python-пакета. По умолчанию `project.name`. При сборке укажи явно, если имя каталога отличается, например дефис заменён на `_`. |
| ● `src_path` | Папка, **внутри** которой лежит пакет. Для `run` по умолчанию `"src"`; для сборки задай явно (`"."` для пакета в корне). |
| ● `homename` | Техническое имя продукта для сборки. Влияет на папку установки и автоматически созданный Windows AppId. Сохраняй между выпусками. |
| ○ `display_name` | Название в меню и ярлыках. По умолчанию `homename`. Сборка обновит существующую строку `__display_name__` в `__init__.py`. |
| ● `icon` | Путь к существующей иконке для сборки и установщика. |
| ○ `output_dir` | Каталог результатов, по умолчанию `"output"`. |
| ○ `deploy_dir` | Дополнительная папка для копирования результата. Должна существовать. По умолчанию копирование требует подтверждения. |

</details>

<details>
<summary>○ <code>[tool.puskra.deps]</code> — сверка импортов с зависимостями</summary>

`puskra deps` находит сторонние импорты и сообщает, каких пакетов нет в `pyproject.toml`. Обычно секция не нужна: стандартная библиотека, локальные модули, установленные метаданные и встроенная таблица (`PIL` → `Pillow`) сопоставляют имена сами. Ключи нужны для исключений и нестандартных имён:

| Ключ | Назначение |
|---|---|
| ○ `import_map` | Таблица `"модуль = пакет"` для имён, которые не удалось сопоставить автоматически, например `{ mymod = "python-my-mod" }`. На один запуск то же задаёт `--map mymod=python-my-mod`. |
| ○ `ignore` | Список модулей, которые не считать зависимостями: условные импорты, доступные только на части платформ, или запускаемые в окружении хоста. |
| ○ `exclude` | Файлы и каталоги от корня проекта, которые не проверять: `["examples", "tools/legacy"]`. |

</details>

<details>
<summary>◆ <code>[tool.puskra.convert_ui]</code> — только для форм PySide6</summary>

```toml
[tool.puskra.convert_ui]
"design" = "src/hello_app/ui"
```

Слева — исходная папка, справа — каталог генерируемого кода. `design/Main.ui` превратится в `src/hello_app/ui/ui_main.py`. Puskra обрабатывает все `.ui` и первый найденный `.qrc` в каждой папке без обхода подпапок. Для каждой подпапки добавь отдельную строку. Генерация работает при `run`, сборке из исходников и `convert_ui`. В зависимостях нужен `PySide6`.

</details>

<details>
<summary>○ <code>[tool.puskra.nuitka]</code> — параметры компиляции</summary>

| Ключ | Когда менять |
|---|---|
| ○ `python_flags` | По умолчанию `["-m"]` для запуска пакета с относительными импортами. `[]` отключает этот режим. |
| ○ `plugins` | Определяются по зависимостям. `["pyside6"]` задаёт список явно, `[]` отключает автоматический выбор. |
| ○ `lto` | Оптимизация при компоновке: `"yes"` по умолчанию, `"no"` для быстрых проб, `"auto"` на усмотрение Nuitka. |
| ○ `windows_console_mode` | `"disable"` по умолчанию. `"attach"` покажет вывод при запуске из существующей консоли Windows. |
| ○ `nofollow_import_to` | Список модулей, которые не нужно включать. Проверь все функции, использующие эти импорты. |
| ○ `qt_translations` | Переводы Qt без `.qm`, например `["qtbase_ru"]`. Приложение само подключает `QTranslator`. |
| ○ `onefile_binary_dirs` | Windows onefile: `{ "vendor_tools" = "Tools" }` помещает EXE и DLL из `vendor_tools` в папку `Tools` при распаковке. |
| ○ `product_name`, `company_name`, `copyright` | Сведения о бинарнике. По умолчанию используются видимое имя, `installer.vendor_org` и авторы с годом сборки, если заданы. |

</details>

<details>
<summary>● <code>[tool.puskra.installer]</code> — для <code>installer</code> и <code>make</code>; все ключи внутри — ○</summary>

```toml
[tool.puskra.installer]
vendor_org = "Example"
language = "russian"
```

| Ключ | Что попадёт в установщик |
|---|---|
| ○ `vendor_org`, `language` | Издатель для пути установки (по умолчанию `homename`) и язык Inno Setup / памятки DMG (по умолчанию `"russian"`). |
| ○ `vendor_data_dirs`, `vendor_exclude` | Папки данных рядом с программой и маски исключений, например `["assets"]` и `["*.psd"]`. |
| ○ `depends` | Системные зависимости `.deb`, например `["openssh-client"]`. Python-библиотеки идут в `project.dependencies`. |
| ○ `wizard_image`, `app_id_guid` | Windows: BMP для мастера и постоянный идентификатор приложения. GUID обычно вычисляется из `homename`; для обновления старых установок сохрани прежний GUID. |
| ○ `file_associations` | Например `[{ extension = ".hello", name = "Документ Hello" }]`. Включай `default = true` только для собственного формата. Приложение должно принять путь первым аргументом. |
| ○ `user_data` | Имена `organization` и `application` для удаления настроек приложения. Без ключа домашние каталоги остаются нетронутыми. **На Linux `apt purge` удаляет указанные данные у всех затронутых пользователей без вопроса.** |

</details>

<a id="targets"></a>
## 5. Несколько программ в одном проекте

Если рядом с `src/hello_app` есть `src/hello_admin`, добавь к примеру из раздела 3:

```toml
[[tool.puskra.targets]]
homename = "HelloApp"

[[tool.puskra.targets]]
homename = "HelloAdmin"
modname = "hello_admin"
run = "hello_admin"
```

`python3 -m tools.puskra run --target 2` запустит вторую программу. `build 2` соберёт её, `build all` — обе. Без номера выбирается первая цель. Общие параметры наследуются; вложенная таблица цели, например `[tool.puskra.targets.nuitka]`, **целиком заменяет** общую таблицу с тем же именем.

Если запуск остановился, проверь текущую папку, путь к `__main__.py` и наличие `tools/puskra/pyproject.toml` при использовании подмодуля. Подробности ищи в `output/puskra.log`. Перед отправкой журнала проверь личные данные и пути.
