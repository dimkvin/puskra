"""Подготовка релиза, проверка индекса и отдельный шаг загрузки."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from packaging.utils import canonicalize_name, parse_sdist_filename, parse_wheel_filename
from packaging.version import Version

from . import _env, _uv
from ._console import mask_secrets, strip_ansi

INDEXES = {
    "TestPyPI": ("https://test.pypi.org", "https://test.pypi.org/legacy/"),
    "PyPI": ("https://pypi.org", "https://upload.pypi.org/legacy/"),
}
PYTHON = [sys.executable, "-I", "-m"]


def validate_token(token):
    if not token.startswith("pypi-") or len(token) <= 5 or any(c.isspace() for c in token):
        raise ValueError("Нужен API-токен выбранного индекса с префиксом pypi-.")


def upload_failure(output, code):
    """Only return known diagnostics and a numeric status, never a server echo or a credential."""
    text = " ".join(strip_ansi(output).lower().split())
    match = re.search(r"(?:httperror:\s*|http/\d(?:\.\d)?[\"']?\s+|http\s+)([45]\d\d)\b", text)
    status = int(match[1]) if match else None
    prefix = f"Twine: HTTP {status}" if status else f"Twine: код выхода {code}"
    reasons = (
        (("file already exists", "already been used", "filename has already", "cannot be reused"),
         "Имя файла уже использовано. Сверь файлы на шаге 07."),
        (("too similar", "why-isnt-my-desired-project-name-available"),
         "Имя слишком похоже на другой проект. При сравнении PyPI убирает дефисы, точки и подчёркивания."),
        (("prohibited", "isn't allowed.", "not allowed to use", "reserved name"),
         "Индекс не разрешает это имя проекта. Проверь правила названий."),
        (("verified email", "verified primary email", "verify your email", "unverified email"),
         "Подтверди почту в аккаунте выбранного индекса."),
        (("not allowed to upload", "isn't allowed to upload", "not authorized to upload", "does not have permission"),
         "У аккаунта или токена нет прав на этот проект."),
        (("invalid or non-existent authentication", "invalid api token", "invalid token"),
         "Индекс отклонил токен. Проверь, что он выдан на выбранном сайте и скопирован полностью."),
        (("description failed to render",), "Индекс не смог отобразить README. Проверь разметку и тип документа."),
        (("invaliddistribution", "invalid metadata", "invalid classifier", "invalid value for"),
         "Ошибка метаданных пакета. Проверь pyproject.toml и классификаторы."),
        (("certificate_verify_failed", "sslerror"), "Ошибка TLS. Проверь системное время и сертификаты."),
        (("proxyerror",), "Не удалось подключиться через прокси."),
        (("timed out", "timeouterror", "readtimeout", "connecttimeout"), "Истекло время ожидания ответа."),
        (("connectionerror", "nameresolutionerror", "failed to establish"), "Проверь сеть и DNS."),
    )
    reason = next((hint for patterns, hint in reasons if any(p in text for p in patterns)), None)
    if not reason:
        reason = {
            400: "Индекс не принял пакет. Проверь имя, версию и метаданные.",
            401: "Проверь токен выбранного индекса.",
            403: "Доступ запрещён. Проверь индекс, права токена и подтверждение почты.",
            409: "Конфликт версии. Проверь файлы на шаге 07.",
            413: "Превышен допустимый размер файла.",
            429: "Слишком много запросов. Подожди перед повтором.",
        }.get(status, "Ошибка сервера индекса." if status and status >= 500 else "Загрузка не подтверждена.")
    return f"{prefix}. {reason}"


@dataclass(frozen=True)
class Artifact:
    path: Path
    digest: str
    size: int
    members: tuple[str, ...]
    warnings: tuple[str, ...]


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_archive(path: Path) -> Artifact:
    """Читаем только оглавление: даже подозрительные пути не распаковываются."""
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            members = archive.namelist()
    else:
        with tarfile.open(path, "r:gz") as archive:
            members = [item.name for item in archive if not item.isdir()]
    warnings = []
    for member in members:
        p = PurePosixPath(member.replace("\\", "/").lower())
        if (p.is_absolute() or ".." in p.parts or p.name.startswith(".env")
                or p.name in {".pypirc", ".netrc", "id_rsa", "id_ed25519", "credentials.json"}
                or p.suffix in {".key", ".pem", ".p12", ".pfx"} or ".git" in p.parts):
            warnings.append(member)
    if not any(PurePosixPath(name).name.lower().startswith(("license", "copying")) for name in members):
        warnings.append("Нет файла LICENSE или COPYING")
    return Artifact(path, sha256(path), path.stat().st_size, tuple(sorted(members)), tuple(warnings))


class Release:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.project = tomllib.loads((self.root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
        self.name = canonicalize_name(self.project.get("name", ""), validate=True)
        self.version = str(Version(self.project.get("version", "")))
        self.files = ()
        self.checked = self.tested = False
        self.directory = None
        self.log = []

    def readme(self):
        entry = self.project.get("readme", "")
        if isinstance(entry, dict):
            if "text" in entry:
                return entry["text"]
            entry = entry.get("file", "")
        if not entry:
            return "В [project] не указан readme."
        path = (self.root / entry).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("README находится вне проекта.")
        return path.read_text(encoding="utf-8")

    def command(self, args, *, token=None, cwd=None):
        # Не наследуем адреса репозиториев и учётные данные из настроек Twine.
        env = {k: v for k, v in os.environ.items() if not k.startswith("TWINE_")}
        if token:
            # Keep long server diagnostics intact for the local allow-list matcher.
            env.update(TWINE_USERNAME="__token__", TWINE_PASSWORD=token, COLUMNS="512")
        self.log.append(mask_secrets(" ".join(map(str, args))))
        result = subprocess.run(args, cwd=cwd or self.root, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if token:
            # Не сохраняем исходный вывод: он может содержать даже разбитый на строки секрет.
            if result.returncode:
                problem = upload_failure(result.stdout, result.returncode)
                self.log.append(problem + " Перед повторной отправкой проверь файлы на сайте.")
                raise RuntimeError(problem)
            self.log.append("Twine: отправка завершена. Нужна сверка SHA-256.")
            return
        output = mask_secrets(strip_ansi(result.stdout))[-8000:]
        self.log.append(output)
        if result.returncode:
            raise RuntimeError(output[-1500:] or f"Ошибка команды: {result.returncode}")

    def uv(self):
        executable = _uv.find_uv(self.root)
        if not executable:
            if os.environ.get(_uv.PATH_ENV):
                raise ValueError("Проверь PYENCASE_UV: указанный uv не запускается.")
            if os.getenv("UV_OFFLINE", "").lower() in ("1", "true", "yes"):
                raise ValueError("Автономный режим: укажи путь к uv в PYENCASE_UV.")
            executable = _uv.install_uv(self.root)
        return str(Path(shutil.which(executable) or executable).absolute())

    def build(self):
        self.files = ()
        self.checked = self.tested = False
        if not (self.root / "pyproject.toml").is_file():
            raise ValueError("Исчез pyproject.toml. Проверь каталог проекта.")
        uv = self.uv()
        self.directory = Path(tempfile.mkdtemp(prefix="pyencase-dist-"))
        self.command([uv, "build", "--managed-python", "--out-dir", self.directory, self.root])
        files = []
        for suffix, parse in (("*.whl", parse_wheel_filename), ("*.tar.gz", parse_sdist_filename)):
            paths = list(self.directory.glob(suffix))
            if len(paths) != 1 or paths[0].is_symlink():
                raise ValueError(f"Ожидается ровно один файл {suffix}")
            path = paths[0]
            name, version, *_ = parse(path.name)
            if name != self.name or version != Version(self.version):
                raise ValueError(f"Имя или версия не совпадает с pyproject.toml: {path.name}")
            files.append(inspect_archive(path))
        self.files = tuple(files)

    def verified_paths(self):
        if len(self.files) != 2:
            raise ValueError("Сначала собери пакет.")
        for file in self.files:
            if file.path.is_symlink() or sha256(file.path) != file.digest:
                raise ValueError("Архив изменился после сборки. Собери заново.")
        return [file.path for file in self.files]

    def check(self):
        self.checked = self.tested = False
        self.command([*PYTHON, "twine", "check", "--strict", *self.verified_paths()])
        if any(f.warnings for f in self.files):
            raise ValueError("Проверь предупреждения в составе архивов и пересобери пакет.")
        self.checked = True

    def test(self):
        self.tested = False
        if not self.checked:
            raise ValueError("Нужна проверка Twine.")
        wheel = self.verified_paths()[0]
        with tempfile.TemporaryDirectory(prefix="pyencase-test-") as tmp:
            venv = Path(tmp) / "venv"
            python = _env.venv_python(venv)
            uv = self.uv()
            self.command([uv, "venv", "--managed-python", venv])
            self.command([uv, "pip", "install", "--link-mode", "copy", "--python", python, wheel], cwd=tmp)
            self.command([uv, "pip", "check", "--python", python], cwd=tmp)
            self.command([python, "-I", "-c",
                          "import sys,importlib.metadata as m; d=m.distribution(sys.argv[1]); "
                          "d.version==sys.argv[2] or sys.exit('Version mismatch'); "
                          "[e.load() for e in d.entry_points if e.group=='console_scripts']; print(d.version)",
                          self.name, self.version], cwd=tmp)
        self.tested = True

    def url(self, index):
        return f"{INDEXES[index][0]}/project/{self.name}/{self.version}/"

    def lookup(self, index, *, verify=False):
        base = INDEXES[index][0]
        suffix = f"/{self.version}" if verify else ""
        try:
            with urllib.request.urlopen(f"{base}/pypi/{self.name}{suffix}/json", timeout=12) as response:
                data = json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404 and not verify:
                return "Имя не найдено. Только индекс при загрузке решит, доступно ли оно."
            raise
        if not verify:
            if self.version in data["releases"]:
                return "Эта версия уже есть. Проверь файлы на сайте перед отправкой."
            return "Имя уже используется. Для выпуска нужны права на этот проект."
        remote = {f["filename"]: f["digests"]["sha256"] for f in data["urls"]}
        if not self.files or any(remote.get(f.path.name) != f.digest for f in self.files):
            raise ValueError("Индекс пока не подтвердил оба SHA-256. Повтори проверку, не загрузку.")
        return "Оба SHA-256 совпали с индексом."

    def confirmation(self, index):
        return f"{index} {self.name}=={self.version}"

    def upload(self, index, confirmation, token):
        if not self.checked or not self.tested or confirmation != self.confirmation(index):
            raise ValueError("Пройди проверку и тест, затем введи точную строку подтверждения.")
        validate_token(token)
        self.command([*PYTHON, "twine", "upload", "--non-interactive", "--disable-progress-bar", "--verbose",
                      "--config-file", os.devnull, "--repository-url", INDEXES[index][1],
                      *self.verified_paths()], token=token)
