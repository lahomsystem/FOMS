"""확정 뒤 품목 취소를 보안 기록에도 한 줄 남긴다(사장님 2026-12-02 답 244 "(가) 보안 기록 줄 더하기").

질문 창 설명: "품목 취소는 주문 기록에는 남지만 보안 기록(누가 언제 무엇을 했는지 모으는 표)에는 줄이 없습니다." →
"품목 취소를 보안 기록에도 한 줄 남깁니다."

같은 패키지의 [수정 시작] · [수정 취소](``erp_orders_drawing_fix``)와 같은 꼴 — ``log_access`` 를 취소 쓰기와 **같은 tx** 에 싣는다
(행위 코드 = 주문 기록 사건 이름, 대상 = 주문, 글 = "주문 #번호 (고객명) — 확정 뒤 제품 취소: 품목 · 사유"). 고객명은 감사 기록
선례(``order_audit_context`` — 고객명까지, 연락처 · 주소는 안 넣음)를 따른다. 막히거나(400 · 409) 같은 요청이 다시 오면 줄이 없다
(선례: 수정 시작 · 시공 끝 되돌리기도 실패는 쓰기와 함께 되감는다). 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from db import db_session
from foms.services.audit_message_display import action_label
from models import Order, SecurityLog
from tests.domains.test_drawing_confirm_partial import UID_B, _confirmed_order, _login, _order, _user

ACTION = "ITEM_CANCELLED_AFTER_CONFIRM"


def _rows(oid: int) -> list[SecurityLog]:
    db_session.expire_all()
    return db_session.query(SecurityLog).filter_by(action=ACTION, target_id=oid).all()


def _cancel(client, oid: int, body: dict | None = None, **headers):
    return client.post(f"/api/orders/{oid}/items/{UID_B}/cancel", json=body or {"reason": "customer_change"}, headers=headers)


def test_품목_취소는_보안_기록에_한_줄_남는다(client) -> None:
    user = _user("audit_cx_ok")
    user_id = user.id
    _login(client, user)
    oid, _k1, _k2 = _confirmed_order()
    assert _cancel(client, oid).status_code == 200
    rows = _rows(oid)
    assert len(rows) == 1
    log = rows[0]
    assert (log.user_id, log.target_type) == (user_id, "order")
    assert log.message == f"주문 #{oid} (부분고객) — 확정 뒤 제품 취소: 보테가 슬라이딩장 · 고객 변심"
    assert log.detail["customer_name"] == "부분고객"
    assert [c["uid"] for c in log.detail["cancels"]] == [UID_B]
    assert "phone" not in log.detail and "010-8" not in log.message  # 연락처는 안 싣는다(선례)


def test_행위_코드에_업무_이름이_있다() -> None:
    assert action_label(ACTION) == "확정 뒤 제품 취소"


def test_대조군_막힌_취소는_줄이_없다(client) -> None:
    """확정 전(400) · 버전 어긋남(409)은 쓰기와 함께 되감는다 — 보안 기록도 없다."""
    _login(client, _user("audit_cx_no"))
    early, _k1, _k2 = _order()
    assert _cancel(client, early).status_code == 400
    oid, _k1, _k2 = _confirmed_order()
    stale = int(db_session.get(Order, oid).mutation_version or 0) + 7
    assert _cancel(client, oid, **{"If-Match": str(stale)}).status_code == 409
    assert _rows(early) == [] and _rows(oid) == []


def test_같은_요청이_다시_와도_한_줄(client) -> None:
    _login(client, _user("audit_cx_twice"))
    oid, _k1, _k2 = _confirmed_order()
    key = {"Idempotency-Key": "audit-cx-same-1"}
    assert _cancel(client, oid, **key).status_code == 200
    assert _cancel(client, oid, **key).status_code == 200
    assert len(_rows(oid)) == 1
