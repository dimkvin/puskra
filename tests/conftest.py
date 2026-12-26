"""
Тесты puskra проверяют ИМЕННО тот код, что лежит рядом с ними, - как бы
репозиторий ни был подключён: git-сабмодулем в чужом проекте (tools/puskra),
отдельным клоном под любым именем папки или pip-установкой. Поэтому пакет грузится
из папки над tests/ под именем puskra - и тесты импортируют `from puskra import ...`,
не зная, где они лежат и стоит ли в окружении ещё какой-нибудь puskra.

Запуск: `python -m pytest tests` из корня puskra (нужен только pytest; тесты
скриншота - ещё и PySide6, без него пропускаются).
"""

import importlib.util
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1]


def _load_package_under_test():
    already = sys.modules.get("puskra")
    if already is not None and Path(getattr(already, "__file__", "") or "").resolve().parent == PACKAGE_DIR:
        return

    spec = importlib.util.spec_from_file_location(
        "puskra", PACKAGE_DIR / "__init__.py", submodule_search_locations=[str(PACKAGE_DIR)]
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["puskra"] = module
    spec.loader.exec_module(module)


_load_package_under_test()
