"""PARTNER-AS-02: 협력사 AS 접수 · 고치기 · 파일 · AS방 PUSH(설계서 docs/specs/2026-11-13-partner-as-intake-edit-push_SPEC.md).

허용 경로마다 거부 대조군(열린 건 없음 · 바뀐 내용 없음 · 다른 접수 줄 · 다른 회사 · 시공 전 단계)을 같이 둔다.
AS방 전송은 가짜 :func:`run_manual_push` 로 받은 값만 본다(실제 채널톡에 보내지 않는다).
"""
from __future__ import annotations

import copy
import datetime
import io
import re
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

import foms.api.channel.channel_integration as channel_integration
import foms.api.partner.as_intake as partner_as_api
import foms.services.channel_policy as channel_policy
from db import db_session
from foms.services.channel_as_push_cycle import judge_as_push
from foms.services.partners import as_intake as svc
from models import Notification, Order, OrderAttachment, OrderFieldChange, SecurityLog, User
from tests.security.partner_fixtures import (  # noqa: F401 — pytest fixture 재노출
    _client,
    _create,
    _to_stage,
    fake_storage,
    world,
)


@pytest.fixture
def pushes(monkeypatch):
    """본사 AS PUSH 대신 받은 값을 모은다 — 성공하면 본사처럼 이력 칸(channeltalk_push_as)을 남긴다."""
    sent: list[dict] = []

    def _fake(db, payload, actor, *, pushed_by_name=None):
        sent.append({**payload, "pushed_by_name": pushed_by_name})
        order = db.get(Order, payload["order_id"])
        sd = copy.deepcopy(order.structured_data)
        ids = payload.get("attachment_ids") or []
        sd["channeltalk_push_as"] = {"pushed": True, "sent_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                     "max_attachment_id": max(ids + [int((sd.get("channeltalk_push_as") or {}).get("max_attachment_id") or 0)])}
        order.structured_data = sd
        flag_modified(order, "structured_data")
        db.commit()
        return {"success": True}, 200

    monkeypatch.setattr(partner_as_api, "run_manual_push", _fake)
    return sent


def _completed_order(app, world) -> tuple[int, object]:
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_stage(order_id, "COMPLETED")
    return order_id, _client(app, db_session.get(User, world["partner_a"]))


def _sd(order_id) -> dict:
    db_session.expire_all()
    return db_session.get(Order, order_id).structured_data


def _receptions(order_id) -> list[dict]:
    sd = _sd(order_id)
    cycle_id = sd["as_lifecycle"]["current_cycle_id"]
    return [e for e in sd["shipment"]["as_log"] if e.get("type") == "reception" and e.get("cycle_id") == cycle_id]


def _file(name: str, data: bytes = b"img"):
    return {"file": (io.BytesIO(data), name)}


# ── 접수: 본사 정본 그대로 ────────────────────────────────────────────────────


def test_register_runs_hq_core_with_partner_tail(app, world, fake_storage, pushes):
    order_id, client = _completed_order(app, world)
    resp = client.post(f"/api/partner/orders/{order_id}/as", data={"content": "문짝 처짐"})
    body = resp.get_json()
    assert resp.status_code == 200 and body["data"]["push_sent"] is True, body
    sd = _sd(order_id)
    assert len(sd["as_lifecycle"]["cycles"]) == 1
    [reception] = _receptions(order_id)
    assert reception["text"] == "문짝 처짐" and reception["by"].endswith("(협력사)")
    assert any(e.get("type") == "system" and e.get("text") == "AS 접수됨 (협력사)" for e in sd["shipment"]["as_log"])
    assert sd["shipment"]["as_billing"]["type"] == "undecided"  # 비용은 우리 몫(협력사 접수는 늘 미정)
    # 본사 접수 정본의 부수 기록 — 변경 원장(1판에는 없었다) · 협력사 감사 · CS 벨.
    assert db_session.query(OrderFieldChange).filter(OrderFieldChange.order_id == order_id).count() >= 1
    assert db_session.query(SecurityLog).filter(SecurityLog.action == "PARTNER_AS_REGISTERED",
                                                SecurityLog.target_id == order_id).count() == 1
    assert db_session.query(Notification).filter(Notification.order_id == order_id,
                                                 Notification.notification_type == "PARTNER_AS_REGISTERED").count() == 1
    [push] = pushes
    assert push["push_kind"] == "as" and push["text"] == "" and push["change_note"] == ""  # 글은 서버(본사 AS PUSH)가 만든다
    assert push["attachment_ids"] == [] and push["pushed_by_name"].endswith("(협력사)")


def test_register_refused_before_construction_and_while_open(app, world, pushes):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert client.post(f"/api/partner/orders/{order_id}/as", data={"content": "x"}).status_code == 409  # 시공 전
    _to_stage(order_id, "COMPLETED")
    assert client.post(f"/api/partner/orders/{order_id}/as", data={"content": "x"}).status_code == 200
    again = client.post(f"/api/partner/orders/{order_id}/as", data={"content": "또"})
    assert again.status_code == 409 and "AS 접수 수정" in again.get_json()["error"]  # 열린 건은 고치기 길로


def test_push_failure_keeps_registration(app, world, monkeypatch):
    order_id, client = _completed_order(app, world)
    monkeypatch.setattr(partner_as_api, "run_manual_push", lambda *a, **k: ({"success": False, "message": "x"}, 503))
    body = client.post(f"/api/partner/orders/{order_id}/as", data={"content": "문짝 처짐"}).get_json()
    assert body["success"] is True and body["data"]["push_sent"] is False
    assert _sd(order_id)["as_lifecycle"]["cycles"]  # 접수는 남는다
    form = client.get(f"/api/partner/orders/{order_id}/as").get_json()["data"]
    assert form["mode"] == "edit" and form["push"]["needs_push"] is True  # 화면이 [AS방 다시 보내기]를 보인다


# ── 고치기: 같은 건 갱신 ─────────────────────────────────────────────────────


def test_edit_updates_same_cycle_and_carries_photos(app, world, fake_storage, pushes):
    order_id, client = _completed_order(app, world)
    photo = OrderAttachment(order_id=order_id, filename="done.jpg", file_type="image", category="construction",
                            file_size=10, storage_key=f"orders/{order_id}/construction/done.jpg")
    db_session.add(photo)
    db_session.commit()
    photo_id = photo.id
    first = client.post(f"/api/partner/orders/{order_id}/as", content_type="multipart/form-data",
                        data={"content": "문 2짝 처짐", "construction_photo_ids": str(photo_id),
                              "photos": (io.BytesIO(b"img"), "before.jpg")}).get_json()["data"]
    edit = client.post(f"/api/partner/orders/{order_id}/as/edit",
                       data={"content": "문 3짝 처짐", "change_note": "문 2짝 → 3짝"}).get_json()
    assert edit["success"] is True, edit
    sd = _sd(order_id)
    assert len(sd["as_lifecycle"]["cycles"]) == 1  # AS 건 수 그대로
    receptions = _receptions(order_id)
    assert [r["text"].split("\n")[0] for r in receptions] == ["문 2짝 처짐", "문 3짝 처짐"]
    assert receptions[-1]["ref_attachment_ids"] == [photo_id] and "[완공 사진 참고] done.jpg" in receptions[-1]["text"]
    assert any(e.get("text") == "AS 접수 수정됨 (협력사)" for e in sd["shipment"]["as_log"])
    moved = db_session.query(OrderAttachment).filter(OrderAttachment.order_id == order_id,
                                                     OrderAttachment.category == "as").one()
    assert moved.as_log_id == receptions[-1]["id"] != first["reception_log_id"]  # 앞 접수 사진이 새 접수 줄로
    assert pushes[-1]["change_note"] == "문 2짝 → 3짝"
    assert pushes[-1]["attachment_ids"] == []  # 이미 보낸 사진은 다시 안 보낸다
    # 고치기 창은 끝의 완공 사진 줄을 빼고 채운다.
    assert client.get(f"/api/partner/orders/{order_id}/as").get_json()["data"]["content"] == "문 3짝 처짐"


def test_edit_refused_without_note_or_open_cycle(app, world, pushes):
    order_id, client = _completed_order(app, world)
    assert client.post(f"/api/partner/orders/{order_id}/as/edit",
                       data={"content": "x", "change_note": "y"}).status_code == 409  # 열린 건 없음
    client.post(f"/api/partner/orders/{order_id}/as", data={"content": "x"})
    resp = client.post(f"/api/partner/orders/{order_id}/as/edit", data={"content": "x2", "change_note": " "})
    assert resp.status_code == 400 and "바뀐 내용" in resp.get_json()["error"]
    assert len(_receptions(order_id)) == 1


# ── 파일 한 개씩 → AS방 ──────────────────────────────────────────────────────


def test_files_bind_only_to_current_reception_then_push_sends_unsent(app, world, fake_storage, pushes):
    order_id, client = _completed_order(app, world)
    rec = client.post(f"/api/partner/orders/{order_id}/as",
                      data={"content": "문짝 처짐", "defer_push": "1"}).get_json()["data"]["reception_log_id"]
    assert pushes == []  # 미뤘으면 아직 안 보낸다
    url = f"/api/partner/orders/{order_id}/as/files"
    assert client.post(url, data={"as_log_id": "al_other", **_file("a.jpg")}).status_code == 400  # 다른 줄
    assert client.post(url, data={"as_log_id": rec, **_file("bad.exe")}).status_code == 400  # 사진 · 동영상만
    ids = [client.post(url, data={"as_log_id": rec, "sort_order": str(i), **_file(name)}).get_json()["data"]["attachment_id"]
           for i, name in enumerate(("a.jpg", "clip.mp4"))]
    assert client.post(f"/api/partner/orders/{order_id}/as/push", json={}).status_code == 200
    assert pushes[-1]["attachment_ids"] == ids and pushes[-1]["change_note"] == ""
    # 고친 뒤 새 파일만 실린다.
    rec2 = client.post(f"/api/partner/orders/{order_id}/as/edit",
                       data={"content": "문짝 처짐 + 경첩", "change_note": "경첩도", "defer_push": "1"}).get_json()["data"]["reception_log_id"]
    new_id = client.post(url, data={"as_log_id": rec2, **_file("hinge.jpg")}).get_json()["data"]["attachment_id"]
    client.post(f"/api/partner/orders/{order_id}/as/push", json={"change_note": "경첩도"})
    assert pushes[-1]["attachment_ids"] == [new_id] and pushes[-1]["change_note"] == "경첩도"


def test_second_as_first_push_is_not_a_resend():
    """2번째 AS 의 첫 PUSH 는 다시 보내기가 아니다 — [수정] 메모 없이 가고, 머리말은 본사 전송이 본문에 붙인다(D7 · M18)."""
    old = "2026-10-01T00:00:00+00:00"
    sd = {"channeltalk_push_as": {"pushed": True, "sent_at": old},
          "as_lifecycle": {"current_cycle_id": "c2", "cycles": [
              {"cycle_id": "c1", "opened_at": "2026-09-30T00:00:00", "transitions": []},
              {"cycle_id": "c2", "opened_at": "2026-11-13T00:00:00", "transitions": []}]}}
    order = SimpleNamespace(structured_data=sd)
    assert svc.push_change_note(order, "무시") == ""
    verdict = judge_as_push(sd)
    assert (verdict.resend, verdict.cycle_id, verdict.headline) == (False, "c2", "새 AS 접수 (2번째 AS)")
    sd["channeltalk_push_as"]["sent_at"] = "2026-11-13T01:00:00+00:00"  # 이 건에서 이미 보냄
    assert svc.push_change_note(order, "문 3짝") == "문 3짝"
    assert svc.push_change_note(order, "") == svc.DEFAULT_RESEND_NOTE
    assert judge_as_push(sd).headline == ""
    assert svc.push_change_note(SimpleNamespace(structured_data={}), "x") == ""  # 처음 보냄


# ── 창 값 · 목록 · 다른 회사 ─────────────────────────────────────────────────


def test_form_modes_and_other_company(app, world, pushes):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert client.get(f"/api/partner/orders/{order_id}/as").get_json()["data"]["mode"] is None  # 시공 전
    _to_stage(order_id, "COMPLETED")
    assert client.get(f"/api/partner/orders/{order_id}/as").get_json()["data"]["mode"] == "new"
    client.post(f"/api/partner/orders/{order_id}/as", data={"content": "거울 흔들림"})
    view = client.get(f"/api/partner/orders/{order_id}/as").get_json()["data"]
    assert view["mode"] == "edit" and view["content"] == "거울 흔들림" and view["push"]["pushed"] is True
    b = _client(app, db_session.get(User, world["partner_b"]))
    for method, path, kwargs in (("get", "", {}), ("post", "", {"data": {"content": "x"}}),
                                 ("post", "/edit", {"data": {"content": "x", "change_note": "y"}}),
                                 ("post", "/files", {"data": {"as_log_id": "x", **_file("a.jpg")}}),
                                 ("post", "/push", {"json": {}})):
        assert getattr(b, method)(f"/api/partner/orders/{order_id}/as{path}", **kwargs).status_code == 404, path


def test_aftercare_menu_lists_completed_and_open_as_with_buttons(app, world, pushes):
    done, client = _completed_order(app, world)
    open_as, _ = _completed_order(app, world)
    client.post(f"/api/partner/orders/{open_as}/as", data={"content": "x"})
    drawing = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_stage(drawing, "DRAWING")  # 대조군: 진행 중 주문은 이 메뉴에 없다
    html = client.get("/partner?aftercare=1").get_data(as_text=True)
    table = html[html.index('class="table table-sm table-hover'):]
    assert f'data-pp-as-open="/api/partner/orders/{done}/as">AS 접수</button>' in table
    assert f'data-pp-as-open="/api/partner/orders/{open_as}/as">AS 접수 수정</button>' in table
    assert f"#{drawing}<" not in table and 'id="ppAsModal"' in html
    assert 'href="/partner?aftercare=1"' in html  # 메뉴 "완공 사진 · AS"
    # 휴대폰 줄을 누르면 완공 · AS 탭이 바로 열린다(사용자 2026-11-13 "여기서 어디서 볼 수 있다는거야").
    assert f'href="/partner/orders/{done}#completion"' in html and f'href="/partner/orders/{open_as}#completion"' in html
    assert "눌러서 완공 사진 · AS 접수" in html


# ── AS 내역: 접수 내역 · 완료 내역(사용자 2026-11-13) ─────────────────────────


def test_completed_as_shows_reception_and_completion_history(app, world, pushes):
    order_id, client = _completed_order(app, world)
    client.post(f"/api/partner/orders/{order_id}/as", data={"content": "문 2짝 처짐"})
    client.post(f"/api/partner/orders/{order_id}/as/edit", data={"content": "문 3짝 처짐", "change_note": "2→3"})
    staff = _client(app, db_session.get(User, world["admin"]))
    assert staff.post(f"/api/orders/{order_id}/as/log", json={"type": "call", "text": "CLAUDE-TEST-내부 통화"}).status_code == 200
    assert staff.post(f"/api/orders/{order_id}/as/verdict",
                      json={"verdict": "resolved", "text": "경첩 3개 교체"}).status_code == 200
    assert staff.post(f"/api/orders/{order_id}/as/start", json={"reason": "방문", "description": "방문"}).status_code == 200
    assert staff.post(f"/api/orders/{order_id}/as/complete", json={"note": "고객 확인 끝"}).status_code == 200
    logs = _sd(order_id)["shipment"]["as_log"]
    by_type = {e["type"]: e["id"] for e in logs}
    for name, log_type in (("after.jpg", "verdict"), ("invoice.jpg", "call")):
        db_session.add(OrderAttachment(order_id=order_id, filename=name, file_type="image", category="as",
                                       as_log_id=by_type[log_type], file_size=10,
                                       storage_key=f"orders/{order_id}/as/{name}"))
    db_session.commit()
    html = client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    history = html[html.index("data-pp-as-history"):]
    assert "1번째 AS" in history and "접수 내역" in history and "완료 내역" in history
    assert "문 3짝 처짐" in history and "고친 기록 1번" in history and "문 2짝 처짐" in history
    # 완료 날짜는 실제 시계로 찍힌다 — 해를 글자로 못 박으면 다음 해 1월 1일부터 깨진다("완료 2026-" 이었다).
    assert "1차 완결" in history and re.search(r"완료 \d{4}-\d{2}-\d{2}", history)
    # 판정 사유 · 완료 메모는 우리 내부 글(2026-10-19 이력 탭 결정) — 결과(몇 차 완결)만 보인다.
    assert "경첩 3개 교체" not in html and "고객 확인 끝" not in html
    assert 'alt="after.jpg"' in history  # 처리 사진
    assert "invoice.jpg" not in html and "CLAUDE-TEST-내부 통화" not in html  # 통화 글 · 통화 줄 사진은 우리 몫
    # 대조군: 다른 회사는 이 주문 화면 자체를 못 연다.
    assert _client(app, db_session.get(User, world["partner_b"])).get(f"/partner/orders/{order_id}").status_code == 404


def test_list_marks_as_finished_orders_with_as_done_badge(app, world, pushes):
    """AS 가 끝난 완료 주문은 배지 "AS 완료" · 완료일(사용자 2026-11-13 "AS 완료 건인지 알아야") — 그냥 완료는 대조군."""
    finished, client = _completed_order(app, world)
    plain, _ = _completed_order(app, world)
    order = db_session.get(Order, finished)
    order.as_completed_date = "2026-11-12"  # 옛 주문처럼 AS 완료일 칸만 남은 경우도 잡는다
    db_session.commit()
    html = client.get("/partner?aftercare=1").get_data(as_text=True)
    row = html[html.index(f'data-pp-order-id="{finished}"'):]
    row = row[:row.index("</a>")]
    assert 'foms-stage-badge--as-done">AS 완료</span>' in row and "AS 완료 11-12 · 눌러서 AS 내역" in row
    other = html[html.index(f'data-pp-order-id="{plain}"'):]
    other = other[:other.index("</a>")]
    assert ">완료</span>" in other and "AS 완료" not in other
    detail = client.get(f"/partner/orders/{finished}").get_data(as_text=True)
    assert '<span class="pp-stage pp-stage--as-done">AS 완료' in detail


# ── 2번째 AS 접수 → 본사 AS PUSH 끝까지(채널톡 전송만 가짜) ───────────────────


@pytest.fixture
def real_as_push(monkeypatch):
    """본사 AS PUSH(``run_manual_push``)는 그대로 돌리고 채널톡 전송만 가짜로 받는다 — 실제로 보내지 않는다."""
    sent: list[dict] = []
    monkeypatch.setenv("CHANNEL_GROUP_AS", "group-as-test")
    monkeypatch.setattr(channel_integration, "is_configured", lambda: True)
    monkeypatch.setattr(channel_integration, "get_storage", lambda: SimpleNamespace(
        get_download_url=lambda key, expires_in=3600: f"https://cdn.test/{key}"))

    def _fake_dispatch(event_type, data, raise_on_error=False):
        sent.append(data)
        return {"success": True, "message_id": f"msg-partner-{len(sent)}"}

    monkeypatch.setattr(channel_integration, "dispatch_order_event", _fake_dispatch)
    return sent


def test_second_as_goes_to_as_room_as_new_reception_not_modified(app, world, real_as_push):
    """협력사 2번째 AS 접수가 본사 AS PUSH 를 끝까지 타고 [수정] 없이 "새 AS 접수 (2번째 AS)" 로 나간다(D7 · M18)."""
    order_id, client = _completed_order(app, world)
    url = f"/api/partner/orders/{order_id}/as"
    assert client.post(url, data={"content": "문짝 처짐"}).get_json()["data"]["push_sent"] is True
    staff = _client(app, db_session.get(User, world["admin"]))
    assert staff.post(f"/api/orders/{order_id}/as/start", json={"reason": "방문", "description": "방문"}).status_code == 200
    assert staff.post(f"/api/orders/{order_id}/as/complete", json={"note": "끝"}).status_code == 200

    resp = client.post(url, data={"content": "서랍 레일 고장"})

    assert resp.status_code == 200 and resp.get_json()["data"]["push_sent"] is True, resp.get_json()
    first, second = real_as_push
    assert first["is_retry"] is False and not first["text"].startswith("새 AS 접수")  # 대조: 첫 AS 는 머리말 없음
    assert second["is_retry"] is False and second["change_note"] == ""
    assert second["text"].startswith("새 AS 접수 (2번째 AS)\n\n") and "서랍 레일 고장" in second["text"]
    assert "[수정]" not in channel_policy.build_message_template("manual", second)
    sd = _sd(order_id)
    assert sd["channeltalk_push_as"]["as_cycle_id"] == sd["as_lifecycle"]["current_cycle_id"]
    assert sd["channeltalk_push_as"]["is_modified"] is False

    # 대조: 같은 건을 고치면 지금처럼 [수정] 으로 다시 나간다.
    assert client.post(f"{url}/edit", data={"content": "서랍 레일 2개 고장", "change_note": "1→2개"}).status_code == 200
    assert real_as_push[-1]["is_retry"] is True and real_as_push[-1]["change_note"] == "1→2개"
    assert not real_as_push[-1]["text"].startswith("새 AS 접수")
