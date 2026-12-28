"""처음 값을 파일에서 읽는 길, 첫 줄을 둘이 함께 만드는 때, 요청 밖에서 읽는 길을 옛 코드와 견준다."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import wdcalculator_db
from foms.api.wdcalculator import blueprint as old
from foms.areas.estimate_catalog.queries import settings as new
from foms.areas.estimate_catalog.queries import worker_read
from foms.services.wdcalculator import catalog as old_catalog
from wdcalculator_models import WDCalculatorProductSettings

LOADS = ["load_products", "load_additional_option_categories", "load_notes_categories", "load_spec_field_presets"]
SAVES = ["save_products", "save_additional_option_categories", "save_notes_categories", "save_spec_field_presets"]


@pytest.fixture()
def request_open(app, wdcalculator_settings_env) -> Any:
    """요청이 하나 들어온 때."""
    with app.test_request_context():
        yield wdcalculator_settings_env


def _all(module: Any) -> str:
    return json.dumps([getattr(module, name)() for name in LOADS], ensure_ascii=False)


def _write_all(files: dict[str, Path], raw: bytes | None) -> None:
    for path in files.values():
        path.unlink() if raw is None else path.write_bytes(raw)


@pytest.mark.parametrize("raw", [
    json.dumps({"products": [{"name": "장롱"}], "categories": [{"name": "묶음", "options": [{"name": "가"}]}],
                "spec_field_presets": {"color": ["흰색"]}}, ensure_ascii=False).encode("cp949"),
    b"{ broken", b"[]", b"{}", None,
], ids=["cp949", "broken", "list", "empty", "missing"])
def test_first_values_come_from_the_files(request_open, raw: bytes | None) -> None:
    _write_all(request_open, raw)
    assert _all(new) == _all(old)


@pytest.mark.parametrize("name", SAVES)
@pytest.mark.parametrize("module", [old, new], ids=["old", "new"])
def test_two_people_making_the_first_row_leave_one_row(request_open, monkeypatch, module: Any, name: str) -> None:
    """내가 읽은 뒤 저장하기 전에 남이 첫 줄을 만들면, 그 줄에 내 것만 다시 적는다."""
    session = wdcalculator_db.get_wdcalculator_db()
    commit = session.commit

    def commit_after_the_other() -> None:
        monkeypatch.setattr(session, "commit", commit)
        with session.no_autoflush:
            mine = list(session.new)
            for row in mine:
                session.expunge(row)
            session.add(WDCalculatorProductSettings(id=1, products=[{"id": 8, "name": "남의 것"}],
                                                    additional_options=[], notes_categories=[], spec_field_presets={}))
            commit()
            session.expunge_all()
            session.add_all(mine)
        commit()

    monkeypatch.setattr(session, "commit", commit_after_the_other)
    sent = {"color": [{"id": 1, "name": "내 것"}]} if "preset" in name else [{"id": 3, "name": "내 것", "options": []}]
    assert getattr(module, name)(sent) is True
    row, = session.query(WDCalculatorProductSettings).all()
    column = {"save_products": "products", "save_additional_option_categories": "additional_options",
              "save_notes_categories": "notes_categories", "save_spec_field_presets": "spec_field_presets"}[name]
    assert "내 것" in json.dumps(getattr(row, column), ensure_ascii=False)
    if name != "save_products":
        assert row.products == [{"id": 8, "name": "남의 것"}]


@pytest.mark.parametrize("stored", [
    None,
    {"products": [{"id": 1, "name": "라홈장"}, "줄 아님"], "additional_options": [{"id": 1}, 3]},
    {"products": [], "additional_options": []},
], ids=["no-row", "row", "empty-row"])
def test_worker_reads_the_same_catalog(request_open, stored: dict[str, Any] | None) -> None:
    session = wdcalculator_db.get_wdcalculator_db()
    if stored:
        session.add(WDCalculatorProductSettings(id=1, notes_categories=[], spec_field_presets={}, **stored))
        session.commit()
    for given in (None, session):
        before, after = old_catalog.read_catalog(given), worker_read.read_catalog(given)
        assert vars(after) == vars(before)
        assert after.products_of() == before.products_of()


def test_worker_survives_a_missing_file(tmp_path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{ broken", encoding="utf-8")
    assert worker_read._seed(tmp_path / "none.json", "products") == []
    assert worker_read._seed(broken, "products") == []
