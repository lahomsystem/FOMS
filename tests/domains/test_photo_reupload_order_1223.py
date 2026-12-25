"""사진 다시 올리기 두 단추(시공 · AS)가 옛 사진을 잃지 않는다(사장님 2026-12-23 "둘 다 고치기").

- 새 사진이 모두 올라간 뒤에만 옛 사진을 지운다. 올리기가 실패하면 아무것도 지우지 않는다.
- AS 는 접수보다 먼저 지운다. 접수가 AS방에 사진을 바로 보내서, 늦게 지우면 옛 사진도 함께 나간다.
- AS 는 이번 AS 를 접수할 때 올린 사진만 바꾼다. 완결 사진 · 지난 AS 사진 · AS 도면은 남긴다.
"""
from __future__ import annotations

import pytest

from db import db_session
from tests.support.construction_home_paths import as_view_flags
from foms.services.orders.as_upload_anchor import mark_reception_photos
from models import Order
from tests.domains._upload_screen_harness import TPL, _UP, _cfg, _check, _run_screen, browser, photos  # noqa: F401
from tests.domains.test_audit_gap_as_content import _login as _office_login
from tests.domains.test_construction_done_photos_1222 import _att, _done_order
from tests.domains.test_packing_factory_screens import _login

_ROWS = [{"id": 11, "can_delete": True, "is_as_reception": True}, {"id": 12, "can_delete": True, "is_as_reception": False},
         {"id": 13, "can_delete": False, "is_as_reception": True}, {"id": 14, "can_delete": True, "is_signature": True}]
_KINDS = {
    "시공": ("reuploadConstructionPhotos", "#erp-cons-reupload-input", "#erp-cons-reupload-btn", ["11", "12"]),
    "AS": ("openAsReuploadModal", "#erp-cons-as-input", "#erp-cons-as-btn", ["11"]),
}


def _run(browser, files, kind, *, upload_ok=True, list_ok=True, delete_ok=True):
    """단추를 눌러 사진을 바꾸고 (요청 차례, 화면 글, 알림 글, 접수 본문, 보낸 것) 을 돌려준다."""
    action, field, submit, _ = _KINDS[kind]
    modals = (TPL / "construction/partials/modals.html").read_text(encoding="utf-8")
    modals = modals[modals.index('<div class="modal fade" id="erpConstructionReuploadModal"'):modals.index('<div id="erp-dashboard-config"')]
    body = (_cfg(True) + '<div id="erp-dashboard-config" data-current-user-id="3"></div>'
            f'<button type="button" class="erp-construction-action" id="go" data-order-id="5" data-action="{action}">다시</button>' + modals)
    calls: list[str] = []
    alerts: list[str] = []
    texts: list[str] = []
    registers: list[dict] = []

    def saved(req):
        calls.append("upload")
        return {"success": upload_ok, "message": "끊김", "attachment": {"id": 70 + len(calls)}}

    def register(req):
        calls.append("register")
        registers.append(req.post_data_json)
        return {"success": True}

    def deleted(req):
        calls.append("delete " + req.url.rsplit("/", 1)[1])
        return {"success": delete_ok}

    def drive(page):
        page.on("dialog", lambda d: alerts.append(d.message))
        if not delete_ok:
            page.route("**/attachments/1*", lambda r: (deleted(r.request), r.fulfill(status=403, body="{}")))
        page.click("#go")
        page.set_input_files(field, files)
        page.click(submit, force=True)
        page.wait_for_timeout(4000)
        texts.append(page.inner_text("body"))

    api = [("GET", r"/api/orders/5/attachments$", {"success": list_ok, "attachments": _ROWS}),
           ("DELETE", r"/api/orders/5/attachments/\d+$", deleted),
           ("POST", r"/api/orders/5/attachments(/complete)?$", saved),
           ("POST", r"/as/register$", register)]
    sent = _run_screen(browser, body, [_UP, ("construction/dashboard.js", False)], drive, api=api, expect=0, wait_s=6)
    return calls, texts[0], alerts, registers, sent


@pytest.mark.parametrize("kind", _KINDS)
def test_new_photos_go_up_before_old_ones_are_deleted(browser, photos, kind) -> None:  # noqa: F811
    calls, _text, alerts, registers, sent = _run(browser, photos, kind)
    _check(sent)
    gone = [c for c in calls if c.startswith("delete")]
    assert sorted(gone) == ["delete " + i for i in _KINDS[kind][3]]
    assert calls == ["upload"] * len(photos) + gone + (["register"] if kind == "AS" else [])
    assert alerts == []
    if kind == "AS":  # 새 사진 번호가 접수에 실려야 이번 접수 줄에 붙는다
        assert [len(r["reception_attachment_ids"]) for r in registers] == [len(photos)]


@pytest.mark.parametrize("kind", _KINDS)
@pytest.mark.parametrize("broken", ["upload_ok", "list_ok"])
def test_failed_upload_or_list_keeps_old_photos(browser, photos, kind, broken) -> None:  # noqa: F811
    calls, text, _alerts, _registers, _sent = _run(browser, photos, kind, **{broken: False})
    assert not [c for c in calls if c.startswith(("delete", "register"))]
    assert ("예전 사진은 그대로 있습니다" if broken == "upload_ok" else "오류가 발생했습니다") in text
    assert broken == "upload_ok" or calls == []


