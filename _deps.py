"""Проверка зависимостей проекта по импортам (команда puskra deps).

Модуль статически разбирает Python-файлы проекта через ast, находит импорты
сторонних модулей и сверяет их с зависимостями из pyproject.toml. Имя импорта
переводится в имя пакета PyPI по встроенной таблице, метаданным установленного
окружения, явному соответствию из [tool.puskra.deps] или --map, а для остальных
случаев берётся нормализованное имя самого модуля.

Идея анализа импортов и подбора зависимостей подсказана проектом py-encase
(https://github.com/nanigashi-uji/py-encase); код написан самостоятельно.
"""

from __future__ import annotations

import ast
import configparser
import importlib.metadata
import json
import os
import re
import sys
import tokenize
import tomllib
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from . import _core
from ._compile import _requirement_name
from ._console import shell

_STDLIB_MODULES = frozenset(sys.stdlib_module_names) | frozenset(sys.builtin_module_names) | {"__future__"}
LEGACY_STDLIB_MODULES = frozenset(
    {
        "aifc",
        "asynchat",
        "asyncore",
        "audioop",
        "cgi",
        "cgitb",
        "chunk",
        "crypt",
        "imghdr",
        "imp",
        "lib2to3",
        "mailcap",
        "msilib",
        "nis",
        "nntplib",
        "ossaudiodev",
        "pipes",
        "smtpd",
        "sndhdr",
        "spwd",
        "sunau",
        "telnetlib",
        "uu",
        "xdrlib",
    }
)
"""модули stdlib, удалённые в новых Python (3.12/3.13): проекты с requires-python
пониже всё ещё могут их импортировать, и это не сторонние пакеты"""
_STDLIB_MODULES |= LEGACY_STDLIB_MODULES

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    ".env",
    "output",
    "build",
    "dist",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    "node_modules",
    "site-packages",
    ".idea",
    ".vscode",
}
"""каталоги, которые заведомо не содержат исходников проекта (сборка, окружения, кэши)"""

IMPORT_TO_DISTRIBUTION = {
    "PIL": "Pillow",
    "cv2": "opencv-python",
    "skimage": "scikit-image",
    "sklearn": "scikit-learn",
    "yaml": "PyYAML",
    "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil",
    "dotenv": "python-dotenv",
    "jwt": "PyJWT",
    "jose": "python-jose",
    "Crypto": "pycryptodome",
    "Cryptodome": "pycryptodomex",
    "OpenSSL": "pyOpenSSL",
    "serial": "pyserial",
    "usb": "pyusb",
    "gi": "PyGObject",
    "wx": "wxPython",
    "dbus": "dbus-python",
    "Xlib": "python-xlib",
    "OpenGL": "PyOpenGL",
    "pkg_resources": "setuptools",
    "distutils": "setuptools",
    "zmq": "pyzmq",
    "git": "GitPython",
    "github": "PyGithub",
    "fitz": "PyMuPDF",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "magic": "python-magic",
    "slugify": "python-slugify",
    "Levenshtein": "python-Levenshtein",
    "MySQLdb": "mysqlclient",
    "psycopg2": "psycopg2",
    "win32api": "pywin32",
    "win32con": "pywin32",
    "win32gui": "pywin32",
    "win32com": "pywin32",
    "pythoncom": "pywin32",
    "pywintypes": "pywin32",
    "multipart": "python-multipart",
    "telegram": "python-telegram-bot",
    "discord": "discord.py",
    "talib": "TA-Lib",
}
"""частые случаи, когда имя импорта не совпадает с именем пакета PyPI; нормализация
регистра, дефисов, подчёркиваний и точек происходит отдельно, поэтому одинаковые имена
(requests, PySide6, numpy...) сюда не нужны"""


def normalize_name(name: str) -> str:
    "нормализованное имя пакета по PEP 503: 'PySide6' -> 'pyside6', 'python_dateutil' -> 'python-dateutil'"

    return re.sub(r"[-_.]+", "-", name.strip()).lower()


