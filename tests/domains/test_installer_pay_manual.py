"""설치 시공비 — 기사님 세부 창에 직접 넣는 줄(``MANUAL``, 사장님 12-22).

- 주문 번호 · 제품 · 자수 · 시공비 · 운임을 적은 그대로 줄이 생기고, 사람 · 하루 합계와 세금에 들어간다.
- 자수는 '자수(최소 자수 포함)' 합에만 더하고 5자 채움 · 자동 운임 셈은 그대로다.
- ERP 일이 하나도 없는 기사님 · 날에도, 그 달 주문이 아닌 번호에도 넣을 수 있다. 없는 주문 번호는 404.
- 고치기 · 지우기는 행을 남긴다. 마감한 달은 409. 회계 · 관리자가 아니면 403.
- 확인 끝 지문 · 엑셀 · 기사님 폰 · 지난달 조정 금액에도 들어간다.

저장소가 공개라 단가 · 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from tests.support.crew_pay_paths import _day_lines, _day_rows, amount_keys, person_fingerprint, status_filter
from foms.services.installer_pay import live_cache
from models import InstallerPayEntry, SecurityLog
from tests.domains.test_installer_pay_ticks import (  # noqa: F401
    DAY, DENIED, MONTH, ROOT, URL, _client, _order, _settings, _view, ctx, fakes)

OTHER_DAY = "2031-03-07"


def _add(client, order_id, **kw):
    body = {"work_date": DAY, "worker_name": "가가", "order_id": order_id, "item_name": "재시공 반반", "units": "2.5",
            "work_amount": "95,000", "freight_amount": 10_000}
    body.update(kw)
    return client.post(f"{URL}/manual-lines", json=body)


def _person(client, name="가가"):
    return next((p for p in _view(client)["people"] if p["worker"] == name), None)


def _day(person, day=DAY):
    return next(d for d in person["days"] if d["day"] == day)


def test_line_goes_into_every_total_exactly_as_typed(ctx):  # noqa: F811
    before = _person(ctx.client)
    resp = _add(ctx.client, ctx.orders[0])
    assert resp.status_code == 201, resp.get_json()
    after = _person(ctx.client)
    assert after["construction"] - before["construction"] == 95_000
    assert after["freight"] - before["freight"] == 10_000
    assert after["total"] - before["total"] == after["pay"] - before["pay"] == 105_000
    b, a = _day(before), _day(after)
    assert a["total"] - b["total"] == 105_000
    assert (a["units"], a["fill"], a["freight"]) == (b["units"], b["fill"], b["freight"])   # 다시 셈하지 않는다
    assert round(after["units_filled"] - before["units_filled"], 1) == 2.5
    line, = a["manuals"]
    assert (line["order_id"], line["customer_name"], line["item_name"]) == (ctx.orders[0], "체크 손님 하나", "재시공 반반")
    assert (line["units"], line["work"], line["freight"], line["total"]) == (2.5, 95_000, 10_000, 105_000)
    assert line["record"]["created_by"] == ctx.user.name and len(line["record"]["created_at"]) == 16
    assert "manuals" not in b
    assert after["fingerprint"] != before["fingerprint"]   # 확인 끝을 누른 뒤 넣으면 '바뀜'이 뜬다
    amounts, _unsure, _names = amount_keys(after)
    assert sum(amounts.values()) == after["total"]


def test_saving_and_clearing_a_line_forget_the_phone_totals(ctx):  # noqa: F811
    """기사님 폰 화면은 셈한 달을 5분 기억한다. 줄을 넣거나 지우면 바로 잊어야 새 금액이 보인다."""
    live_cache._CACHE[(MONTH, 1)] = (0.0, {})
    resp = _add(ctx.client, ctx.orders[0])
    assert resp.status_code == 201 and live_cache._CACHE == {}
    live_cache._CACHE[(MONTH, 1)] = (0.0, {})
    line_id = resp.get_json()["data"]["line"]["id"]
    assert ctx.client.post(f"{URL}/manual-lines/{line_id}/void", json={}).status_code == 200
    assert live_cache._CACHE == {}


def test_person_and_day_without_erp_work_and_order_of_another_month(ctx):  # noqa: F811
    assert _person(ctx.client, "나나") is None
    far = _order("다른 달 손님")
    from models import Order
    row = db_session.get(Order, far)
    row.structured_data = {**row.structured_data, "schedule": {"construction": {"date": "2030-12-07"}}}
    db_session.commit()
    checks = _view(ctx.client)["checks"] if "checks" in _view(ctx.client) else None
    assert _add(ctx.client, far, worker_name="나나", work_date=OTHER_DAY, units="", freight_amount="").status_code == 201
    person = _person(ctx.client, "나나")
    day = _day(person, OTHER_DAY)
    assert (person["total"], day["total"], day["freight"], day["freight_held"]) == (95_000, 95_000, None, None)
    assert day["manuals"][0]["customer_name"] == "다른 달 손님" and day["lines"] == []
    if checks is not None:
        assert [c for c in _view(ctx.client)["checks"] if c not in checks and c.get("day") == OTHER_DAY] == []


def test_edit_replaces_and_delete_keeps_row(ctx):  # noqa: F811
    first = _add(ctx.client, ctx.orders[0]).get_json()["data"]["line"]
    edited = _add(ctx.client, ctx.orders[1], replaces=first["id"], work_amount=80_000, work_date=OTHER_DAY)
    assert edited.status_code == 201, edited.get_json()
    assert edited.get_json()["data"]["voided"]["id"] == first["id"]
    person = _person(ctx.client)
    assert "manuals" not in _day(person) and _day(person, OTHER_DAY)["manuals"][0]["work"] == 80_000
    assert _add(ctx.client, ctx.orders[0], replaces=first["id"]).status_code == 409   # 이미 고친 줄
    new_id = edited.get_json()["data"]["line"]["id"]
    assert _add(ctx.client, ctx.orders[0], replaces=new_id, worker_name="나나").status_code == 409
    other, other_user = _client(ctx.app)
    assert other.post(f"{URL}/manual-lines/{new_id}/void", json={}).status_code == 200
    assert other.post(f"{URL}/manual-lines/{new_id}/void", json={}).status_code == 409
    db_session.expire_all()
    row = db_session.get(InstallerPayEntry, new_id)
    assert (row.created_by_user_id, row.voided_by_user_id) == (ctx.user.id, other_user.id)
    assert all("manuals" not in d for d in _person(ctx.client)["days"])
    actions = {log.action for log in db_session.query(SecurityLog).filter(SecurityLog.target_id == new_id)}
    assert {"INSTALLER_PAY_MANUAL_CREATED", "INSTALLER_PAY_MANUAL_VOIDED"} <= actions


def test_bad_values_and_double_tap(ctx):  # noqa: F811
    oid = ctx.orders[0]
    assert _add(ctx.client, 99_999_999).status_code == 404
    assert _add(ctx.client, 99_999_999_999_999).status_code == 404
    for bad in ({"order_id": ""}, {"order_id": "가"}, {"item_name": " "}, {"work_amount": ""}, {"work_amount": -1},
                {"units": "abc"}, {"freight_amount": "1.5"}, {"work_date": "12/7"}, {"worker_name": ""}):
        resp = _add(ctx.client, bad.pop("order_id", oid), **bad)
        assert resp.status_code == 400, (bad, resp.get_json())
    assert _add(ctx.client, oid).status_code == 201
    assert _add(ctx.client, oid).status_code == 409   # 두 번 누름
    assert _add(ctx.client, oid, item_name="다른 줄").status_code == 201
    found = ctx.client.get(f"{URL}/manual-lines/order/{oid}")
    assert found.get_json()["data"]["customer_name"] == "체크 손님 하나"
    assert ctx.client.get(f"{URL}/manual-lines/order/99999999").status_code == 404


@pytest.mark.parametrize("role, team", DENIED)
def test_others_cannot_use_it(ctx, role, team):  # noqa: F811
    line = _add(ctx.client, ctx.orders[0]).get_json()["data"]["line"]
    client, _ = _client(ctx.app, role, team)
    assert _add(client, ctx.orders[0]).status_code == 403
    assert client.post(f"{URL}/manual-lines/{line['id']}/void", json={}).status_code == 403
    assert client.get(f"{URL}/manual-lines/order/{ctx.orders[0]}").status_code == 403


def test_closed_month_is_409_and_snapshot_keeps_line(ctx):  # noqa: F811
    line = _add(ctx.client, ctx.orders[0]).get_json()["data"]["line"]
    admin, _ = _client(ctx.app, "ADMIN", None)
    for p in _view(admin)["people"]:
        resp = admin.put(f"{URL}/checks", json={"month": MONTH, "worker_key": p["worker_key"], "checked": True,
                                                "fingerprint": p["fingerprint"]})
        assert resp.status_code == 200, resp.get_json()
    total = _person(admin)["total"]
    closed = admin.post(f"{URL}/closings", json={"month": MONTH})
    assert closed.status_code == 201, closed.get_json()
    assert _add(ctx.client, ctx.orders[1]).status_code == 409
    assert _add(ctx.client, ctx.orders[1], replaces=line["id"], work_date="2031-02-05").status_code == 409
    assert ctx.client.post(f"{URL}/manual-lines/{line['id']}/void", json={}).status_code == 409
    person = _person(ctx.client)   # 마감 사본에서 읽는다
    assert person["total"] == total and _day(person)["manuals"][0]["record"]["created_by"] == ctx.user.name


def test_excel_phone_and_status_filter(ctx):  # noqa: F811
    plain = _person(ctx.client)
    _add(ctx.client, ctx.orders[0])
    person = _person(ctx.client)
    day = _day(person)
    rows = [r for r in _day_rows(day) if r[-1] == "직접 넣은 줄"]
    assert [(r[0], r[6].value) for r in rows] == [("시공", 95_000), ("운임", 10_000)]

    def won(d):
        return sum(ln["ref"]["amount"] or 0 for ln in _day_lines(d, True))
    assert won(day) - won(_day(plain)) == 105_000
    assert won(day) == day["total"]
    fills = [[ln["meta"] for ln in _day_lines(d, True) if ln["kind"] == "fill"] for d in (day, _day(plain))]
    assert fills[0] == fills[1]   # '몇 자를 채웠습니다'가 적어 둔 자수만큼 늘지 않는다

    done = any(ln["done"] for ln in day["lines"])
    kept = status_filter([person], "done")
    assert kept and _day(kept[0])["manuals"]
    if not done:
        assert _day(kept[0])["total"] == 105_000
    for p in status_filter([person], "notdone"):
        assert all("manuals" not in d for d in p["days"])


def test_fingerprint_of_day_without_manual_is_untouched(ctx):  # noqa: F811
    person = _person(ctx.client)
    same = {**person, "days": [{**d, "manuals": []} for d in person["days"]]}
    assert person_fingerprint(person) == person_fingerprint(same)


def test_migration_chain_and_shape() -> None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    assert script.get_revision("instpay_04").down_revision == "instpay_03"
    text = (ROOT / "migrations" / "versions" / "instpay_04_manual_line.py").read_text(encoding="utf-8")
    assert "from models" not in text and "kind = 'MANUAL'" in text