@pytest.mark.parametrize("kind", _KINDS)
def test_undeleted_old_photos_are_told(browser, photos, kind) -> None:  # noqa: F811
    _calls, _text, alerts, *_ = _run(browser, photos, kind, delete_ok=False)
    assert len(alerts) == 1 and f"예전 사진 {len(_KINDS[kind][3])}장을 지우지 못했습니다" in alerts[0]


def test_list_marks_only_this_as_reception_photos(client, monkeypatch) -> None:
    _login(client, monkeypatch, role="ADMIN", team="CS")
    oid = _done_order()
    order = db_session.get(Order, oid)
    log = [{"id": "r1", "type": "reception", "cycle_id": "c1"}, {"id": "d1", "type": "completion", "cycle_id": "c1"},
           {"id": "r2", "type": "reception", "cycle_id": "c2"}, {"id": "d2", "type": "completion", "cycle_id": "c2"}]
    order.structured_data = {**order.structured_data, "shipment": {"as_log": log}, "as_lifecycle": {
        "current_cycle_id": "c2", "cycles": [{"cycle_id": "c1"}, {"cycle_id": "c2"}]}}
    db_session.commit()
    now = _att(oid, "now.jpg", "as", as_log_id="r2")
    others = [_att(oid, "plan.jpg", "as", as_log_id="r2", as_kind="drawing"), _att(oid, "done.jpg", "as", as_log_id="d2"),
              _att(oid, "past.jpg", "as", as_log_id="r1"), _att(oid, "loose.jpg", "as")]
    rows = client.get(f"/api/orders/{oid}/attachments?category=as").get_json()["attachments"]
    assert {r["id"]: r["is_as_reception"] for r in rows} == {now: True, **dict.fromkeys(others, False)}


@pytest.mark.parametrize("cycles, park_cycle, expected", [
    (["c1"], None, True), (["c1"], "c1", True), (["c1", "c2"], "c2", True),
    (["c1", "c2"], "c1", False), (["c1", "c2"], None, False), ([], None, False)])
def test_reception_without_text_uses_this_cycles_parked_photos(cycles, park_cycle, expected) -> None:
    """내용 없이 접수하면 접수 줄이 없다 — 이번 건의 '첨부 파일' 줄 사진만 바꾸고, 모르는 것은 남긴다."""
    sd = {"shipment": {"as_log": [{"id": "p", "type": "memo", "as_upload_park": True, "cycle_id": park_cycle}]},
          "as_lifecycle": {"current_cycle_id": cycles[-1] if cycles else None, "cycles": [{"cycle_id": c} for c in cycles]}}
    items = [{"as_log_id": "p", "as_kind": None}, {"as_log_id": None, "as_kind": None}]
    mark_reception_photos(sd, items)
    assert [i["is_as_reception"] for i in items] == [expected, False]


def _register(client, oid, text, **extra):
    r = client.post(f"/api/orders/{oid}/as/register", json={"as_content": text, "source_screen": "erp_construction_dashboard", **extra})
    assert r.status_code == 200, r.get_data(as_text=True)
    db_session.expire_all()
    order = db_session.get(Order, oid)
    return r.get_json(), order, order.structured_data["shipment"]


def test_photos_only_keeps_first_text_and_received_date(client) -> None:
    """AS 내용을 비우고 사진만 다시 올리면 처음 적은 내용 · 접수일을 지키고, 새로 쓰면 바꾼다(사장님 2026-12-23)."""
    _office_login(client)
    oid = _done_order()
    _register(client, oid, "문 처짐")
    order = db_session.get(Order, oid)
    order.as_received_date = "2026-12-01"
    db_session.commit()
    body, order, ship = _register(client, oid, "")
    assert (ship["as_content"], order.as_received_date, body["as_received_date"]) == ("문 처짐", "2026-12-01", "2026-12-01")
    assert body["is_new_cycle"] is False and ship["as_log"][-1]["text"] == "AS 사진을 다시 올렸습니다"
    _body, order, ship = _register(client, oid, "손잡이 빠짐")
    assert ship["as_content"] == "손잡이 빠짐" and order.as_received_date != "2026-12-01"


def test_other_screens_can_still_clear_text(client) -> None:
    """사무실 접수 창은 적힌 내용을 미리 채워 보여 준다 — 비워 저장하면 비우려는 뜻이다."""
    _office_login(client)
    oid = _done_order()
    _register(client, oid, "문 처짐")
    assert _register(client, oid, "", source_screen="erp_order_detail")[2]["as_content"] == ""


def test_finished_as_has_nothing_to_replace_and_shows_receive() -> None:
    """끝난 AS 는 [AS 재업로드]가 아니라 [AS 접수] — 폰 카드와 같다. 지난 접수 사진도 지우지 않는다."""
    from foms.services.orders.as_cycle_service import AS_COMPLETED

    sd = {"shipment": {"as_log": [{"id": "r", "type": "reception", "cycle_id": "c"}]},
          "as_lifecycle": {"current_cycle_id": "c", "cycles": [{"cycle_id": "c", "transitions": [{"to": AS_COMPLETED}]}]}}
    items = [{"as_log_id": "r", "as_kind": None}]
    mark_reception_photos(sd, items)
    assert items[0]["is_as_reception"] is False
    for name, cond in (("filters_grid", "and not o.as_completed | default(false) %}"), ("mobile_queue", "and not o.as_completed %}")):
        assert cond in (TPL / f"construction/partials/{name}.html").read_text(encoding="utf-8")
    assert as_view_flags(sd) == {"as_label": "", "as_open": False, "as_completed": True}
    assert as_view_flags({})["as_completed"] is False
