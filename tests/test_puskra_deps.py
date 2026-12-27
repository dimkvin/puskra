import argparse
import json
from pathlib import Path

import pytest

from puskra import _bootstrap, _cli, _core, _deps


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _project(tmp_path: Path, pyproject: str, **conf) -> dict:
    _write(tmp_path / "pyproject.toml", pyproject)
    return {"project_dir": str(tmp_path), "src_path": "src", **conf}


def _no_installed(monkeypatch, distributions: dict[str, list[str]] | None = None, names: set[str] | None = None):
    monkeypatch.setattr(_deps, "_package_distributions", lambda: distributions or {})
    monkeypatch.setattr(_deps, "_installed_distribution_names", lambda: set(names or ()))


def _minimal(dependencies: list[str] | None = None, extra: str = "") -> str:
    deps = json.dumps(dependencies or [])
    return (
        "[project]\n"
        'name = "demo"\n'
        'version = "0.1.0"\n'
        f"dependencies = {deps}\n"
        f"{extra}"
    )


def test_imports_are_scanned_and_optional_contexts_marked(tmp_path, monkeypatch):
    conf = _project(tmp_path, _minimal(["requests>=2", "PyYAML"]), modname="myapp")
    _write(
        tmp_path / "src/myapp/app.py",
        "import os\n"
        "import requests\n"
        "from yaml import safe_load\n"
        "from .helper import thing\n"
        "from myapp.helper import other\n"
        "import imp, distutils\n"
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    import pandas\n"
        "import typing\n"
        "if typing.TYPE_CHECKING:\n"
        "    import polars\n"
        "try:\n"
        "    import pywin32_optional\n"
        "except ImportError:\n"
        "    pywin32_optional = None\n"
        "def load():\n"
        "    import importlib\n"
        "    return importlib.import_module('bs4')\n",
    )
    _write(tmp_path / "src/myapp/helper.py", "thing = other = 1\n")
    _no_installed(monkeypatch)

    report = _deps.analyze(tmp_path, conf)

    assert report["scanned_count"] == 2
    assert report["skipped"] == []
    by_import = {item["import"]: item for item in report["mapped"]}
    assert by_import["requests"]["package"] == "requests"
    assert by_import["yaml"] == {
        "import": "yaml",
        "package": "pyyaml",
        "source": "builtin",
        "optional": False,
        "files": ["src/myapp/app.py"],
    }
    assert by_import["bs4"]["package"] == "beautifulsoup4"
    assert by_import["bs4"]["optional"] is False
    assert by_import["pandas"]["optional"] is True
    assert by_import["pywin32_optional"]["optional"] is True
    assert "os" not in by_import and "typing" not in by_import
    assert "imp" not in by_import
    assert by_import["distutils"]["package"] == "setuptools"
    assert "helper" not in by_import and "myapp" not in by_import

    assert [item["package"] for item in report["missing"]] == ["beautifulsoup4", "setuptools"]
    assert [item["package"] for item in report["optional_missing"]] == ["pandas", "polars", "pywin32-optional"]
    assert report["ambiguous"] == []


def test_declared_dependencies_from_all_sections(tmp_path, monkeypatch):
    pyproject = (
        "[project]\n"
        'name = "demo"\n'
        'version = "0.1.0"\n'
        'dependencies = ["requests[security]>=2; python_version >= \'3.8\'", "pkg @ https://example.com/pkg.whl"]\n'
        "[project.optional-dependencies]\n"
        'dev = ["pytest>=8"]\n'
        "[dependency-groups]\n"
        'docs = ["sphinx", { include-group = "lint" }]\n'
        'lint = ["ruff"]\n'
    )
    conf = _project(tmp_path, pyproject)
    _write(
        tmp_path / "src/app.py",
        "import requests, pkg, pytest, sphinx, ruff, missing_lib\n",
    )
    _no_installed(monkeypatch)

    report = _deps.analyze(tmp_path, conf)

    declared = report["declared"]
    assert declared["requests"] == ["dependencies"]
    assert declared["pkg"] == ["dependencies"]
    assert declared["pytest"] == ["extra:dev"]
    assert declared["sphinx"] == ["group:docs"]
    assert declared["ruff"] == ["group:docs", "group:lint"]
    assert [item["package"] for item in report["missing"]] == ["missing-lib"]
    assert report["unused"] == []
    assert report["dynamic_dependencies"] is False

    _write(tmp_path / "pyproject.toml", '[project]\nname = "x"\nversion = "1"\ndynamic = ["dependencies"]\n')
    assert _deps.analyze(tmp_path, {"project_dir": str(tmp_path)})["dynamic_dependencies"] is True