@dataclass
class _Usage:
    "где импортируется модуль: файл -> импорт обязателен (есть хотя бы одно необязательное место)"

    files: dict[str, bool] = field(default_factory=dict)

    def add(self, relative: str, optional: bool) -> None:
        self.files[relative] = self.files.get(relative, False) or not optional

    @property
    def required(self) -> bool:
        return any(self.files.values())


@dataclass
class _Resolved:
    package: str | None
    source: str
    candidates: list[str] = field(default_factory=list)


def _package_distributions() -> dict[str, list[str]]:
    "верхние имена импортов установленных пакетов -> имена дистрибутивов (может быть несколько)"

    try:
        raw = importlib.metadata.packages_distributions()
    except Exception:
        return {}
    return {name: sorted(set(dists)) for name, dists in (raw or {}).items() if dists}


def _installed_distribution_names() -> set[str]:
    "нормализованные имена установленных дистрибутивов: PySide6 -> 'pyside6'"

    try:
        return {
            normalize_name(name)
            for dist in importlib.metadata.distributions()
            if (name := dist.metadata.get("Name"))
        }
    except Exception:
        return set()


def declared_dependencies(pyproject: Mapping) -> tuple[dict[str, list[str]], bool]:
    """Зависимости из pyproject.toml: нормализованное имя -> места объявления
    (dependencies, extra:<группа>, group:<группа>). Второе значение - dynamic = ["dependencies"]."""

    declared: dict[str, list[str]] = {}

    def add(spec: object, scope: str) -> None:
        if not isinstance(spec, str):
            return
        name = _requirement_name(spec)
        if name:
            scopes = declared.setdefault(name, [])
            if scope not in scopes:
                scopes.append(scope)

    project = pyproject.get("project") or {}
    if not isinstance(project, Mapping):
        project = {}
    dependencies = project.get("dependencies") or []
    if isinstance(dependencies, Iterable) and not isinstance(dependencies, (str, bytes)):
        for spec in dependencies:
            add(spec, "dependencies")
    optional = project.get("optional-dependencies") or {}
    if isinstance(optional, Mapping):
        for group, specs in optional.items():
            if isinstance(specs, Iterable) and not isinstance(specs, (str, bytes)):
                for spec in specs:
                    add(spec, f"extra:{group}")

    groups = pyproject.get("dependency-groups") or {}
    if isinstance(groups, Mapping):
        seen: set[tuple[str, str]] = set()

        def collect(group: str, scope: str) -> None:
            key = (group, scope)
            if key in seen:
                return
            seen.add(key)
            items = groups.get(group) or []
            if not isinstance(items, Iterable) or isinstance(items, (str, bytes)):
                return
            for item in items:
                if isinstance(item, str):
                    add(item, scope)
                elif isinstance(item, Mapping) and isinstance(item.get("include-group"), str):
                    collect(item["include-group"], scope)

        for group in groups:
            if isinstance(group, str):
                collect(group, f"group:{group}")

    dynamic_value = project.get("dynamic") or []
    dynamic = (
        isinstance(dynamic_value, Iterable)
        and not isinstance(dynamic_value, (str, bytes))
        and "dependencies" in dynamic_value
    )
    return declared, dynamic


