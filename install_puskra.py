#!/usr/bin/env python3
"""✦ Puskra — скачиваемый мастер. Запуск: python3 -I install_puskra.py"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Сам установщик не требует pip. Для первой загрузки uv используем тот же
# подбор платформы и проверку колеса, что и в выпущенной Puskra.
BOOTSTRAP_URL = (
    "https://files.pythonhosted.org/packages/04/ce/be6e3adc581620f3f88c3dc0dc5e7c2e0831ad2b465a31f199f247a7f9c4/"
    "puskra-0.3.0-py3-none-any.whl"
)
BOOTSTRAP_SHA256 = "59e77c0e1aa147f623ffa390b2241cca8264b030959080e610c1e81710951b8f"
INSTALL = ["tool", "install", "--managed-python", "--python", "3.13", "puskra[tui]"]
EXE = ".exe" if os.name == "nt" else ""


def settings_file(root):
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(root.resolve())))).hexdigest()
    return base / "puskra" / "projects" / (key + ".json")


def saved_paths(root):
    path = settings_file(root)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("project") != str(root.resolve())
            or any(not isinstance(data.get(k), str) or not Path(data[k]).is_absolute()
                   for k in ("venv_dir", "uv_dir", "uv", "tool"))):
        raise ValueError(f"Проверь настройки проекта: {path}")
    return data


def project_environment(root):
    """Только локальные, подтверждённые пользователем пути. Не запускаем uv по указанию чужого TOML."""
    data = saved_paths(root)
    env = {}
    for key, var in (("venv_dir", "UV_PROJECT_ENVIRONMENT"), ("uv", "PUSKRA_UV")):
        if data.get(key) and var not in os.environ:
            env[var] = data[key]
    return env


def default_uv_dir():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "puskra" / "uv"


def absolute(base, value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("Нужен непустой путь без управляющих символов.")
    return (base / Path(value).expanduser()).resolve()


def browse(screen, title, initial):
    """Одна панель: Enter открывает папку, пробел выбирает её, F2 вводит путь."""
    import curses

    curses.curs_set(0)
    curses.mousemask(curses.ALL_MOUSE_EVENTS)
    if curses.has_colors():
        curses.use_default_colors()
        for i, color in enumerate((curses.COLOR_CYAN, curses.COLOR_YELLOW, curses.COLOR_GREEN), 1):
            curses.init_pair(i, color, -1)
    accent, gold, ok = (curses.color_pair(i) | curses.A_BOLD for i in (1, 2, 3))
    current = initial
    while not current.is_dir():
        if current == current.parent:
            raise ValueError(f"Не найден каталог: {initial}")
        current = current.parent
    show_hidden = False
    message = ""
    index = 0
    refresh = True
    while True:
        height, width = screen.getmaxyx()
        if width < 52 or height < 12:
            raise ValueError("Увеличь окно до 52×12 или запусти с --plain.")
        if refresh:
            try:
                children = sorted((p for p in current.iterdir() if (show_hidden or not p.name.startswith("."))
                                   and p.is_dir() and p.name.isprintable()), key=lambda p: p.name.casefold())
            except OSError as exc:
                children = []
                message = str(exc)
            items = [initial, current, current.parent, *children]
            refresh = False
        screen.erase()

        def line(y, text, style=0, limit=width - 3):
            screen.addnstr(y, 1, text, limit, style)

        rows = height - 8
        index = max(0, min(index, len(items) - 1))
        top = min(max(0, index - rows // 2), max(0, len(items) - rows))
        line(0, f"✦ Puskra   │   {title}", gold)
        line(1, str(current)[-(width - 3):], accent)
        line(2, "─" * width, accent)
        for n in range(top, min(top + rows, len(items))):
            if n == 0:
                label = "✓ Принять: " + str(initial)[-(width - 18):]
            elif n == 1:
                label = "Выбрать текущую папку"
            else:
                label = "../" if n == 2 else items[n].name + "/"
            line(3 + n - top, ("❯ " if n == index else "  ") + label,
                 curses.A_REVERSE | curses.A_BOLD if n == index else (ok if n == 0 else 0))
        line(height - 5, "─" * width, accent)
        line(height - 4, message or f"Папок: {len(children)}   ·   Скрытые: {'да' if show_hidden else 'нет'}")
        line(height - 3, "Enter открыть   Пробел выбрать   ← выше")
        line(height - 2, "F2 путь   . скрытые   Esc отмена", accent)
        line(height - 1, "F5 по умолчанию: " + str(initial), gold)
        key = screen.get_wch()
        message = ""
        if key == curses.KEY_MOUSE:
            _, x, y, _, state = curses.getmouse()
            if state & curses.BUTTON4_PRESSED:
                index -= 3
            elif state & getattr(curses, "BUTTON5_PRESSED", 0):
                index += 3
            elif state & (curses.BUTTON1_CLICKED | curses.BUTTON1_DOUBLE_CLICKED):
                if y == height - 1:
                    return initial
                if y == height - 2:
                    if 1 <= x < 10:
                        return None
                    if 11 <= x < 21:
                        show_hidden, refresh = not show_hidden, True
                    if 22 <= x <= 33:
                        raise KeyboardInterrupt
                if y == height - 3:
                    if x < 15:
                        key = "\n"
                    elif x < 32:
                        key = " "
                    else:
                        key = curses.KEY_LEFT
                if 3 <= y < 3 + rows and top + y - 3 < len(items):
                    index = top + y - 3
                    if index <= 1 or state & curses.BUTTON1_DOUBLE_CLICKED:
                        key = "\n"
            if key == curses.KEY_MOUSE:
                continue
        if key == "\x1b":
            raise KeyboardInterrupt
        if key == curses.KEY_F5:
            return initial
        if key == curses.KEY_F2:
            return None
        if key == ".":
            show_hidden, refresh = not show_hidden, True
        elif key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_NPAGE, curses.KEY_PPAGE):
            index += {curses.KEY_UP: -1, curses.KEY_DOWN: 1, curses.KEY_NPAGE: rows, curses.KEY_PPAGE: -rows}[key]
        elif key in (curses.KEY_HOME, curses.KEY_END):
            index = 0 if key == curses.KEY_HOME else len(items) - 1
        elif key in (curses.KEY_LEFT, curses.KEY_BACKSPACE, "\x7f", "\b"):
            current, index, refresh = current.parent, 1, True
        elif key in ("\n", "\r", curses.KEY_ENTER, curses.KEY_RIGHT, " "):
            if key == " " or index <= 1:
                return items[index].resolve()
            current, index, refresh = items[index].resolve(), 1, True


def choose(title, default, base, plain):
    if not plain and sys.stdin.isatty() and sys.stdout.isatty():
        try:
            import curses
        except ImportError:
            pass
        else:
            try:
                result = curses.wrapper(browse, title, default)
                if result is not None:
                    return result
            except curses.error:
                pass
    answer = input(f"{title} [{default}] (Enter — принять, ! — отменить): ").strip()
    if answer == "!":
        raise KeyboardInterrupt
    return absolute(base, answer) if answer else default.resolve()


def source_config(original, root, src):
    """Сохраняем комментарии и форматирование; сверяем всё дерево после вставки."""
    import tomllib

    text = (original or b"").decode("utf-8")
    if original is None:
        name = re.sub("[^A-Za-z0-9]+", "-", root.name).strip("-") or "my-app"
        text = f'[project]\nname = "{name}"\nversion = "0.1.0"\nrequires-python = ">=3.11"\n\n[tool.uv]\npackage = false\n'
    expected = tomllib.loads(text)
    table = expected.setdefault("tool", {}).setdefault("puskra", {})
    if "src_path" in table:
        return original
    table["src_path"] = src.relative_to(root).as_posix()
    end = "\r\n" if "\r\n" in text else "\n"
    entry = "src_path = " + json.dumps(table["src_path"], ensure_ascii=False) + end
    header = re.search(r"(?m)^[ \t]*\[tool\.puskra\][ \t]*(?:#[^\r\n]*)?(?:\r?\n|$)", text)
    if header:
        pos = header.end()
        text = text[:pos] + ("" if text[:pos].endswith("\n") else end) + entry + text[pos:]
    else:
        text += end + "[tool.puskra]" + end + entry
    if tomllib.loads(text) != expected:
        raise ValueError("Не удалось безопасно добавить src_path. Укажи его вручную в [tool.puskra].")
    return text.encode("utf-8")


def write_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(content)
        if path.exists():
            shutil.copymode(path, temp)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def download_uv(folder):
    """Проверенный загрузчик из wheel работает без установки в системный Python."""
    from urllib.request import urlopen

    if os.getenv("UV_OFFLINE", "").lower() in {"1", "true", "yes"}:
        raise ValueError("Нет локального uv. В автономном режиме укажи PUSKRA_UV.")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        wheel = Path(tmp) / "puskra.whl"
        with urlopen(BOOTSTRAP_URL, timeout=30) as response:
            data = response.read(1_000_000)
        if hashlib.sha256(data).hexdigest() != BOOTSTRAP_SHA256:
            raise ValueError("SHA-256 загрузчика не совпал. Установка остановлена.")
        wheel.write_bytes(data)
        helper = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from puskra import _uv
_uv.cache_root = Path.cwd
Path("result").write_text(_uv.install_uv(), encoding="utf-8")
"""
        subprocess.run([sys.executable, "-I", "-c", helper, wheel], cwd=tmp, check=True)
        binary = Path((Path(tmp) / "result").read_text(encoding="utf-8"))
        target = folder / binary.parent.name
        if target.exists() or target.is_symlink():
            raise ValueError(f"Не перезаписываю существующую папку {target}. Выбери другой путь.")
        binary.parent.rename(target)
        return target / binary.name