def test_mapping_sources_and_ambiguity(tmp_path, monkeypatch):
    conf = _project(
        tmp_path,
        _minimal(["MyCustom", "Pillow", "chosen"]),
        deps={"import_map": {"custom": "MyCustom"}},
    )
    _write(
        tmp_path / "src/app.py",
        "import PIL, custom, cv2, unknown_mod, ambiguous_ok, ambiguous_bad\n",
    )
    _no_installed(
        monkeypatch,
        distributions={
            "PIL": ["Pillow"],
            "ambiguous_ok": ["chosen", "other"],
            "ambiguous_bad": ["foo-lib", "bar-lib"],
        },
    )

    report = _deps.analyze(tmp_path, conf, extra_map={"PIL": "OverridePillow"})

    mapped = {item["import"]: item for item in report["mapped"]}
    assert mapped["PIL"]["package"] == "overridepillow" and mapped["PIL"]["source"] == "config"
    assert mapped["custom"]["package"] == "mycustom" and mapped["custom"]["source"] == "config"
    assert mapped["cv2"]["package"] == "opencv-python" and mapped["cv2"]["source"] == "builtin"
    assert mapped["ambiguous_ok"]["package"] == "chosen" and mapped["ambiguous_ok"]["source"] == "installed"
    assert mapped["unknown_mod"] == {
        "import": "unknown_mod",
        "package": "unknown-mod",
        "source": "assumed",
        "optional": False,
        "files": ["src/app.py"],
    }
    assert [
        {"package": item["package"], "imports": item["imports"]} for item in report["missing"]
    ] == [
        {"package": "opencv-python", "imports": ["cv2"]},
        {"package": "overridepillow", "imports": ["PIL"]},
        {"package": "unknown-mod", "imports": ["unknown_mod"]},
    ]
    assert report["ambiguous"] == [
        {"import": "ambiguous_bad", "candidates": ["bar-lib", "foo-lib"], "files": ["src/app.py"]}
    ]


def test_umbrella_distribution_wins_over_namespace_parts(tmp_path, monkeypatch):
    conf = _project(tmp_path, _minimal())
    _write(tmp_path / "src/app.py", "from PySide6.QtWidgets import QApplication\nimport pyside6_extras\n")
    _no_installed(
        monkeypatch,
        distributions={
            "PySide6": ["PySide6_Addons", "PySide6_Essentials", "PySide6"],
            "pyside6_extras": ["pyside6-extras", "another-part"],
        },
        names={"pyside6", "pyside6-extras"},
    )

    report = _deps.analyze(tmp_path, conf)

    by_import = {item["import"]: item for item in report["mapped"]}
    assert by_import["PySide6"]["package"] == "pyside6"
    assert by_import["PySide6"]["source"] == "installed"
    assert by_import["pyside6_extras"]["package"] == "pyside6-extras"
    assert report["ambiguous"] == []
    assert [item["package"] for item in report["missing"]] == ["pyside6", "pyside6-extras"]


def test_ignored_and_excluded_sources_are_skipped(tmp_path, monkeypatch):
    conf = _project(
        tmp_path,
        _minimal(["requests"]),
        deps={"ignore": ["ignored_mod"], "exclude": ["legacy"]},
    )
    _write(tmp_path / "src/app.py", "import requests\nimport ignored_mod\n")
    _write(tmp_path / "legacy/old.py", "import missing_legacy\n")
    _write(tmp_path / ".venv/lib/site.py", "import missing_venv\n")
    _write(tmp_path / "output/gen.py", "import missing_output\n")
    _write(tmp_path / "nested/pyproject.toml", '[project]\nname = "nested"\nversion = "1"\n')
    _write(tmp_path / "nested/mod.py", "import missing_nested\n")
    _write(tmp_path / ".gitmodules", '[submodule "sub"]\n\tpath = sub\n\turl = https://example.com/sub.git\n')
    _write(tmp_path / "sub/mod.py", "import missing_sub\n")
    _no_installed(monkeypatch)

    report = _deps.analyze(tmp_path, conf)

    assert report["scanned"] == ["src/app.py"]
    assert report["missing"] == []
    assert report["optional_missing"] == []
    assert report["ignored"] == ["ignored_mod"]

    report_explicit = _deps.analyze(tmp_path, conf, paths=[Path("legacy/old.py")])
    assert report_explicit["scanned"] == ["legacy/old.py"]
    assert [item["package"] for item in report_explicit["missing"]] == ["missing-legacy"]

    with pytest.raises(ValueError, match="Путь не найден"):
        _deps.analyze(tmp_path, conf, paths=[Path("nope.py")])
    _write(tmp_path / "notes.txt", "hello")
    with pytest.raises(ValueError, match="Не Python-файл"):
        _deps.analyze(tmp_path, conf, paths=[Path("notes.txt")])


