"""남은 주문 버리기 · 다시 결제 표시 주소."""

from __future__ import annotations

import logging

from flask import jsonify, request, session

from foms.areas.naver.service.failure_reason import _failure_reason
from foms.areas.naver.service.ghost_orders import find_ghost_orders
from foms.areas.naver.service.repay_marks import (
    clear_repay_expected,
    clear_repay_settled,
    read_repay_expected,
    set_repay_expected,
    set_repay_settled,
)
from foms.areas.naver_desk.routes.viewer import _request_role
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_workbench_enabled
from foms.services.orders.soft_delete import soft_delete_order
from models import Order, User

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger("foms.web.admin.naver_ingest")


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_ghost_discard(order_id: int):
    """유령 주문을 **취소 처리**한다 — 휴지통으로 (R-2 · 2026-08-25).

    네이버 결제가 전부 취소됐는데 살아 있는 ERP 주문을 접는다. hard delete 가 아니라
    soft delete 라 휴지통에서 복구된다 — 그래서 불가역 4종 세트 모달을 두지 않고
    확인창 1회로 끝낸다(사용자 결정 D-3).

    **띠에 뜬 주문만 받는다.** 목록 밖 주문 id 를 받아 지우면 이 라우트가 범용 삭제
    경로가 되는데, 그건 주문 화면의 일이고 권한 규칙도 다르다.

    **접수 이후 단계도 접을 수 있다 — 단 관리자가 사유를 적어야 한다**(사용자 결정
    2026-09-02). 예전에는 접수 단계만 열어 뒀는데, 그러면 결제가 확정 취소된 죽은
    주문이 실측·도면 대시보드에 영원히 남았다(#5088). 재결제 짝이 없으면 승계할 곳도
    없다. 휴지통은 복구되므로 잃는 것은 없고, 남겨야 할 것은 **왜 접었나**다.

    바뀌지 않는 조건은 하나다: **네이버가 취소를 확정한 건만** 접는다. 확정 전에 접으면
    취소가 거부됐을 때 살아 있어야 할 주문이 휴지통에 있다.
    """

    # 워크벤치 전용 기능이다 — 게이트를 끄는 것이 롤백 경로이므로 라우트도 함께 닫는다.
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 취소 처리를 할 수 없습니다."}), 403

    db = get_db()
    ghosts = find_ghost_orders(db, limit=1000)
    target = next((row for row in ghosts["rows"] if row["order_id"] == int(order_id)), None)
    if target is None:
        return jsonify({"success": False, "data": None,
                        "error": "이 주문은 '네이버 결제가 전부 취소된 주문' 목록에 없습니다."}), 400
    # 확정 전 클레임에는 절대 열지 않는다. `can_discard` 가 이미 같은 판정을 담지만,
    # 이 라우트는 **되돌리기 어려운 동작**이라 목록 계산이 나중에 바뀌어도 조용히 열리지
    # 않게 여기서 한 번 더 잠근다(2026-08-28).
    if target.get("claim_phase") != "done":
        return jsonify({"success": False, "data": None,
                        # 꼬리 훈수만 뗀 사본 — ghost_orders.py:233 과 같은 문장.
                        "error": "네이버가 아직 취소를 확정하지 않았습니다."}), 400
    # 재결제 예정 표시가 있으면 접지 않는다 — 표시를 풀어야 열린다(사용자 결정 2026-09-14).
    # `can_discard` 가 이미 같은 판정을 담지만, 여기는 되돌리기 어려운 동작이라 사유 문장을
    # 사람 말로 한 겹 더 낸다(목록 계산이 나중에 바뀌어도 조용히 열리지 않게).
    if target.get("repay_expected"):
        return jsonify({"success": False, "data": None,
                        "error": "재결제 예정으로 표시돼 있습니다 — 표시를 풀고 다시 누르세요."}), 400
    if not target["can_discard"]:
        return jsonify({"success": False, "data": None,
                        "error": f"{target['discard_block']} — 재결제로 정리하세요."}), 400

    # 접수 이후 단계는 **관리자 + 사유 문장**이 있어야 접힌다. 화면도 같은 조건으로
    # 사유 칸을 띄운다 — 한쪽만 좁히면 열린 버튼이 400 을 받는다.
    note = str((request.get_json(silent=True) or {}).get("reason") or "").strip()[:500]
    if target.get("discard_needs_reason"):
        if _request_role() != "ADMIN":
            return jsonify({"success": False, "data": None,
                            "error": f"{target['status_label']} 단계라 이력이 붙어 있습니다 — "
                                     "관리자만 사유를 적고 접을 수 있습니다."}), 403
        if not note:
            return jsonify({"success": False, "data": None,
                            "error": "왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 "
                                     "실측·도면 기록이 함께 화면에서 사라집니다."}), 400

    reason_text = "네이버 결제 전부 취소 — 워크벤치에서 정리"
    if note:
        reason_text = f"{reason_text} ({note})"
    try:
        soft_delete_order(db, order_id=int(order_id),
                          actor_user_id=int(session.get("user_id") or 0),
                          reason=reason_text)
        db.commit()
    except Exception as exc:  # noqa: BLE001 - 실패 사유를 사람에게 그대로 보여준다
        db.rollback()
        logger.warning("[NAVER] 유령 주문 취소 처리 실패 order=%s: %s", order_id, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 유령 주문 취소 처리 (order {order_id}, 결제 전부 취소)",
        session.get("user_id"),
        action="NAVER_INGEST_GHOST_DISCARD",
        target_type="order", target_id=int(order_id),
        detail={"order_id": int(order_id),
                "naver_order_nos": target["naver_order_nos"],
                "naver_amount_total": target["naver_amount_total"],
                # 접수 이후 단계를 접은 건은 **왜 접었나**가 유일한 방어선이다.
                "stage": target["status"],
                "discard_note": note},
    )
    return jsonify({"success": True,
                    "data": {"order_id": int(order_id), "discarded": True},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_ghost_repay_expected(order_id: int):
    """유령 주문에 **재결제 예정** 표시를 켜고 끈다 (2026-09-14).

    `네이버 결제가 전부 취소된 주문` 띠에는 고객이 다시 결제하기로 한 건이 섞여 있다.
    재결제가 아직 네이버 큐에 들어오지 않았으면 짝 찾기는 구조적으로 `없음` 을 낸다 —
    **시스템이 알 수 없는 사실**이라 사람이 손으로 표시한다.

    표시가 켜져 있는 동안 휴지통 버튼이 잠긴다. 접어 버리면 재결제가 들어왔을 때 붙일
    주문이 휴지통에 있기 때문이다. 표시는 **되돌릴 수 있어** 휴지통보다 문턱이 낮다 —
    이 화면을 쓰는 사람 누구나 켜고 끈다(사용자 결정 2026-09-14).

    푸는 길은 둘이다. 사람이 여기서 `expected=false` 로 끄거나, 재결제가 **실제로 그
    주문에 붙는 순간** 저절로 풀린다(:func:`naver_ingest_attach_order` 와
    :func:`repay_reconcile.run_reconcile` 가 붙이는 자리에서 표시를 지운다).

    **켤 때만 띠에 뜬 주문으로 제한한다.** 목록 밖 주문 id 로 표시를 켜면 이 라우트가
    범용 쓰기 경로가 되는데, 그건 주문 화면의 일이고 권한 규칙도 다르다(휴지통 라우트와
    같은 규율). **푸는 요청에는 그 관문을 걸지 않는다** — 표시가 켜진 주문이 붙이기 없이
    모집단을 벗어나면(클레임 거부·철회로 전부 취소가 아니게 되는 등) 띠에서 행이 사라지고
    pane 버튼은 400 이라 푸는 길이 없어진다. 그러면 판정이 `접을 수 없음` 에 영영 물린다.
    푸는 것은 파괴적이지 않으니 관문을 걸 이유가 없다.

    **클레임 확정 전이어도 표시는 허용한다.** 표시는 파괴적이지 않고, 확정 전 건이야말로
    재결제 예정이 흔하다 — 휴지통 라우트의 확정 검사를 여기에 복사하지 않는다.
    """

    # 워크벤치 전용 기능이다 — 게이트를 끄는 것이 롤백 경로이므로 라우트도 함께 닫는다.
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 재결제 예정 표시를 할 수 없습니다."}), 403

    db = get_db()
    payload = request.get_json(silent=True) or {}
    expected = bool(payload.get("expected"))
    note = str(payload.get("note") or "").strip()[:200]

    if expected:
        ghosts = find_ghost_orders(db, limit=1000)
        target = next((row for row in ghosts["rows"] if row["order_id"] == int(order_id)), None)
        if target is None:
            return jsonify({"success": False, "data": None,
                            "error": "이 주문은 '네이버 결제가 전부 취소된 주문' 목록에 없습니다."}), 400

    order = db.get(Order, int(order_id))
    if order is None:
        return jsonify({"success": False, "data": None,
                        "error": "주문을 찾을 수 없습니다."}), 400

    if expected:
        # 화면에 그대로 찍히는 이름이다. ``session["username"]`` 은 로그인 아이디라
        # 담당자 이름 자리에 계정 id 가 뜬다 — 저장소 관례대로 ``User.name`` 을 먼저 읽고
        # 없을 때만 아이디로 물러선다.
        user = db.get(User, int(session.get("user_id") or 0))
        mark = set_repay_expected(order,
                                  actor_user_id=int(session.get("user_id") or 0),
                                  actor_name=str(getattr(user, "name", "")
                                                 or session.get("username") or ""),
                                  note=note)
    else:
        # 지울 게 없으면 ``False`` 라 아무 일도 하지 않는다 — 호출이 무해하다.
        clear_repay_expected(order)
        mark = None
    db.commit()

    log_access(
        f"네이버 유령 주문 재결제 예정 {'표시' if expected else '해제'} (order {order_id})",
        session.get("user_id"),
        action="NAVER_INGEST_GHOST_REPAY_EXPECTED",
        target_type="order", target_id=int(order_id),
        detail={"order_id": int(order_id), "expected": expected, "note": note},
    )
    return jsonify({"success": True,
                    "data": {"order_id": int(order_id), "repay_expected": mark},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_ghost_repay_settled(order_id: int):
    """재결제 예정 주문을 **사람이 손으로 끝낸다** (2026-10-01).

    네이버 취소 뒤 회사 계좌로 직접 받은 주문은 재결제가 네이버 큐에 영영 안 들어와
    '재결제 예정' 표시가 저절로 풀리지 않는다 — 띠에 영원히 남았다(#5374). 시스템이
    확인할 수 없는 사실이라 사람이 메모(필수)를 남기고 끝낸다(사용자 결정 2026-10-01).

    * 끝내기(``settled=true``)는 **재결제 예정 표시가 있는 주문만** 받는다. 순서를
      하나로 정해 두면 "표시 → 끝냄" 두 기록이 늘 함께 남는다.
    * 되돌리기(``settled=false``)는 관문 없이 받는다 — 끝낸 주문은 띠에서 빠지므로
      pane 에서만 풀 수 있고, 푸는 것은 파괴적이지 않다.
    """

    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 재결제 받음 처리를 할 수 없습니다."}), 403

    db = get_db()
    payload = request.get_json(silent=True) or {}
    settled = bool(payload.get("settled"))
    note = str(payload.get("note") or "").strip()[:200]

    order = db.get(Order, int(order_id))
    if order is None:
        return jsonify({"success": False, "data": None,
                        "error": "주문을 찾을 수 없습니다."}), 400

    if settled:
        if not read_repay_expected(order):
            return jsonify({"success": False, "data": None,
                            "error": "재결제 예정으로 표시된 주문만 받음 처리할 수 있습니다."}), 400
        if not note:
            return jsonify({"success": False, "data": None,
                            "error": "어떻게 받았는지 한 줄 적어 주세요 (예: 10-01 계좌 입금, 입금자 이름)."}), 400
        user = db.get(User, int(session.get("user_id") or 0))
        mark = set_repay_settled(order,
                                 actor_user_id=int(session.get("user_id") or 0),
                                 actor_name=str(getattr(user, "name", "")
                                                or session.get("username") or ""),
                                 note=note)
    else:
        clear_repay_settled(order)
        mark = None
    db.commit()

    log_access(
        f"네이버 유령 주문 재결제 {'받음 처리' if settled else '받음 되돌리기'} (order {order_id})",
        session.get("user_id"),
        action="NAVER_INGEST_GHOST_REPAY_SETTLED",
        target_type="order", target_id=int(order_id),
        detail={"order_id": int(order_id), "settled": settled, "note": note},
    )
    return jsonify({"success": True,
                    "data": {"order_id": int(order_id), "repay_settled": mark},
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_ghost_discard": naver_ingest_ghost_discard,
    "admin.naver_ingest_ghost_repay_expected": naver_ingest_ghost_repay_expected,
    "admin.naver_ingest_ghost_repay_settled": naver_ingest_ghost_repay_settled,
}
