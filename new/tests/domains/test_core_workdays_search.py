"""영업일 · 검색 조건의 옛 이름과 새 이름은 모듈 하나를 가리킨다.

몸이 두 벌이면 공휴일 기억이나 검색용 칸 확인 값이 갈린다.
"""
from __future__ import annotations

import importlib

import pytest

from foms.core import workdays

PAIRS = (
    ("foms.services.common.business_calendar", "foms.core.workdays"),
    ("foms.services.request_utils", "foms.core.search.words"),
    ("foms.services.phone_search", "foms.core.search.phone"),
    ("foms.services.erp_dashboard_search", "foms.core.search.orders"),
    ("foms.services.erp_search_text_column", "foms.core.search.text_column"),
)


@pytest.mark.parametrize(("old", "new"), PAIRS)
def test_old_name_and_new_name_are_one_module(old: str, new: str) -> None:
    assert importlib.import_module(old) is importlib.import_module(new)


def test_holiday_files_are_read_from_the_repository_data_folder() -> None:
    """파일 자리가 바뀌어도 공휴일 표는 저장소의 ``data/`` 에서 읽는다."""
    assert (workdays.DATA_DIR.parent / "pyproject.toml").is_file()
    assert workdays.DATA_DIR.name == "data"
