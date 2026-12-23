"""시공이 끝난 주문에 AS 하러 가는 날 — 폰 시공 탭에서 끝내거나 다시 AS 접수한다(사장님 2026-12-22, 운영 #6187).

- 사무실이 AS 방문일 대신 시공일로 잡아도, AS 를 그날보다 앞서 접수했으면 그날 카드는 'AS 방문'이다.
- 대조군: 원래 시공한 날 · 그날 새로 접수한 AS · AS 방문일이 다른 날 · 먼저 끝난 AS · 시공중 · 재시공 재방문 날.
- 다 못 끝냈으면 이번 AS 는 완료로 남고 같은 자리에서 다시 접수된다. 남은 곳 사진은 새 접수 줄에 붙는다.
이름 · 주소 · 글은 지어낸 것.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.construction.as_late_day import is_as_day_after_construction
from models import OrderAttachment
from tests.domains.test_as_cancel import _log, _order, _register, _reload
from tests.domains.test_as_cancel import _login as _plain_login
from tests.domains.test_as_done_phone_screen import _as_site, _construction_done, _site, _state
from tests.domains.test_as_installer_done_api import _assign
from tests.domains.test_construction_phone_home import TODAY, _d, _home
from tests.domains.test_construction_phone_home import _order as _cons_order
from tests.domains.test_packing_factory_screens import _login

DAY = "2026-12-22"


def _sd(received="2026-12-18", *, tos=("RECEIVED",), completed=None, visit=None, opened=None) -> dict:
    cycle = {"cycle_id": "c1", "received_date": received, "completed_date": completed, "opened_at": opened,
             "transitions": [{"to": t} for t in tos]}
    return {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [cycle]}, "schedule": {"as_visit": {"date": visit}}}


@pytest.mark.parametrize("sd,expected", [
    (_sd(), True),
    (_sd(tos=("RECEIVED", "IN_PROGRESS")), True),
    (_sd(visit=DAY), True),
    (_sd(tos=("RECEIVED", "COMPLETED"), completed=DAY), True),                # 그날 끝냈다 — 완료 내역을 본다
    (_sd(None, opened="2026-12-20T16:00:00"), True),                          # 접수일 칸이 없으면 연 때(KST 12-21)
    (_sd(None, opened="2026-12-21T16:00:00"), False),                         # KST 로는 그날(12-22) 접수
    (_sd(DAY), False),                                                        # 그날 현장에서 접수
    (_sd("2026-12-25"), False),                                               # 원래 시공한 날(접수가 뒤)
    (_sd(visit="2026-12-30"), False),                                         # AS 방문일은 다른 날
    (_sd(tos=("RECEIVED", "COMPLETED"), completed="2026-12-20"), False),      # 먼저 끝난 AS
    ({}, False), (None, False),
])
def test_rule(sd, expected) -> None:
    assert is_as_day_after_construction(sd, DAY) is expected


def _card(stage="COMPLETED", *, received=-4, **sd_extra) -> dict:
    day = TODAY.isoformat()
    oid = _cons_order("가나다", days=[day], stage=stage, extra={**_sd(_d(received)), **{"schedule": {
        "construction": {"date": day}}}, **sd_extra})
    home = _home(selected=day)
    return next(c for c in home["cards"] if c["id"] == oid)


def test_home_card_becomes_as_visit_only_for_finished_construction(app) -> None:
    with app.test_request_context():
        card = _card()
        assert card["as_visit"] is True and card["phase"] == "wait" and card["phase_label"] == "AS 방문"
        assert card["done"] is False and card["units"] == 0.0
        assert _card(received=0)["as_visit"] is False          # 그날 접수
        assert _card(received=0)["phase"] == "done"
        doing = _card(stage="CONSTRUCTION")                    # 아직 시공 전 · 시공중인 집은 시공이 먼저다
        assert doing["as_visit"] is False


# ── 화면 ────────────────────────────────────────────────────────────────────

def test_open_site_offers_finished_or_left(client, monkeypatch) -> None:
    html = _site(client, _as_site(client, monkeypatch))
    assert html.count("data-asleft-pick") == 2 and "추가AS 필요" in html and "완결 사진" in html
    assert 'data-asdone-form="left" hidden' in html and "data-asleft-submit" in html
    assert "foms-as-left.js" in html and "data-fld-as-again" not in html


def test_finished_site_can_receive_again_without_deleting_photos(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    _construction_done(client, monkeypatch, oid)
    html = _site(client, oid)
    assert _state(html) == "done_installer" and "data-asleft-pick" not in html
    assert "data-fld-as-again" in html and 'data-action="openAsReuploadModal"' not in html


# ── 서버: 완료 → 다시 접수 ──────────────────────────────────────────────────

def _photo(oid: int, user_id: int | None, log_id: str | None, name: str, category: str = "as") -> int:
    att = OrderAttachment(order_id=oid, filename=name, file_type="image", storage_key=f"k/{oid}/{name}",
                          category=category, user_id=user_id, as_log_id=log_id)
    db_session.add(att)
    db_session.commit()
    return att.id


def test_installer_finishes_then_receives_again_with_new_photos(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    old = [e for e in _log(_reload(oid)) if e["type"] == "reception"][-1]["id"]
    me = _login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    me_id = me.id
    _assign(oid, "김시공")  # 담당 기사만 끝낼 수 있다(사장님 2026-12-23)
    done = client.post(f"/api/orders/{oid}/as/installer-done", json={"note": "경첩을 갈았습니다"})
    assert done.status_code == 200
    done_log = done.get_json()["data"]["log_id"]
    fixed = _photo(oid, me_id, done_log, "fixed.jpg")
    left = [_photo(oid, me_id, old, "left-1.jpg"), _photo(oid, me_id, old, "left-2.jpg")]
    other = _photo(oid, None, old, "office.jpg")
    drawing = _photo(oid, me_id, None, "plan.jpg", category="drawing")
    foreign = _photo(_order(stage="COMPLETED"), me_id, None, "elsewhere.jpg")

    _register(client, oid, "서랍 레일이 휘었습니다",
              reception_attachment_ids=[left[1], left[0], other, drawing, foreign, "x", True, None])
    order = _reload(oid)
    cycles = order.structured_data["as_lifecycle"]["cycles"]
    assert [c["transitions"][-1]["to"] for c in cycles] == ["COMPLETED", "RECEIVED"]
    new = [e for e in _log(order) if e["type"] == "reception"][-1]
    assert new["text"] == "서랍 레일이 휘었습니다" and new["id"] != old
    where = {a.id: (a.as_log_id, a.sort_order) for a in db_session.query(OrderAttachment).all()}
    assert [where[i][0] for i in left] == [new["id"]] * 2 and where[left[1]][1] < where[left[0]][1]
    assert where[fixed][0] == done_log and where[other][0] == old                 # 대조군: 처리 사진 · 남의 사진
    assert where[drawing][0] is None and where[foreign][0] is None                # 대조군: 도면 · 다른 주문


@pytest.mark.parametrize("ids", [None, "12", {"a": 1}, []])
def test_register_ignores_bad_photo_ids(client, ids) -> None:
    _plain_login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 접수", reception_attachment_ids=ids)
    assert _reload(oid).as_axis_status == "RECEIVED"
