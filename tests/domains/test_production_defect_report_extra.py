"""생산 불량 ③단계 — 알리기 길이 메모 · 사진(첨부 번호)을 같이 받는다(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md``
§2-2 · §3-4 · §3-5 · §4-1 · §4-3 · §5-6 · §8-1 ③, 사장님 답 132 "사진과 메모 둘 다" · 139 "작은 창에서 한꺼번에" · 161 운영 스위치는 뒤에).

되돌리면 실패: 스위치 기본이 켜짐 · 메모 · 첨부 번호가 새 표 줄에 안 들어감 · 메모 글이 사건 내용 · 주문 안 기록 · 감사에 실림 ·
남의 주문 첨부 · 다른 분류 · 지운 첨부 · 남이 올린 첨부 · 이미 다른 불량에 붙은 첨부 · 그림 아닌 첨부를 받음 · 100자 넘는 메모를 받음 ·
스위치가 꺼졌는데 메모 · 사진을 조용히 버리고 200 · 거절했는데 줄 · 사건 · 주문 버전이 바뀜 · 같은 열쇠로 다시 온 요청(사진 붙음)이 거절됨.
이름은 모두 지어낸 값이다(박반장 · 박엣지 · 정관리 · 정하늘).
"""
from __future__ import annotations

import datetime
import json

import pytest

from db import db_session
from foms.services.production import defect_board
from models import Order, OrderAttachment, OrderEvent, ProductionDefect, SecurityLog
from tests.support.production_factory_seed import factory_user
from tests.support.production_part_claim_seed import login, make_order, make_user

EXTRA = defect_board.EXTRA_ENV
MEMO = "문짝 모서리가 찍혔어요"


@pytest.fixture(autouse=True)
def _extra_on(monkeypatch):
    monkeypatch.setenv(EXTRA, "on")


def _photo(order_id: int, user_id: int | None, *, category: str = "production", file_type: str = "image",
           deleted: bool = False) -> int:
    att = OrderAttachment(order_id=order_id, filename="defect.jpg", file_type=file_type, category=category, file_size=10,
                          storage_key=f"orders/{order_id}/production/defect/p{datetime.datetime.now().timestamp()}.jpg",
                          user_id=user_id, deleted_at=datetime.datetime(2026, 12, 1, 1, 0) if deleted else None)
    db_session.add(att)
    db_session.commit()
    return att.id


def _report(client, order_id: int, body: dict, key: str | None = None):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(f"/api/orders/{order_id}/production/defect", json={"reason": "파손", **body}, headers=headers)


def _rows(order_id: int) -> list[ProductionDefect]:
    db_session.expire_all()
    return db_session.query(ProductionDefect).filter_by(order_id=order_id).order_by(ProductionDefect.id).all()


def _events(order_id: int) -> list[OrderEvent]:
    return db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="PRODUCTION_DEFECT_REPORTED").all()


def _version(order_id: int) -> int:
    db_session.expire_all()
    return db_session.get(Order, order_id).mutation_version


def _refused(resp, code: str, status: int = 400) -> None:
    body = resp.get_json()
    assert resp.status_code == status, body
    assert body["success"] is False and body["data"]["code"] == code and body["error"], body


# --------------------------------------------------------------------------- #
# 스위치(§5-6)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value", [None, "", "off", "0"])
def test_extra_switch_is_off_by_default(monkeypatch, value):
    monkeypatch.delenv(EXTRA, raising=False)
    if value is not None:
        monkeypatch.setenv(EXTRA, value)
    assert EXTRA == "FOMS_PRODUCTION_DEFECT_EXTRA" and defect_board.MEMO_MAX == 100
    assert defect_board.extra_on() is False


def test_extra_switch_turns_on():
    assert defect_board.extra_on() is True


# --------------------------------------------------------------------------- #
# 메모 · 사진이 줄에 들어간다 — 메모 글은 사건 · 주문 안 기록 · 감사에 없다(§3-4)
# --------------------------------------------------------------------------- #
def test_memo_and_photo_go_to_the_row_and_nowhere_else(client):
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    photo = _photo(order.id, lead.id)
    login(client, lead)
    resp = _report(client, order.id, {"memo": "  문짝 모서리가\n찍혔어요  ", "attachment_id": photo})
    assert resp.status_code == 200, resp.get_json()
    [row] = _rows(order.id)
    assert (row.memo, row.attachment_id) == (MEMO, photo)  # 한 줄로(줄바꿈 · 겹친 빈칸 → 빈칸 하나)
    assert resp.get_json()["data"]["defect_id"] == row.id
    [event] = _events(order.id)
    assert event.payload["has_memo"] is True and event.payload["has_photo"] is True
    assert "찍혔" not in json.dumps(event.payload, ensure_ascii=False)
    saved = db_session.get(Order, order.id).structured_data
    assert "찍혔" not in json.dumps(saved, ensure_ascii=False)
    entry = saved["production"]["defects"][-1]
    assert set(entry) == {"reason", "at", "by_name", "defect_id"}  # 주문 안 기록 꼴 그대로
    audits = db_session.query(SecurityLog).filter(SecurityLog.action == "PRODUCTION_DEFECT_REPORTED",
                                                  SecurityLog.target_id == str(order.id)).all()
    assert len(audits) == 1 and "찍혔" not in json.dumps([(a.message, a.detail) for a in audits], ensure_ascii=False, default=str)
    assert audits[0].detail["has_memo"] is True and audits[0].detail["has_photo"] is True


