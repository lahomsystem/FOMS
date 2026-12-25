"""하루 돈 상한과 보내기 권한: 옛 함수와 새 함수에 같은 자료를 넣고 답과 저장된 줄을 견준다."""

from __future__ import annotations

import datetime
import importlib
from decimal import Decimal
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from itsdangerous import TimestampSigner

from db import db_session
from models import SideEffectWorkerHeartbeat, SystemSetting
from tests.areas.ai_staff.evals_pair import watched
from tests.areas.assistant.old_and_new import outcome
from tests.areas.assistant.saved_rows import start_over

OLD_SPEND = importlib.import_module("foms.services.cs_agent.brain_spend")
NEW_SPEND = importlib.import_module("foms.areas.assistant.service.ai.spend")
OLD_AUTH = importlib.import_module("foms.services.cs_agent.send_auth")
NEW_AUTH = importlib.import_module("foms.areas.assistant.service.send.auth")

NOW = datetime.datetime(2026, 9, 2, 3, 0, tzinfo=datetime.timezone.utc)
TODAY = {"date": "2026-09-02", "usd": "1.25", "reserved": "0.500000", "calls": 3}
SECRET = "시험에서만 쓰는 열쇠"  # noqa: S105 — 지어낸 값


@pytest.mark.parametrize("meta", [
    None, {}, [OLD_SPEND.HEARTBEAT_CAP_KEY], OLD_SPEND.HEARTBEAT_CAP_KEY,
    *({OLD_SPEND.HEARTBEAT_CAP_KEY: raw} for raw in ("3.5", 4, 0, "0", True, 2.5, None, "", "세 달러", "NaN", "Infinity", "-1", -1, [3])),
], ids=repr)
def test_the_worker_cap_is_read_the_same(app: Any, meta: Any) -> None:
    start_over()
    db_session.add(SideEffectWorkerHeartbeat(worker_kind=OLD_SPEND.WORKER_KIND_CS_LOOP, metadata_json=meta,
                                             last_heartbeat_at=datetime.datetime(2026, 9, 2, 2, 59)))
    db_session.commit()
    answer = outcome(OLD_SPEND.worker_daily_cap, db_session)
    assert answer[0] == "답"
    assert outcome(NEW_SPEND.worker_daily_cap, db_session) == answer


def test_no_heartbeat_is_the_same(app: Any) -> None:
    start_over()
    assert outcome(NEW_SPEND.worker_daily_cap, db_session) == outcome(OLD_SPEND.worker_daily_cap, db_session)


def spent(module: ModuleType, key: str, value: Any) -> list[Any]:
    """저장된 값 하나를 두고 돈 함수를 차례로 불러, 답 · 커밋과 되돌림 · 저장된 줄을 모은다."""
    start_over()
    if value is not None:
        db_session.add(SystemSetting(setting_key=key, setting_value=value, version=4))
        db_session.commit()
    found: list[Any] = []
    cap = Decimal("2")
    calls = (("today_spend", (), {}), ("spent_today", (), {}), ("check_budget", (), {"cap": Decimal("1.25")}),
             ("check_budget", (), {"cap": Decimal("1.26")}), ("reserve_spend", (Decimal("0.25"),), {"cap": cap}),
             ("reserve_spend", (Decimal("2.01"),), {"cap": cap}), ("settle_spend", (Decimal("0.25"), Decimal("0.1")), {}),
             ("settle_spend", (Decimal("9"), Decimal("0.0000001")), {}), ("add_spend", (Decimal("0.3"),), {}), ("today_spend", (), {}))
    with watched(OLD_SPEND, NEW_SPEND) as seen:
        for name, args, given in calls:
            answer = outcome(getattr(module, name), db_session, *args, now=NOW, key=key, **given)
            db_session.expire_all()
            row = db_session.get(SystemSetting, key)
            found.append((name, answer, list(seen), row and (row.setting_value, row.version, row.description)))
            db_session.rollback()
            seen.clear()
    return found


@pytest.mark.parametrize("key", [*OLD_SPEND._DESCRIPTIONS, "처음 보는 이름"])
@pytest.mark.parametrize("value", [None, {}, TODAY, {**TODAY, "date": "2026-09-01"}, {**TODAY, "usd": "x"}, {**TODAY, "calls": "x"},
                                   {**TODAY, "reserved": "-1"}, {**TODAY, "usd": 1.5, "calls": True}, [1]], ids=repr)
def test_spending_leaves_the_same_row(app: Any, key: str, value: Any) -> None:
    assert spent(NEW_SPEND, key, value) == spent(OLD_SPEND, key, value)


def people() -> list[Any]:
    """권한이 갈리는 사람들."""
    found: list[Any] = [None, SimpleNamespace(), SimpleNamespace(role="ADMIN")]
    for role in ("ADMIN", " admin ", "MANAGER", "STAFF", "VIEWER", "PARTNER", "", None):
        for team in ("CS", "SALES", "PARTNER", "", None):
            found += [SimpleNamespace(role=role, team=team, is_active=on) for on in (True, False, None)]
    return found


def test_the_same_people_can_open_the_send_screen(app: Any) -> None:
    allowed = [outcome(OLD_AUTH.can_use_send_screen, person) for person in people()]
    assert [outcome(NEW_AUTH.can_use_send_screen, person) for person in people()] == allowed
    assert {("답", True), ("답", False)} <= set(allowed)


@pytest.mark.parametrize(("maker", "checker"), [(OLD_AUTH, NEW_AUTH), (NEW_AUTH, OLD_AUTH)], ids=["옛것이 만든 표", "새것이 만든 표"])
def test_each_side_accepts_the_token_the_other_made(monkeypatch: pytest.MonkeyPatch, maker: ModuleType, checker: ModuleType) -> None:
    """스위치를 켜고 끄는 사이 화면을 열어 둔 직원도 그대로 보낼 수 있다."""
    given = {"turn_id": 7, "user_id": 9, "memo_id": "메모"}
    made_at = 1_800_000_000
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: made_at)
    token = maker.issue_send_token(SECRET, **given)
    cases = [(token, given), (token, {**given, "turn_id": 8}), (token, {**given, "user_id": 8}), (token, {**given, "memo_id": None}),
             (token + "x", given), ("", given), (None, given), ("x" * 512, given), ("x" * 513, given)]
    for later in (0, 1800, 1801):
        monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self, later=later: made_at + later)
        for value, wanted in cases:
            assert outcome(checker.check_send_token, SECRET, value, **wanted) == outcome(maker.check_send_token, SECRET, value, **wanted)
        assert outcome(checker.check_send_token, SECRET, token, **given)[0] == ("오류" if later > 1800 else "답")


def test_the_confirm_stamp_is_the_same() -> None:
    for who in (9, "m:9"):
        given = {"turn_id": 7, "user_id": who, "text": " 보내는  글\n끝 ", "codes": ["b", "a", "b"]}
        stamp = OLD_AUTH.confirm_stamp(SECRET, **given)
        assert NEW_AUTH.confirm_stamp(SECRET, **given) == stamp
        for value in (stamp, "", None, stamp[:-1]):
            answer = OLD_AUTH.confirm_matches(SECRET, value, **given)
            assert NEW_AUTH.confirm_matches(SECRET, value, **given) is answer is (value == stamp)