def test_syntax_error_is_reported_and_other_files_still_checked(tmp_path, monkeypatch):
    conf = _project(tmp_path, _minimal())
    _write(tmp_path / "src/bad.py", "def broken(:\n")
    _write(tmp_path / "src/good.py", "import requests\n")
    _no_installed(monkeypatch)

    report = _deps.analyze(tmp_path, conf)

    assert report["scanned"] == ["src/good.py"]
    assert [item["file"] for item in report["skipped"]] == ["src/bad.py"]
    assert report["skipped"][0]["error"].startswith("SyntaxError: ")
    assert [item["package"] for item in report["missing"]] == ["requests"]


def test_local_modules_are_not_dependencies(tmp_path, monkeypatch):
    conf = _project(tmp_path, _minimal(), modname="demo", run="main.py")
    _write(tmp_path / "main.py", "import helper\nimport package.sub\nimport scripts.tool\n")
    _write(tmp_path / "helper.py", "x = 1\n")
    _write(tmp_path / "package/__init__.py", "")
    _write(tmp_path / "package/sub.py", "")
    _write(tmp_path / "scripts/tool.py", "")
    _no_installed(monkeypatch)

    report = _deps.analyze(tmp_path, conf)

    assert report["mapped"] == []
    assert report["missing"] == []


def _args(**overrides) -> argparse.Namespace:
    base = {"paths": [], "maps": [], "unused": False, "verbose": False, "json": False}
    base.update(overrides)
    return argparse.Namespace(**base)


def test_run_deps_cli_output_and_exit_codes(tmp_path, monkeypatch, capfd):
    conf = _project(tmp_path, _minimal(["requests"]))
    _write(tmp_path / "src/app.py", "import requests\nimport PIL\nimport yaml\n")
    monkeypatch.setattr(_core, "proj_conf", conf)
    _no_installed(monkeypatch)

    assert _deps.run_deps(_args()) == 1
    out = capfd.readouterr().out
    assert "Pillow" not in out
    assert "pillow <- PIL" in out
    assert "pyyaml <- yaml" in out
    assert "uv add pillow pyyaml" in out

    _write(tmp_path / "pyproject.toml", _minimal(["requests", "Pillow", "PyYAML"]))
    assert _deps.run_deps(_args()) == 0
    out = capfd.readouterr().out
    assert "Зависимости в порядке" in out

    assert _deps.run_deps(_args(maps=["PIL=Different"])) == 1
    assert "different <- PIL" in capfd.readouterr().out

    assert _deps.run_deps(_args(maps=["bad"])) == 1
    assert "МОДУЛЬ=ПАКЕТ" in capfd.readouterr().out

    assert _deps.run_deps(_args(verbose=True)) == 0
    out = capfd.readouterr().out
    assert "Проверено файлов: 1" in out
    assert "src/app.py" in out and "PIL -> pillow [builtin]" in out

    assert _deps.run_deps(_args(json=True, verbose=True)) == 0
    out = capfd.readouterr().out
    report = json.loads(out)
    assert report["scanned"] == ["src/app.py"]
    assert report["missing"] == [] and report["scanned_count"] == 1


def test_run_deps_does_not_claim_success_when_mapping_is_ambiguous(tmp_path, monkeypatch, capfd):
    conf = _project(tmp_path, _minimal())
    _write(tmp_path / "src/app.py", "import ambiguous_mod\n")
    monkeypatch.setattr(_core, "proj_conf", conf)
    _no_installed(monkeypatch, distributions={"ambiguous_mod": ["part-one", "part-two"]})

    assert _deps.run_deps(_args()) == 1
    out = capfd.readouterr().out
    assert "Зависимости в порядке" not in out
    assert "ambiguous_mod -> кандидаты: part-one, part-two" in out


def test_run_deps_reports_unused_and_optional(tmp_path, monkeypatch, capfd):
    conf = _project(tmp_path, _minimal(["requests", "unused-pkg"]))
    _write(tmp_path / "src/app.py", "import requests\ntry:\n    import optional_lib\nexcept ImportError:\n    pass\n")
    monkeypatch.setattr(_core, "proj_conf", conf)
    _no_installed(monkeypatch)

    assert _deps.run_deps(_args(unused=True)) == 0
    out = capfd.readouterr().out
    assert "optional-lib <- optional_lib" in out
    assert "unused-pkg" in out
    assert "не найдены в импортах" in out


def test_deps_command_is_registered_and_needs_only_project():
    parser = _cli._build_arg_parser()
    parsed = parser.parse_args(["deps", "--path", "src", "--map", "PIL=Pillow", "--unused", "--json", "-v"])
    assert parsed.command == "deps"
    assert parsed.paths == [Path("src")] and parsed.maps == ["PIL=Pillow"]
    assert parsed.unused and parsed.json and parsed.verbose
    assert _bootstrap.COMMAND_LEVELS["deps"] == _bootstrap.LEVEL_PROJECT