def test_memo_only_and_reason_only(client):
    edge = make_user("박엣지", part="edge")
    order = make_order(1)
    login(client, edge)
    assert _report(client, order.id, {"memo": MEMO}).status_code == 200
    assert _report(client, order.id, {}).status_code == 200  # 사유만(창에서 [알리기])
    assert _report(client, order.id, {"memo": "   ", "attachment_id": None}).status_code == 200  # 빈 메모 · 빈 사진 = 사유만
    rows = _rows(order.id)
    assert [(r.memo, r.attachment_id) for r in rows] == [(MEMO, None), (None, None), (None, None)]
    flags = [(e.payload["has_memo"], e.payload["has_photo"]) for e in sorted(_events(order.id), key=lambda e: e.id)]
    assert flags == [(True, False), (False, False), (False, False)]


def test_memo_up_to_100_and_over_is_refused(client):
    login(client, make_user("박엣지", part="edge"))
    order = make_order(1)
    assert _report(client, order.id, {"memo": "가" * 100}).status_code == 200
    before = _version(order.id)
    _refused(_report(client, order.id, {"memo": "가" * 101}), "MEMO_TOO_LONG")
    assert _report(client, order.id, {"memo": "가" * 101}).get_json()["error"] == "메모는 100자까지 적을 수 있어요."
    _refused(_report(client, order.id, {"memo": {"x": 1}}), "MEMO_BAD")
    assert len(_rows(order.id)) == 1 and len(_events(order.id)) == 1 and _version(order.id) == before


# --------------------------------------------------------------------------- #
# 사진 첨부 검사(§4-1 — 그 주문 · '생산' 분류 · 그림 · 안 지움 · 요청한 사람이 올림 · 다른 불량에 안 붙음)
# --------------------------------------------------------------------------- #
def _bad_photo_cases(lead_id: int, other_id: int, order_id: int, other_order_id: int) -> dict[str, int]:
    used = _photo(order_id, lead_id)
    db_session.add(ProductionDefect(order_id=order_id, reason="기타", reported_at=datetime.datetime(2026, 12, 1, 1, 0),
                                    attachment_id=used))
    db_session.commit()
    return {
        "남의 주문 첨부": _photo(other_order_id, lead_id),
        "다른 분류": _photo(order_id, lead_id, category="construction"),
        "지운 첨부": _photo(order_id, lead_id, deleted=True),
        "남이 올린 첨부": _photo(order_id, other_id),
        "올린 사람 모름": _photo(order_id, None),
        "이미 다른 불량에 붙음": used,
        "그림 아님": _photo(order_id, lead_id, file_type="video"),
    }


def test_bad_photos_are_refused_and_write_nothing(client, caplog):
    lead = factory_user("박반장", factory=1, lead=True)
    other = make_user("박엣지", part="edge")
    order, other_order = make_order(1), make_order(1)
    cases = _bad_photo_cases(lead.id, other.id, order.id, other_order.id)
    login(client, lead)
    before_rows, before_version = len(_rows(order.id)), _version(order.id)
    for name, aid in cases.items():
        resp = _report(client, order.id, {"memo": MEMO, "attachment_id": aid}, key=f"bad-{name}")
        _refused(resp, "PHOTO_BAD")
        assert resp.get_json()["error"] == "사진을 다시 찍어 주세요.", name
    for bad in ("abc", True, -3, 0, 1.5, 999999):
        _refused(_report(client, order.id, {"attachment_id": bad}), "PHOTO_BAD")
    assert len(_rows(order.id)) == before_rows and _events(order.id) == [] and _version(order.id) == before_version
    assert [record.getMessage() for record in caplog.records if record.levelname == "ERROR"] == []  # 막은 것은 오류가 아니다
    # 대조군: 같은 사람이 그 주문에 올린 '생산' 그림은 받는다
    good = _photo(order.id, lead.id)
    assert _report(client, order.id, {"attachment_id": good}).status_code == 200
    assert _rows(order.id)[-1].attachment_id == good


def test_same_key_again_with_photo_is_the_same_defect(client):
    """알리기 응답만 못 받고 다시 누름 = 같은 열쇠 · 같은 첨부 번호 — 줄 1 · 같은 번호(두 번째가 '이미 붙은 첨부'로 거절되면 안 된다)."""
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    photo = _photo(order.id, lead.id)
    login(client, lead)
    body = {"memo": MEMO, "attachment_id": photo}
    first, second = _report(client, order.id, body, key="k-1"), _report(client, order.id, body, key="k-1")
    assert first.status_code == 200 and second.status_code == 200, second.get_json()
    assert first.get_json()["data"]["defect_id"] == second.get_json()["data"]["defect_id"]
    assert len(_rows(order.id)) == 1 and len(_events(order.id)) == 1


# --------------------------------------------------------------------------- #
# 스위치 꺼짐 — 메모 · 사진이 오면 400(조용히 버리지 않는다), 사유만은 지금처럼
# --------------------------------------------------------------------------- #
def test_switch_off_refuses_memo_or_photo(client, monkeypatch):
    monkeypatch.delenv(EXTRA, raising=False)
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    photo = _photo(order.id, lead.id)
    login(client, lead)
    before = _version(order.id)
    for body in ({"memo": MEMO}, {"attachment_id": photo}, {"memo": MEMO, "attachment_id": photo}):
        _refused(_report(client, order.id, body), "DISABLED")
    assert _rows(order.id) == [] and _events(order.id) == [] and _version(order.id) == before
    assert _report(client, order.id, {}).status_code == 200  # 사유만은 지금 그대로
    [event] = _events(order.id)
    assert "has_memo" not in event.payload and "has_photo" not in event.payload  # 꺼짐 = 사건 내용도 지금 꼴 그대로
