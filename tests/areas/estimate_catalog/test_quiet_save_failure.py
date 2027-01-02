"""단가표 저장이 DB 에서 실패할 때 옛 코드와 같은 답 · 같은 줄 · 같은 기록을 내는지 견준다."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError

from db import db_session
from models import AccessLog, SecurityLog
from tests.areas.estimate_catalog.test_same_as_before import (
    NOTES, OPTIONS, PRESETS, PRICES, PRODUCTS, _logs, _stored,
)
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import WDCalculatorProductSettings

SEED = [
    (PRODUCTS, {"name": "붙박이장", "category": "가", **PRICES}),
    (OPTIONS, {"name": "서랍", "options": [{"name": "2단", "price": 1}]}),
    (NOTES, {"name": "배송", "options": [{"name": "오전"}]}),
    (PRESETS, {"field": "color", "name": "월넛"}),
]
FAILING = [
    ("POST", PRODUCTS, {"name": "신발장", "category": "", **PRICES}), ("DELETE", f"{PRODUCTS}/1", None),
    ("POST", OPTIONS, {"name": "거울"}), ("DELETE", f"{OPTIONS}/1", None),
    ("POST", f"{OPTIONS}/1/options", {"name": "3단", "price": 2}), ("DELETE", f"{OPTIONS}/1/options/1000", None),
    ("POST", NOTES, {"name": "설치"}), ("DELETE", f"{NOTES}/1", None),
    ("POST", f"{NOTES}/1/options", {"name": "오후"}), ("DELETE", f"{NOTES}/1/options/0", None),
    ("POST", PRESETS, {"field": "color", "name": "아이보리"}), ("POST", PRESETS, {"field": "handle", "values": ["가"]}),
    ("DELETE", f"{PRESETS}/color/1", None),
]
ERRORS = {"다른 실패": RuntimeError("터짐"), "겹친 줄인데 줄이 없음": IntegrityError("INSERT", {}, Exception("겹침"))}


ALWAYS = 99


def _failing(error: Exception, times: int) -> Callable[[], None]:
    """처음 ``times`` 번만 실패하고 그다음부터는 진짜로 저장한다."""
    commit, left = wd_calculator_session.commit, [times]

    def fail() -> None:
        if left[0]:
            left[0] -= 1
            raise error
        commit()

    return fail


def _run(client: Any, patch: pytest.MonkeyPatch, caplog: Any, error: Exception, seeded: bool,
         times: int) -> list[Any]:
    for session, model in ((wd_calculator_session, WDCalculatorProductSettings), (db_session, AccessLog),
                           (db_session, SecurityLog)):
        session.query(model).delete()
        session.commit()
    for path, body in SEED if seeded else []:
        assert client.post(path, json=body).get_json()["success"]

    seen: list[Any] = []
    for method, path, body in FAILING:
        patch.setattr(wd_calculator_session, "commit", _failing(error, times))
        caplog.clear()
        with caplog.at_level(logging.ERROR):
            response = client.open(path, method=method, **({"json": body} if body else {}))
        patch.undo()
        noted = [(r.levelname, r.getMessage()) for r in caplog.records if not r.name.startswith("sqlalchemy")]
        seen.append((method, path, response.status_code, response.get_data(as_text=True), noted, _stored()))
    return [*seen, _logs()]


@pytest.mark.parametrize("times", [ALWAYS, 1], ids=["늘 실패", "한 번만 실패"])
@pytest.mark.parametrize("seeded", [True, False], ids=["있는 줄", "빈 표"])
@pytest.mark.parametrize("name", list(ERRORS))
def test_same_refusals(wdcalculator_settings_env, login, modes, caplog, name: str, seeded: bool, times: int) -> None:
    with pytest.MonkeyPatch.context() as patch:
        old = _run(login, patch, caplog, ERRORS[name], seeded, times)
    modes["estimate_catalog"] = "all"
    with pytest.MonkeyPatch.context() as patch:
        new = _run(login, patch, caplog, ERRORS[name], seeded, times)
    for before, after in zip(old, new, strict=True):
        assert after == before
    saved = [json.loads(row[3])["success"] for row in new[:-1]]
    if seeded and (times == ALWAYS or name == "다른 실패"):
        assert saved == [False] * len(FAILING)
    if times == 1 and name != "다른 실패":
        assert saved[0] is seeded, "줄이 있으면 한 번 더 적고, 없으면 실패했다고 한다"
