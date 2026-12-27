import io
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from puskra import _bootstrap
from puskra import install_puskra as wizard


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "Пример 1"
    root.mkdir()
    (root / "src").mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "prefs"))
    for key in ("PUSKRA_UV", "UV_PROJECT_ENVIRONMENT", "PUSKRA_NO_BOOTSTRAP"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    return root


def answers(monkeypatch, *values):
    responses = iter(values)
    monkeypatch.setattr("builtins.input", lambda prompt: next(responses))


def test_standalone_cancel_before_network_or_writes(project, tmp_path):
    script = tmp_path / "install_puskra.py"
    script.write_bytes(Path(wizard.__file__).read_bytes())
    result = subprocess.run([sys.executable, "-I", script, "--plain"], input=f"{project}\n\n\n\nn\n",
                            cwd=tmp_path, text=True, capture_output=True, timeout=10)
    assert result.returncode == 130
    assert str(project / "src") in result.stdout
    assert not (project / "pyproject.toml").exists()
    assert not wizard.settings_file(project).exists()


def test_first_install_and_repeat(project, tmp_path, monkeypatch):
    config = project / "pyproject.toml"
    original = b'[project]\r\nname = "hello"\r\nversion = "1"\r\n[tool.puskra] # keep\r\nrun = "main.py"\r\n'
    config.write_bytes(original)
    uv = tmp_path / "uv"
    uv.touch()
    tool = tmp_path / "puskra"
    env = project / "my env"
    commands = []
    monkeypatch.setattr(wizard, "find_uv", lambda folder: uv)
    monkeypatch.setattr(wizard, "tool_path", lambda executable: tool)

    def run(cmd, **kwargs):
        commands.append(cmd)
        if cmd[1] == "tool":
            tool.touch()
        else:
            assert cmd == [uv, "venv", "--managed-python", env]
            env.mkdir()
            (env / "pyvenv.cfg").touch()

    monkeypatch.setattr(subprocess, "run", run)
    args = ["--project", str(project), "--plain"]
    answers(monkeypatch, "", "my env", "my uv", "да")
    assert wizard.main(args) == 0
    assert commands[0] == [uv, "tool", "install", "--managed-python", "--python", "3.13", "puskra[tui]"]
    assert wizard.settings_file(project).with_suffix(".toml.bak").read_bytes() == original
    changed = config.read_bytes()
    assert changed.replace(b'src_path = "src"\r\n', b"") == original
    assert wizard.project_environment(project) == {"PUSKRA_UV": str(uv), "UV_PROJECT_ENVIRONMENT": str(env)}
    answers(monkeypatch, "y")
    assert wizard.main(args) == 0
    assert config.read_bytes() == changed and len(commands) == 2
    monkeypatch.chdir(project)
    monkeypatch.setenv("PUSKRA_UV", "manual")

    def check(package, argv):
        assert os.environ["PUSKRA_UV"] == "manual"
        assert os.environ["UV_PROJECT_ENVIRONMENT"] == str(env)
        return 0

    monkeypatch.setattr(_bootstrap, "_one_pass", check)
    assert _bootstrap.main("puskra", ["run"]) == 0
    assert "UV_PROJECT_ENVIRONMENT" not in os.environ


def test_toml_paths_skip_picker_and_cancel_before_execution(project, monkeypatch, capsys):
    config = project / "pyproject.toml"
    config.write_text('[project]\nname="app"\nversion="1"\n[tool.puskra]\n'
                      'src_path="src"\nuv_dir="cache"\nvenv_dir="env"\n')
    monkeypatch.setattr(wizard, "choose", lambda *args: pytest.fail("unexpected picker"))
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("unexpected execution"))
    answers(monkeypatch, "")
    assert wizard.main(["--project", str(project)]) == 130
    output = capsys.readouterr().out
    assert str(project / "env") in output and str(project / "cache") in output
    assert not wizard.settings_file(project).exists()


def test_new_config_and_nested_table(project):
    created = wizard.source_config(None, project, project / "src")
    assert tomllib.loads(created.decode())["tool"]["puskra"]["src_path"] == "src"
    nested = b'[project]\nname="hello"\nversion="1"\n[tool.puskra.nuitka]\nlto="no"'
    updated = wizard.source_config(nested, project, project)
    assert tomllib.loads(updated.decode())["tool"]["puskra"] == {"src_path": ".", "nuitka": {"lto": "no"}}
    assert wizard.source_config(updated, project, project / "src") == updated


def test_failed_venv_rolls_back_toml(project, monkeypatch):
    original = b'[project]\nname="app"\nversion="1"\n'
    config = project / "pyproject.toml"
    config.write_bytes(original)
    monkeypatch.setattr(wizard, "find_uv", lambda folder: Path(sys.executable))
    monkeypatch.setattr(wizard, "tool_path", lambda uv: Path(sys.executable))

    def fail(cmd, **kwargs):
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(subprocess, "run", fail)
    answers(monkeypatch, "", "", "", "yes")
    assert wizard.main(["--project", str(project), "--plain"]) == 1
    assert config.read_bytes() == original
    assert not wizard.settings_file(project).exists()


def test_reject_non_environment(project, monkeypatch):
    (project / "src" / "main.py").touch()
    answers(monkeypatch, "", "src", "")
    assert wizard.main(["--project", str(project), "--plain"]) == 1
    assert (project / "src" / "main.py").exists()


def test_corrupt_bootstrap_is_never_executed(tmp_path, monkeypatch):
    monkeypatch.delenv("UV_OFFLINE", raising=False)
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: io.BytesIO(b"bad"))
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected execution"))
    with pytest.raises(ValueError, match="SHA-256"):
        wizard.download_uv(tmp_path)
