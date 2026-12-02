import importlib.util
from collections.abc import Callable
from pathlib import Path

import pytest

_MIGRATION = (
    Path(__file__).resolve().parent.parent
    / "migrations"
    / "versions"
    / "5f1c2a9d7e44_student_first_last_name.py"
)


def _load_split() -> Callable[[str], tuple[str, str]]:
    spec = importlib.util.spec_from_file_location("student_first_last_name", _MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.split_full_name


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Ann Lee", ("Ann", "Lee")),
        ("Ann  Lee", ("Ann", "Lee")),
        ("Mary Ann Smith", ("Mary Ann", "Smith")),
        (" Cher ", ("Cher", "")),
        ("Ann\tLee", ("Ann", "Lee")),
        ("Juan de la Cruz", ("Juan de la", "Cruz")),
    ],
)
def test_split_full_name(name: str, expected: tuple[str, str]) -> None:
    assert _load_split()(name) == expected