def _submodule_paths(root: Path) -> set[str]:
    "пути Git-подмодулей из .gitmodules: их исходники относятся к другому проекту"

    path = root / ".gitmodules"
    if not path.is_file():
        return set()
    parser = configparser.ConfigParser(interpolation=None)
    paths = set()
    try:
        parser.read(path, encoding="utf-8")
        for section in parser.sections():
            value = parser[section].get("path", "").strip()
            if value:
                paths.add(Path(value).as_posix().strip("/"))
    except (configparser.Error, OSError, UnicodeDecodeError):
        return set()
    return paths


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _config_section(conf: Mapping) -> dict:
    raw = conf.get("deps") or {}
    if not isinstance(raw, Mapping):
        raise ValueError("[tool.puskra.deps] должен быть таблицей")
    config = {"import_map": {}, "ignore": [], "exclude": []}

    mapping = raw.get("import_map") or {}
    if not isinstance(mapping, Mapping) or not all(
        isinstance(key, str) and isinstance(value, str) and key and value for key, value in mapping.items()
    ):
        raise ValueError("[tool.puskra.deps].import_map должен быть таблицей строк «модуль = пакет»")
    config["import_map"] = dict(mapping)

    for key in ("ignore", "exclude"):
        values = raw.get(key) or []
        if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError(f"[tool.puskra.deps].{key} должен быть списком строк")
        config[key] = [value.strip() for value in values]

    return config


def _is_excluded(relative: str, excluded: Sequence[str]) -> bool:
    return any(relative == item or relative.startswith(item.rstrip("/") + "/") for item in excluded)


def _eligible_files(root: Path, config_excludes: Sequence[str]) -> list[Path]:
    "все Python-файлы проекта, кроме окружений, сборок, подмодулей и вложенных проектов"

    submodules = _submodule_paths(root)
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        rel_dir = current.relative_to(root)
        kept = []
        for name in sorted(dirnames):
            if name.startswith(".") or name in SKIP_DIRS:
                continue
            relative = (rel_dir / name).as_posix() if rel_dir != Path(".") else name
            if relative in submodules or _is_excluded(relative, config_excludes):
                continue
            if (current / name / "pyproject.toml").is_file():
                continue
            kept.append(name)
        dirnames[:] = kept
        for name in sorted(filenames):
            if not name.endswith(".py"):
                continue
            relative = (rel_dir / name).as_posix() if rel_dir != Path(".") else name
            if _is_excluded(relative, config_excludes):
                continue
            files.append(current / name)
    return files


def _explicit_files(root: Path, paths: Sequence[Path]) -> list[Path]:
    "явно указанные через --path файлы и каталоги (без фильтра вложенных проектов)"

    selected: list[Path] = []
    for raw in paths:
        target = raw if raw.is_absolute() else root / raw
        if target.is_file():
            if target.suffix != ".py":
                raise ValueError(f"Не Python-файл: {raw}")
            selected.append(target)
        elif target.is_dir():
            for dirpath, dirnames, filenames in os.walk(target):
                dirnames[:] = sorted(name for name in dirnames if not name.startswith(".") and name not in SKIP_DIRS)
                selected.extend(Path(dirpath) / name for name in sorted(filenames) if name.endswith(".py"))
        else:
            raise ValueError(f"Путь не найден: {raw}")
    return sorted(set(selected))


def _local_names(root: Path, files: Sequence[Path], conf: Mapping) -> set[str]:
    "имена модулей и пакетов самого проекта: их импортировать как зависимости не нужно"

    names: set[str] = set()
    src_value = conf.get("src_path") or "src"
    if not isinstance(src_value, str):
        src_value = "src"
    src = Path(src_value)
    if not src.is_absolute():
        src = root / src
    try:
        src = src.resolve()
    except OSError:
        pass

    for path in files:
        rel = Path(_relative(path, root))
        if len(rel.parts) == 1:
            names.add(rel.stem)
        elif len(rel.parts) > 1:
            names.add(rel.parts[0])
        try:
            rel_src = path.resolve().relative_to(src)
        except (ValueError, OSError):
            pass
        else:
            if len(rel_src.parts) == 1:
                names.add(rel_src.stem)
            elif len(rel_src.parts) > 1:
                names.add(rel_src.parts[0])

    modname = conf.get("modname")
    if modname:
        names.add(str(modname).lower().replace("-", "_"))
    run = conf.get("run")
    if isinstance(run, str) and run and not run.endswith(".py"):
        names.add(run.split(".")[0])
    return names


