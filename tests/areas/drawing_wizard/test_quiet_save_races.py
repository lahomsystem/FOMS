"""설정을 저장하다 겹쳤을 때의 답을 본다. 기록 번호가 겹치는 경우는 옛 코드와 견준다."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text

from db import db_session
from foms.core.settings import SettingConflictError
from foms.services import drawing_wizard_presets as old
from models import SystemSettingReceipt
from tests.areas.drawing_wizard import world

from foms.areas.drawing_wizard.service import bom_rules as new_rules  # isort: skip
from foms.areas.drawing_wizard.service import presets as new  # isort: skip

GOOD = [{"label": "지어낸 묶음", "text": "[SR] 60*2440"}]


def _taken_receipt_number(who: int) -> None:
    """다음 저장이 만들 처리 기록 번호를 남의 줄이 먼저 쓰게 한다."""
    db_session.add(SystemSettingReceipt(
        read_receipt_id=str(uuid.UUID(int=1)), actor_user_id=who, setting_key="other", policy_id="other",
        idempotency_key="먼저", request_hash="h", response_status=200, response_body={}, resulting_version=1,
        expires_at=world.NOW))
    db_session.commit()


@pytest.mark.parametrize("key", [None, "요청-9"])
def test_receipt_number_taken(app: Any, monkeypatch: pytest.MonkeyPatch, key: str | None) -> None:
    who = world.person().id
    _taken_receipt_number(who)

    def _save(code: Any) -> Any:
        # SQLite 는 저장 지점만 열면 거래가 시작되지 않아, 먼저 아무것도 안 바꾸는 고침으로 거래를 연다.
        db_session.execute(text("UPDATE system_setting_receipts SET policy_id = policy_id"))
        return code.update_wizard_presets(db_session, actor_user_id=who, payload=GOOD, if_match_version=0,
                                          idempotency_key=key, now=world.NOW)

    answer, _tables = world.same(monkeypatch, lambda: _save(old), lambda: _save(new))
    assert answer[0] == "IntegrityError"


def test_setting_made_by_another_in_between(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """잠그고 읽은 뒤 저장할 때 겹쳤다고 하면 판 번호가 다를 때와 같은 거절로 바꾼다."""
    def _late(*_a: Any, **_k: Any) -> Any:
        raise SettingConflictError(7)

    who = world.person().id
    monkeypatch.setattr(new_rules, "write_setting", _late)
    monkeypatch.setattr(new, "write_setting", _late)
    with pytest.raises(new_rules.BomRulesConflictError) as rules:
        new_rules.update_bom_rules(db_session, actor_user_id=who, payload={"rod_cut": 41}, if_match_version=0)
    db_session.rollback()
    with pytest.raises(new.WizardPresetConflictError) as presets:
        new.update_wizard_presets(db_session, actor_user_id=who, payload=GOOD, if_match_version=0)
    db_session.rollback()
    assert (rules.value.current_version, presets.value.current_version) == (7, 7)
