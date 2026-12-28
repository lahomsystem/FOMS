"""설치 시공비 — 같이 시공한 품목의 추가 금액 1/n(2026-12-27 사장님, :mod:`foms.services.installer_pay.extra_split`).

- 나눠 넣으면(``SPLIT``) 같이 시공한 분마다 똑같은 몫이 들고, 화면에 나누기 전 금액과 사람 수가 실린다.
- 뒤에 한 사람 것만 고칠 수 있고(``ONE``), 다시 나누면 앞 몫을 모두 바꾼다(두 번 들지 않는다).
- 한 사람만 넣은 옛 추가 금액도 나누기로 바꿀 수 있다. 빼기는 이 사람만 · 모두 다 된다.
"""
from __future__ import annotations

import pytest

from db import db_session
from models import InstallerPayEntry
from tests.domains.test_installer_pay_coinstall import DAY, MONTH, URL, _order, ctx  # noqa: F401


def _extra(order_id, worker="가가", amount=40_001, **kw):
    return {"kind": "EXTRA", "work_date": DAY, "worker_name": worker, "order_id": order_id, "item_ref": "idx:0",
            "amount": amount, "qty": 4, **kw}


def _live(order_id):
    db_session.expire_all()
    rows = db_session.query(InstallerPayEntry).filter_by(voided_at=None, order_id=order_id, kind="EXTRA").all()
    return {r.worker_name: r for r in rows}


def _money(order_id):
    live = _live(order_id)
    return {name: int(row.amount) for name, row in live.items()}


def _screen(client, worker):
    view = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    person = next(p for p in view["people"] if p["worker"] == worker)
    return person["extras"], [x for d in person["days"] for x in d["extras"]]


def test_split_gives_everyone_the_same_share(ctx):  # noqa: F811
    oid = _order()
    res = ctx.post(f"{URL}/entries", json=_extra(oid, together="SPLIT"))
    assert res.status_code == 201, res.get_json()
    data = res.get_json()["data"]
    assert data["entry"]["worker_name"] == "가가" and [t["entry"]["worker_name"] for t in data["together"]] == ["나나"]
    assert _money(oid) == {"가가": 20_001, "나나": 20_001}   # 20,000.5 → 시공비 줄과 같은 사사오입
    for worker in ("가가", "나나"):
        total, extras = _screen(ctx, worker)
        assert total == 20_001
        assert [(x["amount"], x["split"]) for x in extras] == [
            (20_001, {"total": 40_001, "people": 2, "alone": False})]


def test_one_keeps_the_whole_amount_for_one_person(ctx):  # noqa: F811
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_extra(oid, together="ONE")).status_code == 201
    assert _money(oid) == {"가가": 40_001}
    assert _screen(ctx, "가가")[1][0]["split"] is None


def test_later_fix_changes_only_that_person_then_split_again_replaces_all(ctx):  # noqa: F811
    oid = _order()
    ctx.post(f"{URL}/entries", json=_extra(oid, amount=40_000, together="SPLIT"))
    mine = _live(oid)["가가"].id
    res = ctx.post(f"{URL}/entries", json=_extra(oid, amount=30_000, together="ONE", replaces=mine))
    assert res.status_code == 201, res.get_json()
    assert _money(oid) == {"가가": 30_000, "나나": 20_000}
    assert _screen(ctx, "가가")[1][0]["split"]["alone"] is True
    other = _live(oid)["나나"].id
    res = ctx.post(f"{URL}/entries", json=_extra(oid, worker="나나", amount=60_000, together="SPLIT", replaces=other))
    assert res.status_code == 201, res.get_json()
    assert _money(oid) == {"가가": 30_000, "나나": 30_000}
    assert db_session.query(InstallerPayEntry).filter_by(voided_at=None, order_id=oid, kind="EXTRA").count() == 2


def test_old_single_extra_can_be_split_later(ctx):  # noqa: F811
    oid = _order()
    ctx.post(f"{URL}/entries", json=_extra(oid, amount=40_000))   # 옛 화면 — together 없음
    old = _live(oid)["가가"].id
    assert ctx.post(f"{URL}/entries", json=_extra(oid, amount=40_000, together="SPLIT", replaces=old)).status_code == 201
    assert _money(oid) == {"가가": 20_000, "나나": 20_000}


@pytest.mark.parametrize("together, left", [(True, {}), (False, {"나나": 20_000})])
def test_void_all_or_only_this_person(ctx, together, left):  # noqa: F811
    oid = _order()
    ctx.post(f"{URL}/entries", json=_extra(oid, amount=40_000, together="SPLIT"))
    res = ctx.post(f"{URL}/entries/{_live(oid)['가가'].id}/void", json={"reason": "잘못 넣음", "together": together})
    assert res.status_code == 200, res.get_json()
    assert _money(oid) == left


def test_split_is_refused_when_nobody_else_installed(ctx):  # noqa: F811
    oid = _order(workers=("가가",))
    assert ctx.post(f"{URL}/entries", json=_extra(oid, together="SPLIT")).status_code == 400
    assert ctx.post(f"{URL}/entries", json=_extra(oid, together="ALL")).status_code == 400
    assert _money(oid) == {}


def test_double_tap_puts_it_in_once(ctx):  # noqa: F811
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_extra(oid, together="SPLIT")).status_code == 201
    assert ctx.post(f"{URL}/entries", json=_extra(oid, together="SPLIT")).status_code == 409
    assert len(_money(oid)) == 2 and db_session.query(InstallerPayEntry).filter_by(order_id=oid, kind="EXTRA").count() == 2