def _catches_import_error(handler: ast.ExceptHandler) -> bool:
    names = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
    if handler.type is None:
        return True

    def collect(node: ast.expr) -> set[str]:
        if isinstance(node, ast.Name):
            return {node.id}
        if isinstance(node, ast.Attribute):
            return {node.attr}
        if isinstance(node, ast.Tuple):
            result: set[str] = set()
            for element in node.elts:
                result |= collect(element)
            return result
        return set()

    return bool(collect(handler.type) & names)


def _dynamic_import(node: ast.Call) -> str | None:
    "литеральный аргумент importlib.import_module('x.y') или __import__('x'): вернуть верхнее имя"

    function = node.func
    is_dynamic = (isinstance(function, ast.Name) and function.id in {"import_module", "__import__"}) or (
        isinstance(function, ast.Attribute) and function.attr in {"import_module", "__import__"}
    )
    if not is_dynamic or not node.args:
        return None
    argument = node.args[0]
    if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
        value = argument.value.strip()
        if value and not value.startswith("."):
            return value.split(".")[0]
    return None


class _ImportVisitor(ast.NodeVisitor):
    def __init__(self):
        self.found: list[tuple[str, bool]] = []
        self._optional_depth = 0

    def _add(self, name: str | None) -> None:
        if name:
            self.found.append((name, self._optional_depth > 0))

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._add(alias.name.split(".")[0])

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level == 0 and node.module:
            self._add(node.module.split(".")[0])

    def visit_Call(self, node: ast.Call) -> None:
        self._add(_dynamic_import(node))
        self.generic_visit(node)

    def visit_Try(self, node: ast.Try) -> None:
        catches = any(_catches_import_error(handler) for handler in node.handlers)
        if catches:
            self._optional_depth += 1
        for child in node.body:
            self.visit(child)
        if catches:
            self._optional_depth -= 1
        for handler in node.handlers:
            self.visit(handler)
        for child in node.orelse:
            self.visit(child)
        for child in node.finalbody:
            self.visit(child)

    visit_TryStar = visit_Try

    def visit_If(self, node: ast.If) -> None:
        test = node.test
        is_type_checking = (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
            isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
        )
        if is_type_checking:
            self._optional_depth += 1
            for child in node.body:
                self.visit(child)
            self._optional_depth -= 1
            for child in node.orelse:
                self.visit(child)
        else:
            self.generic_visit(node)


def _parse_imports(path: Path) -> list[tuple[str, bool]]:
    with tokenize.open(path) as stream:
        source = stream.read()
    tree = ast.parse(source, filename=str(path))
    visitor = _ImportVisitor()
    visitor.visit(tree)
    return visitor.found


def _resolve(
    import_name: str,
    custom_map: Mapping[str, str],
    declared: Mapping[str, list[str]],
    installed: Mapping[str, list[str]],
    installed_names: Collection[str] = frozenset(),
) -> _Resolved:
    if import_name in custom_map:
        return _Resolved(normalize_name(custom_map[import_name]), "config")
    if import_name in IMPORT_TO_DISTRIBUTION:
        return _Resolved(normalize_name(IMPORT_TO_DISTRIBUTION[import_name]), "builtin")

    normalized = normalize_name(import_name)
    if normalized in declared:
        return _Resolved(normalized, "declared")

    candidates = installed.get(import_name) or []
    normalized_candidates = sorted({normalize_name(candidate) for candidate in candidates})
    if normalized_candidates:
        if len(normalized_candidates) == 1:
            return _Resolved(normalized_candidates[0], "installed")
        # PySide6 и другие namespace-пакеты состоят из нескольких дистрибутивов
        # (pyside6-essentials, pyside6-addons...), но у umbrella-дистрибутива
        # имя совпадает с модулем - предпочитаем его
        if normalized in normalized_candidates or normalized in installed_names:
            return _Resolved(normalized, "installed")
        declared_candidates = [candidate for candidate in normalized_candidates if candidate in declared]
        if declared_candidates:
            return _Resolved(declared_candidates[0], "installed")
        return _Resolved(None, "ambiguous", normalized_candidates)

    if normalized in installed_names:
        return _Resolved(normalized, "installed")
    return _Resolved(normalized, "assumed")


