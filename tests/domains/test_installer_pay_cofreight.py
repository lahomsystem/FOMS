"""설치 시공비 — 같이 시공한 분의 운임 같이 고치기(2026-12-29 사장님, ``co_freight``).

- 첫 고침(``together: FIRST``)은 같은 집을 같이 시공한 분에게도 같은 운임을 넣는다.
- 누가 고친 뒤에는 똑같이(``ALL``) · 이 사람만(``ONE``)을 고르고, 되돌리기는 한 사람씩 한다.
- 다른 집까지 들러 자동 운임이 다른 분 · 다른 집만 간 분 · 다른 날은 건드리지 않는다.

저장소가 공개라 금액 · 거리는 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from models import InstallerPayEntry
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_installer_pay_coinstall import DAY, MONTH, URL, _order, ctx, mv  # noqa: F401 — ctx 는 pytest 가 쓴다


def _freight(worker="가가", amount=70_000, **kw):
    return {"kind": "OVERRIDE", "override_target": "FREIGHT", "override_mode": "AMOUNT", "work_date": DAY,
            "worker_name": worker, "amount": amount, "reason": "실운행거리로 고침", **kw}


def _live() -> dict[str, InstallerPayEntry]:
    db_session.expire_all()
    rows = db_session.query(InstallerPayEntry).filter_by(voided_at=None, kind="OVERRIDE", override_target="FREIGHT").all()
    assert all(r.order_id is None and r.work_date.isoformat() == DAY for r in rows)
    return {r.worker_name: r for r in rows}


def _amounts() -> dict[str, int]:
    return {name: int(row.amount) for name, row in _live().items()}


def _days(client) -> dict[str, dict]:
    people = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]["people"]
    return {p["worker"]: d for p in people for d in p["days"] if d["day"] == DAY}


def _send(client, status=201, **kw):
    res = client.post(f"{URL}/entries", json=_freight(**kw))
    assert res.status_code == status, res.get_json()
    return res.get_json()


@pytest.fixture
def far(monkeypatch):
    """주문마다 거리(km)를 정한다. 안 정한 주문은 5km, None 이면 거리를 못 잰 주문."""
    kms: dict[int, int | None] = {}

    class _Km:
        source, reason, previous_m = "MEMORY", "", None

        def __init__(self, km):
            self.meters = None if km is None else km * 1000

    monkeypatch.setattr(mv, "_default_distance_reader", lambda db, orders, key: {o.id: _Km(kms.get(o.id, 5)) for o in orders})
    return kms


def test_first_freight_fix_goes_to_the_partner_too(ctx):
    _order()
    assert _days(ctx)["가가"]["freight_with"] == [{"worker": "나나", "override_entry_id": None}]
    data = _send(ctx, together="FIRST")["data"]
    assert data["entry"]["worker_name"] == "가가" and [t["entry"]["worker_name"] for t in data["together"]] == ["나나"]
    assert _amounts() == {"가가": 70_000, "나나": 70_000}
    assert {r.reason for r in _live().values()} == {"실운행거리로 고침"}
    days = _days(ctx)
    assert {d["freight"] for d in days.values()} == {70_000}
    assert days["가가"]["freight_with"][0]["override_entry_id"] == days["나나"]["freight_entry_id"] == _live()["나나"].id


def test_each_can_be_changed_alone_afterwards(ctx):
    _order()
    _send(ctx, together="FIRST")
    first = {name: row.id for name, row in _live().items()}
    _send(ctx, worker="나나", amount=40_000, together="ONE", replaces=first["나나"])
    assert _amounts() == {"가가": 70_000, "나나": 40_000}
    assert ctx.post(f"{URL}/entries/{first['가가']}/void", json={"reason": "되돌림"}).status_code == 200
    assert _amounts() == {"나나": 40_000}


def test_partner_already_fixed_is_not_overwritten_without_asking(ctx):
    _order()
    _send(ctx, worker="나나", amount=40_000)
    assert "골라 주세요" in _send(ctx, 409, together="FIRST")["error"]
    assert _amounts() == {"나나": 40_000}
    _send(ctx, together="ALL")
    assert _amounts() == {"가가": 70_000, "나나": 70_000}


def test_partner_who_also_went_farther_keeps_own_freight(ctx, far):
    shared, farther = _order(), _order(workers=("나나",))
    far.update({shared: 90, farther: 200})
    days = _days(ctx)
    assert all("freight_with" not in d for d in days.values())
    assert [days[name]["freight_apart"] for name in ("가가", "나나")] == [["나나"], ["가가"]]   # 창이 '바뀌지 않는다'고 알린다
    _send(ctx, together="FIRST")
    assert _amounts() == {"가가": 70_000}


def test_unmeasured_day_goes_only_to_partner_with_the_same_houses(ctx, far):
    far[_order()] = None
    _send(ctx, together="FIRST")
    assert _amounts() == {"가가": 70_000, "나나": 70_000}


def test_unmeasured_day_keeps_partner_who_went_elsewhere(ctx, far):
    shared, farther = _order(), _order(workers=("나나",))
    far.update({shared: None, farther: 200})
    assert all(d["freight_auto"] is None and "freight_with" not in d for d in _days(ctx).values())
    _send(ctx, together="FIRST")
    assert _amounts() == {"가가": 70_000}


def test_people_at_different_houses_are_not_partners(ctx):
    _order(workers=("가가",))
    _order(workers=("나나",))
    assert all("freight_with" not in d and "freight_apart" not in d for d in _days(ctx).values())
    _send(ctx, together="FIRST")
    assert _amounts() == {"가가": 70_000}


def test_partner_line_completed_by_two_people_is_marked_locked(ctx, app):
    """같이 고칠 분의 그날 첫 줄이 두 분 체크로 잠겼으면 창이 미리 알 수 있게 표시하고, 이 사람만은 고칠 수 있다."""
    _order()
    line = _days(ctx)["나나"]["lines"][0]
    second = app.test_client()
    _login(second, _make_user("STAFF", "ACCOUNTING"))
    tick = {"work_date": DAY, "worker_name": "나나", "order_id": line["order_id"], "item_ref": line["item_ref"],
            "snapshot": {"item_name": line["item_name"], "units": line["units"], "amount": line["amount"]}}
    assert ctx.post(f"{URL}/ticks", json=tick).status_code == 201
    assert "locked" not in _days(ctx)["가가"]["freight_with"][0]   # 한 분만 체크한 줄은 잠기지 않는다
    done = second.post(f"{URL}/ticks", json=tick)
    assert done.status_code == 201, done.get_json()
    days = _days(ctx)
    assert days["가가"]["freight_with"][0]["locked"] is True and "locked" not in days["나나"]["freight_with"][0]
    assert "확인 풀기" in _send(ctx, 409, together="FIRST")["error"]
    _send(ctx, together="ONE")
    assert _amounts() == {"가가": 70_000}
    assert second.post(f"{URL}/ticks/{done.get_json()['data']['tick']['id']}/void", json={}).status_code == 200
    assert "locked" not in _days(ctx)["가가"]["freight_with"][0]


def test_old_request_without_together_stays_single(ctx):
    _order()
    _send(ctx)
    assert _amounts() == {"가가": 70_000}
