"""폰 시공 탭 '시공완료' 상세에 올린 사진이 보인다(사장님 2026-12-22 "시공완료엔 올린사진도 보여줘야지").

- 증빙에 번호가 없는 '사진 다시 올리기' 사진도 보인다. 지난 방문에 봉인된 '시공 전'도 '시공 전'으로 간다.
- 대조군: 도면 · 지운 사진 · 다른 주문 사진 · 접수 때 AS 사진 · 아직 안 끝난 집은 나오지 않는다.
"""
from __future__ import annotations

import datetime
import re

from sqlalchemy import event

from db import db_session
from foms.services.construction.done_photos import build_done_photos
from models import Order, OrderAttachment, OrderConstructionAttempt
from tests.domains.test_as_done_phone_screen import SHELL, URL
from tests.domains.test_construction_phone_home import TODAY, _order
from tests.domains.test_packing_factory_screens import _login


def _att(oid: int, name: str, category: str = "construction", **kw) -> int:
    att = OrderAttachment(order_id=oid, filename=name, file_type=kw.pop("file_type", "image"),
                          storage_key=f"k/{oid}/{name}", category=category, **kw)
    db_session.add(att)
    db_session.commit()
    return att.id


def _evidence(oid: int, **evidence) -> None:
    order = db_session.get(Order, oid)
    order.structured_data = {**order.structured_data, "construction": {"evidence": evidence}}
    db_session.commit()


def _groups(oid: int) -> dict[str, list[int]]:
    return {g["label"]: [p["id"] for p in g["photos"]]
            for g in build_done_photos(db_session, db_session.get(Order, oid))}


def _done_order(stage: str = "COMPLETED") -> int:
    return _order("가나다", days=[TODAY.isoformat()], stage=stage)


def test_groups_live_sealed_and_reuploaded_photos(app) -> None:
    oid = _done_order()
    before, after, sign, again, old = (_att(oid, n) for n in
                                       ("before.jpg", "after.jpg", "sign.png", "again.jpg", "old-before.jpg"))
    clip = _att(oid, "clip.mp4", file_type="video")
    _evidence(oid, before=[before], after=[after], signature_att_id=sign)
    db_session.add(OrderConstructionAttempt(id="a-1", order_id=oid, status="VISITED", is_current=False,
                                            evidence={"before": [old], "after": [], "signature_att_id": None}))
    _att(oid, "plan.jpg", "drawing")
    _att(oid, "as.jpg", "as", as_log_id="other")
    _att(oid, "gone.jpg", deleted_at=datetime.datetime(2026, 12, 22))
    _att(_done_order(), "elsewhere.jpg")
    assert _groups(oid) == {"시공 전 사진": [before, old], "시공 후 사진": [after, again, clip], "고객 서명": [sign]}


def test_two_queries_and_broken_evidence(app) -> None:
    oid = _done_order()
    ids = [_att(oid, f"{i}.jpg") for i in range(6)]
    for bad in ({}, {"before": "x", "after": None}, {"before": [None, "7"], "signature_att_id": None}):
        _evidence(oid, **bad)
        assert _groups(oid) == {"시공 후 사진": ids}
    order = db_session.get(Order, oid)
    order.id, order.structured_data  # 미리 읽어 둔다
    seen: list[str] = []
    engine = db_session.get_bind()
    listener = lambda *a: seen.append(a[2])  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        build_done_photos(db_session, order)
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert len(seen) == 2


def _page(client, oid: int) -> str:
    order = db_session.get(Order, oid)
    order.manager_name = "김시공"
    order.structured_data = {**order.structured_data, "shipment": {"construction_workers": ["김시공"]}}
    db_session.commit()
    resp = client.get(f"{URL}?focus_order={oid}", headers=SHELL)
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def test_finished_site_shows_photos_and_open_site_does_not(client, monkeypatch) -> None:
    _login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    oid = _done_order()
    empty = _page(client, oid)
    assert "data-fld-done-photos" not in empty
    _att(oid, "after.jpg")
    _att(oid, "clip.mp4", file_type="video")
    html = _page(client, oid)
    assert html.count("data-fld-done-photos") == 1 and "시공 후 사진 2장" in html
    assert re.search(rf'href="/api/files/view/k/{oid}/after.jpg"[^>]*target="_blank"', html)

    doing = _done_order("CONSTRUCTION")
    _att(doing, "after.jpg")
    assert "data-fld-done-photos" not in _page(client, doing)


def test_attachment_list_marks_live_and_sealed_signature(client, monkeypatch) -> None:
    """[사진 다시 올리기]가 읽는 목록에서 지금 · 지난 방문 고객 서명을 가려낸다 — 사진은 서명이 아니다."""
    _login(client, monkeypatch, role="ADMIN", team="CS")
    oid = _done_order()
    photo, sign, old_sign = (_att(oid, n) for n in ("after.jpg", "sign.png", "old-sign.png"))
    _evidence(oid, before=[], after=[photo], signature_att_id=sign)
    db_session.add(OrderConstructionAttempt(id="a-2", order_id=oid, status="VISITED", is_current=False,
                                            evidence={"signature_att_id": old_sign}))
    db_session.commit()
    body = client.get(f"/api/orders/{oid}/attachments?category=construction").get_json()
    assert {a["id"]: a["is_signature"] for a in body["attachments"]} == {photo: False, sign: True, old_sign: True}


def test_finished_site_hides_floating_plus_for_office(client, monkeypatch) -> None:
    """떠 있는 + 단추가 [사진 다시 올리기]를 가리지 않는다 — 안 끝난 집은 그대로 둔다."""
    _login(client, monkeypatch, role="ADMIN", team="CS")
    done, doing = _page(client, _done_order()), _page(client, _done_order("CONSTRUCTION"))
    assert 'class="foms-shell-fab"' not in done and 'class="foms-shell-fab"' in doing