def analyze(
    root: Path,
    conf: Mapping,
    *,
    paths: Sequence[Path] = (),
    extra_map: Mapping[str, str] | None = None,
) -> dict:
    """Собрать отчёт: что импортируется, какие пакеты объявлены и чего не хватает.
    Возвращает словарь, пригодный для JSON-сериализации."""

    pyproject_path = root / "pyproject.toml"
    if not pyproject_path.is_file():
        raise ValueError(f"Не найден {pyproject_path}")
    try:
        with pyproject_path.open("rb") as stream:
            pyproject = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать {pyproject_path}: {exc}") from exc

    declared, dynamic = declared_dependencies(pyproject)
    config = _config_section(conf)
    custom_map = {**config["import_map"], **(extra_map or {})}
    ignored = set(config["ignore"])
    config_excludes = [Path(item.replace("\\", "/")).as_posix().strip("/") for item in config["exclude"]]
    config_excludes = [item for item in config_excludes if item and item != "."]

    eligible = _eligible_files(root, config_excludes)
    selected = _explicit_files(root, paths) if paths else eligible
    local_names = _local_names(root, eligible, conf)

    usages: dict[str, _Usage] = {}
    skipped: list[dict[str, str]] = []
    scanned: list[str] = []
    for path in selected:
        relative = _relative(path, root)
        try:
            found = _parse_imports(path)
        except (SyntaxError, UnicodeDecodeError, OSError, LookupError, ValueError) as exc:
            skipped.append({"file": relative, "error": f"{type(exc).__name__}: {exc}"})
            continue
        scanned.append(relative)
        for name, optional in found:
            if name in _STDLIB_MODULES or name in local_names or name in ignored:
                continue
            usages.setdefault(name, _Usage()).add(relative, optional)

    installed = _package_distributions()
    installed_names = _installed_distribution_names()
    grouped: dict[str, dict] = {}
    mapped: list[dict] = []
    ambiguous: list[dict] = []
    for name in sorted(usages):
        usage = usages[name]
        files = sorted(usage.files)
        resolved = _resolve(name, custom_map, declared, installed, installed_names)
        if resolved.package is None:
            ambiguous.append({"import": name, "candidates": resolved.candidates, "files": files})
            continue
        mapped.append(
            {
                "import": name,
                "package": resolved.package,
                "source": resolved.source,
                "optional": not usage.required,
                "files": files,
            }
        )
        group = grouped.setdefault(
            resolved.package, {"imports": [], "files": set(), "required": False, "sources": set()}
        )
        group["imports"].append(name)
        group["files"].update(files)
        group["required"] = group["required"] or usage.required
        group["sources"].add(resolved.source)

    missing: list[dict] = []
    optional_missing: list[dict] = []
    used_declared: set[str] = set()
    for package in sorted(grouped):
        group = grouped[package]
        item = {
            "package": package,
            "imports": sorted(group["imports"]),
            "files": sorted(group["files"]),
        }
        if package in declared:
            used_declared.add(package)
            continue
        if group["required"]:
            missing.append(item)
        else:
            optional_missing.append(item)

    unused = sorted(set(declared) - used_declared)
    return {
        "root": str(root),
        "scanned": sorted(scanned),
        "scanned_count": len(scanned),
        "skipped": skipped,
        "mapped": mapped,
        "missing": missing,
        "optional_missing": optional_missing,
        "ambiguous": ambiguous,
        "unused": unused,
        "declared": declared,
        "dynamic_dependencies": dynamic,
        "ignored": sorted(ignored),
    }


