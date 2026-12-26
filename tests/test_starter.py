import subprocess
import sys
import tomllib

import pytest

from pyencase import _cli, _run


def test_init(tmp_path):
    root = tmp_path / "my-app"
    assert _cli.run_cli(["init", str(root)]) == 0
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert config["project"]["name"] == root.name
    assert "pyencase run" in (root / "README.md").read_text(encoding="utf-8")
    entry = _run.entrypoint(dict(config["tool"]["pyencase"], project_dir=root))
    assert b"my-app" in subprocess.check_output([sys.executable, "-X", "utf8", *entry])
    assert not (root / ".venv").exists()
    (root / "main.py").write_text("mine")
    assert _cli.run_cli(["init", str(root)]) == 1
    assert (root / "main.py").read_text() == "mine"


@pytest.mark.parametrize("name", ["bad name", "bad-", ".hidden"])
def test_invalid_project_name(tmp_path, name):
    assert _cli.run_cli(["init", str(tmp_path / name)]) == 1
    assert not (tmp_path / name).exists()
