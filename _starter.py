"""Минимальный проект для первого запуска через pyencase run."""

import re
from pathlib import Path


def create_project(directory: Path) -> None:
    name = directory.name
    if not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9._-]*[a-zA-Z0-9])?", name):
        raise ValueError("Укажи имя проекта латиницей, например my-app.")
    files = {
        "pyproject.toml": f'''[project]
name = "{name}"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[tool.uv]
package = false

[tool.pyencase]
run = "main.py"
''',
        "main.py": f'def main():\n    print("Привет, {name}!")\n\n\nif __name__ == "__main__":\n    main()\n',
        "README.md": f"# {name}\n\nЗапуск / Run: `pyencase run`\n\nТочка входа / Entry point: `main.py`\n",
        ".gitignore": ".venv/\n__pycache__/\noutput/\n",
    }
    directory.mkdir()
    for filename, content in files.items():
        with (directory / filename).open("x", encoding="utf-8") as stream:
            stream.write(content)
