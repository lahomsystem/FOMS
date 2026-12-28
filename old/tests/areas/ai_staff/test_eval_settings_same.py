"""평가 설정을 읽고 거르는 답이 옛 자리와 새 자리에서 같다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import update

from db import db_session
from foms.areas.ai_staff.service.evals import settings as new
from foms.services.ai_staff import evals_settings as old
from models import SystemSetting

GOOD = {"cap_usd": "5", "past_size": 3, "risk_size": 2, "past_target_pct": 50, "repeats": 2, "fixed_ids": [4, 9],
        "fixed_at": "2026-12-01T00:00:00", "excluded_ids": [9], "keep_ids": [1], "added_ids": [7]}

SAVED: dict[str, tuple[Any, bool]] = {
    "모두 바름": (GOOD, True),
    "빈 줄": ({}, False),
    "사전이 아님": ([1], False),
    "돈만 있음": ({"cap_usd": "5"}, False),
    "문제 수만 있음": ({"past_size": 3}, False),
    "한 묶음만 있음": ({"cap_usd": "5", "risk_size": 1}, True),
    "돈이 참거짓": ({**GOOD, "cap_usd": True}, False),
    "돈이 음수": ({**GOOD, "cap_usd": "-1"}, False),
    "수가 참거짓": ({**GOOD, "past_size": True}, False),
    "수가 글": ({**GOOD, "risk_size": "2"}, False),
    "되풀이가 0": ({**GOOD, "repeats": 0}, False),
    "고정 번호가 글": ({**GOOD, "fixed_ids": "4"}, False),
    "뺀 번호에 0": ({**GOOD, "excluded_ids": [0]}, False),
    "남길 번호가 글": ({**GOOD, "keep_ids": ["1"]}, False),
    "덧붙인 번호가 글": ({**GOOD, "added_ids": ["7"]}, False),
    "덧붙인 번호가 넘침": ({**GOOD, "added_ids": list(range(1, 60))}, True),
    "고정한 때가 수": ({**GOOD, "fixed_at": 3}, False),
}

BODIES: dict[str, Any] = {
    "바름": {"cap_usd": "2.5", "past_size": 0, "repeats": 3},
    "빈 본문": {},
    "사전이 아님": [1],
    "되풀이가 0": {"repeats": 0},
    "돈이 참거짓": {"cap_usd": True, "past_size": 1},
    "수가 참거짓": {"past_size": True, "risk_size": False},
    "모르는 칸이 김": {"가" * 30: 1},
    "칸 이름이 수": {12345: 1, "past_size": 101},
}


def _read(module: Any) -> tuple[Any, bool]:
    found = module.read_eval_settings(db_session)
    return found.as_dict(), found.ready


def _parsed(module: Any, body: Any) -> Any:
    try:
        return module.parse_settings(body)
    except module.EvalError as refused:
        return refused.code, refused.fields


@pytest.mark.parametrize("name", SAVED)
def test_saved_settings_read_the_same(app, name: str) -> None:
    value, ready = SAVED[name]
    db_session.add(SystemSetting(setting_key=old.SETTINGS_KEY, setting_value=value))
    db_session.commit()
    before = _read(old)
    assert _read(new) == before
    assert before[1] is ready


def test_no_saved_line_reads_the_same(app) -> None:
    assert _read(new) == _read(old) == (old.EvalSettings().as_dict(), False)


def test_a_line_already_in_hand_is_read_again(app) -> None:
    """다른 곳에서 막 고친 값도 바로 본다."""
    held = SystemSetting(setting_key=old.SETTINGS_KEY, setting_value=GOOD)
    db_session.add(held)
    db_session.commit()
    assert held.setting_value["cap_usd"] == "5"
    db_session.execute(update(SystemSetting).where(SystemSetting.setting_key == old.SETTINGS_KEY)
                       .values(setting_value={**GOOD, "cap_usd": "8"}).execution_options(synchronize_session=False))
    assert _read(new)[0]["cap_usd"] == "8"


@pytest.mark.parametrize("name", BODIES)
def test_typed_settings_are_checked_the_same(name: str) -> None:
    assert _parsed(new, BODIES[name]) == _parsed(old, BODIES[name])