def _parse_cli_maps(values: Sequence[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values:
        module, separator, package = value.partition("=")
        module, package = module.strip(), package.strip()
        if not separator or not module or not package or not module.isidentifier():
            raise ValueError(f"Ожидается соответствие МОДУЛЬ=ПАКЕТ, например PIL=Pillow, получено: {value!r}")
        result[module] = package
    return result


def _format_files(files: Sequence[str], limit: int = 3) -> str:
    if len(files) <= limit:
        return ", ".join(files)
    return ", ".join(files[:limit]) + f" и ещё {len(files) - limit}"


def run_deps(args) -> int:
    "выполнить команду puskra deps; вернуть код выхода (1 - есть незакрытые импорты)"

    root = Path(_core.proj_conf["project_dir"])
    try:
        extra_map = _parse_cli_maps(args.maps or [])
        report = analyze(root, _core.proj_conf, paths=args.paths or [], extra_map=extra_map)
    except ValueError as exc:
        shell.print(str(exc), shell.palette.BIRed, shell.fillers.warning)
        return 1

    if getattr(args, "json", False):
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        return 1 if report["missing"] or report["ambiguous"] else 0

    if args.verbose:
        shell.print(f"Проверено файлов: {report['scanned_count']}", shell.palette.IBlue)
        for item in report["scanned"]:
            shell.print(f"  {item}", shell.palette.IBlue)
        shell.print("Сопоставление импортов:", shell.palette.IBlue)
        for item in report["mapped"]:
            suffix = " (необязательный)" if item["optional"] else ""
            shell.print(
                f"  {item['import']} -> {item['package']} [{item['source']}]{suffix}: {_format_files(item['files'])}",
                shell.palette.IBlue,
            )

    for item in report["skipped"]:
        shell.print(
            f"Не удалось разобрать {item['file']}: {item['error']}",
            shell.palette.BIYellow,
            shell.fillers.warning,
        )
    if report["dynamic_dependencies"]:
        shell.print(
            'В [project] указано dynamic = ["dependencies"] — проверка объявленных зависимостей может быть неполной',
            shell.palette.BIYellow,
            shell.fillers.warning,
        )

    if report["missing"]:
        shell.print("Не хватает зависимостей в pyproject.toml:", shell.palette.BIRed, shell.fillers.warning)
        for item in report["missing"]:
            shell.print(
                f"  {item['package']} <- {', '.join(item['imports'])} ({_format_files(item['files'])})",
                shell.palette.BIRed,
            )
        packages = " ".join(item["package"] for item in report["missing"])
        shell.print(f"Добавь их в [project].dependencies или выполни: uv add {packages}", shell.palette.BIYellow)
    elif not report["ambiguous"]:
        total = len(report["mapped"])
        shell.print(
            f"Зависимости в порядке: все сторонние импорты объявлены ({total})",
            shell.palette.BIGreen,
            shell.fillers.caption,
        )

    if report["optional_missing"]:
        shell.print("Необязательные импорты без объявленной зависимости (не ошибка):", shell.palette.BIYellow)
        for item in report["optional_missing"]:
            shell.print(
                f"  {item['package']} <- {', '.join(item['imports'])} ({_format_files(item['files'])})",
                shell.palette.BIYellow,
            )
    if report["ambiguous"]:
        shell.print("Не удалось однозначно сопоставить импорты с пакетами:", shell.palette.BIRed, shell.fillers.warning)
        for item in report["ambiguous"]:
            candidates = ", ".join(item["candidates"])
            shell.print(
                f"  {item['import']} -> кандидаты: {candidates} ({_format_files(item['files'])})",
                shell.palette.BIRed,
            )
        shell.print(
            "Укажи соответствие в [tool.puskra.deps].import_map или через --map МОДУЛЬ=ПАКЕТ",
            shell.palette.BIYellow,
        )
    if args.unused and report["unused"]:
        shell.print("Объявлены, но не найдены в импортах (могут вызываться динамически):", shell.palette.BIYellow)
        shell.print(f"  {', '.join(report['unused'])}", shell.palette.BIYellow)

    return 1 if report["missing"] or report["ambiguous"] else 0