def find_uv(folder):
    if os.getenv("PUSKRA_UV"):
        uv = Path(os.environ["PUSKRA_UV"]).expanduser().absolute()
        if not uv.is_file():
            raise ValueError(f"Проверь PUSKRA_UV: {uv}")
        return uv
    name = "uv" + EXE
    if folder == default_uv_dir().resolve() and (found := shutil.which(name)):
        return Path(found).absolute()
    if (folder / name).is_file():
        return folder / name
    versions = [p for p in folder.glob("*/" + name) if re.fullmatch(r"\d+\.\d+\.\d+", p.parent.name) and p.is_file()]
    return max(versions, key=lambda p: tuple(map(int, p.parent.name.split("."))), default=None)


def tool_path(uv):
    if found := shutil.which("puskra" + EXE):
        return Path(found).absolute()
    folder = subprocess.check_output([uv, "tool", "dir", "--bin"], text=True).strip()
    return Path(folder) / ("puskra" + EXE)


def configure(args):
    import tomllib

    root = args.project.expanduser().resolve() if args.project else choose(
        "1/4  Корень проекта", Path.cwd(), Path.cwd(), args.plain)
    if not root.is_dir() or not str(root).isprintable():
        raise ValueError(f"Нужна существующая папка проекта: {root}")
    config = root / "pyproject.toml"
    if config.is_symlink():
        raise ValueError("pyproject.toml — ссылка. Выбери папку с исходным файлом.")
    original = config.read_bytes() if config.exists() else None
    doc = tomllib.loads((original or b"").decode("utf-8"))
    if original is not None and not isinstance(doc.get("project"), dict):
        raise ValueError("Добавь [project] с name и version в существующий pyproject.toml.")
    if not isinstance(doc.get("tool", {}), dict):
        raise ValueError("Проверь таблицу [tool].")
    table = doc.get("tool", {}).get("puskra", {})
    if not isinstance(table, dict):
        raise ValueError("Проверь таблицу [tool.puskra].")
    saved = {} if args.reset else saved_paths(root)

    def select(key, title, default, override=None):
        value = override or table.get(key, saved.get(key))
        return absolute(root, value) if value is not None else choose(title, default.resolve(), root, args.plain)

    src = select("src_path", "2/4  Исходники", root / "src" if (root / "src").is_dir() else root)
    if not src.is_dir() or not src.is_relative_to(root):
        raise ValueError("Выбери существующий каталог исходников внутри проекта.")
    venv = select("venv_dir", "3/4  Папка окружения .venv", root / ".venv", os.getenv("UV_PROJECT_ENVIRONMENT"))
    folder = select("uv_dir", "4/4  Где хранить uv", default_uv_dir().resolve(),
                    str(Path(os.environ["PUSKRA_UV"]).expanduser().absolute().parent) if os.getenv("PUSKRA_UV") else None)
    if root.is_relative_to(venv) or src.is_relative_to(venv) or folder.is_relative_to(venv):
        raise ValueError("Выбери отдельную папку .venv, не содержащую проект, исходники или uv.")
    if venv.exists() and not (venv / "pyvenv.cfg").is_file() and (not venv.is_dir() or any(venv.iterdir())):
        raise ValueError(f"Папка не пуста и не похожа на окружение: {venv}")
    if folder.exists() and not folder.is_dir():
        raise ValueError(f"Для uv нужен каталог: {folder}")
    updated = source_config(original, root, src)
    uv = find_uv(folder)
    reuse = (venv / "pyvenv.cfg").is_file()
    print("\n✦ Puskra   │   Проверь настройки\n")
    print(f"  Проект:       {root}\n  Исходники:    {src}")
    print(f"  Окружение:    {venv} ({'сохранить' if reuse else 'создать через uv venv --managed-python'})")
    print(f"  uv:           {uv or f'скачать с PyPI в {folder}'}")
    if original != updated:
        print("  pyproject.toml:", "добавить src_path, сохранить резервную копию" if original is not None
              else "создать с [project], [tool.uv] и [tool.puskra]")
    print(f"  Локально:     {settings_file(root)}")
    print('  Если Puskra отсутствует: uv tool install --managed-python --python 3.13 "puskra[tui]"')
    print("  Продолжай только для доверенного проекта и исполняемых файлов.")
    answer = input("Продолжить? [д/N] ").strip().lower()
    if answer not in {"д", "да", "y", "yes"}:
        raise KeyboardInterrupt
    if not uv:
        uv = download_uv(folder)
    with tempfile.TemporaryDirectory() as tmp:
        tool = tool_path(uv)
        if not tool.is_file():
            subprocess.run([uv, *INSTALL], cwd=tmp, check=True)
        if not tool.is_file():
            raise ValueError("Не найдена команда puskra после установки. Проверь uv tool dir --bin.")
    if config.is_symlink() or (config.read_bytes() if config.exists() else None) != original:
        raise ValueError("pyproject.toml изменился во время установки. Запусти мастер заново.")
    prefs = settings_file(root)
    if original != updated:
        if original is not None:
            backup = prefs.with_suffix(".toml.bak")
            if not backup.exists():
                write_atomic(backup, original)
            print(f"Резервная копия: {backup}")
        write_atomic(config, updated)
    if not reuse:
        try:
            subprocess.run([uv, "venv", "--managed-python", venv], cwd=root, check=True)
        except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
            if original != updated and not config.is_symlink() and config.read_bytes() == updated:
                if original is None:
                    config.unlink()
                else:
                    write_atomic(config, original)
            raise
    data = {"project": str(root), "venv_dir": str(venv), "uv_dir": str(folder), "uv": str(uv), "tool": str(tool)}
    write_atomic(prefs, json.dumps(data, ensure_ascii=False, indent=2).encode())
    print(f"\n✦ Готово! Puskra: {tool}\nПроект: {root}")
    command = [sys.executable, "-I", str(Path(__file__).resolve()), "--project", str(root), "tui"]
    print("Панель:", subprocess.list2cmdline(command) if os.name == "nt" else shlex.join(command))
    if sys.stdin.isatty() and input("Открыть панель сейчас? [д/N] ").strip().lower() in {"д", "да", "y", "yes"}:
        return subprocess.run([tool, "tui"], cwd=root, env={**os.environ, **project_environment(root)}).returncode
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="✦ Puskra · настройка проекта без системного pip")
    parser.add_argument("--project", type=Path, help="каталог проекта (иначе откроется проводник)")
    parser.add_argument("--plain", action="store_true", help="ввод путей строками")
    parser.add_argument("--reset", action="store_true", help="заново выбрать локальные пути")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="команда Puskra для настроенного проекта")
    args = parser.parse_args(argv)
    if sys.version_info < (3, 11):
        parser.error("Для установщика нужен Python 3.11 или новее.")
    try:
        if args.command:
            root = (args.project or Path.cwd()).expanduser().resolve()
            tool = saved_paths(root).get("tool")
            if not tool or not Path(tool).is_file():
                raise ValueError("Сначала запусти установщик для проекта без команды.")
            env = {**os.environ, **project_environment(root)}
            return subprocess.run([tool, *args.command], cwd=root, env=env).returncode
        return configure(args)
    except (KeyboardInterrupt, EOFError):
        print("\nОтменено.")
        return 130
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
