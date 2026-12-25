"""네이버 주문을 우리 주문에 붙이고 떼는 주소."""

from __future__ import annotations

import logging

from typing import Any

from flask import jsonify, request, session, url_for
from sqlalchemy.orm import Session

from foms.areas.naver.service.attach import attach_link_to_order, detach_link_from_order, undo_created_order
from foms.areas.naver.service.extra_payments import ATTACHABLE_RELATIONS
from foms.areas.naver.service.failure_reason import _failure_reason
from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver.service.order_candidates import find_order_candidates
from foms.areas.naver.service.promotion import PromotionError
from foms.areas.naver.service.repay_marks import clear_repay_expected
from foms.areas.naver.service.repay_reconcile import ReconcileError, deposit_guidance, run_gate, run_reconcile
from foms.areas.naver_act.schemas.events import ATTACH_EVENT_TYPE, DETACH_EVENT_TYPE
from foms.areas.naver_desk.routes.viewer import _request_role
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_workbench_enabled
from models import Order, OrderEvent

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger("foms.web.admin.naver_ingest")


def _record_link_history(db: Session, *, order_id: int, link_id: int, event_type: str,
                         relation: str, summary: dict[str, Any]) -> None:
    """붙이기·되돌리기를 **주문 변경 이력**(``OrderEvent``)에 1건 남긴다 (스펙 2026-08-24 R3).

    주문 상태·단계는 한 글자도 건드리지 않는다 — 재결제로 원 네이버 주문이 취소돼도 FOMS
    주문은 살아 있고, 남길 것은 "무엇이 얼마 붙었나"라는 사실뿐이다(안 B).
    **append-only** — 되돌리기는 금액 기록만 걷어내고 붙임 이벤트는 지우지 않는다.

    호출자의 트랜잭션에 그대로 얹는다(commit 은 호출자 소유). 이력을 따로 커밋하면
    "붙었는데 이력이 없는" 상태가 새로 생기는데, 그것이 바로 R3 가 없애려는 결함이다.

    Args:
        db: 호출자 DB 세션(commit 하지 않는다).
        order_id: 이력을 붙일 FOMS 주문 id.
        link_id: 사람이 누른 기준 수집 링크 id.
        event_type: :data:`ATTACH_EVENT_TYPE` 또는 :data:`DETACH_EVENT_TYPE`.
        relation: 관계값(``ADDON``/``REPAY``).
        summary: :func:`summarize_link_household` 결과(집 요약).

    Returns:
        None — 실패는 예외로 올라가 호출자의 rollback 에 걸린다.
    """
    db.add(OrderEvent(
        order_id=int(order_id),
        event_type=event_type,
        payload={
            "relation": relation,
            "link_id": int(link_id),
            "external_order_no": summary.get("external_order_no") or "",
            "product_order_count": int(summary.get("product_order_count") or 0),
            "amount_total": int(summary.get("amount_total") or 0),
        },
        created_by_user_id=session.get("user_id"),
    ))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_attach_order(link_id: int):
    """수집분을 **기존 주문에 붙인다** (T16-E) — 차액 결제·재결제.

    새 주문을 만들지 않는다. 수집 판정이 결제완료 하나뿐이라 재결제·차액 결제도 새 집으로
    들어오는데, 그대로 "주문 만들기"를 누르면 같은 고객의 시공 건이 둘로 갈린다.

    관계 판정은 **사람이** 한다(후보 제시는 :mod:`order_candidates`). 이 라우트는 사람이
    고른 결과를 받아 적을 뿐이다.
    """

    payload = request.get_json(silent=True) or {}
    try:
        order_id = int(payload.get("order_id") or 0)
    except (TypeError, ValueError):
        order_id = 0
    relation = str(payload.get("relation") or "").strip().upper()
    if order_id <= 0:
        return jsonify({"success": False, "data": None, "error": "붙일 주문을 지정하세요."}), 400

    db = get_db()
    try:
        # 집 요약은 **변경 전에** 뽑는다 — 붙인 뒤에는 대상 집합·관계값이 이미 바뀌어 있다.
        history = summarize_link_household(db, link_id=link_id)
        attached, target_order_id, changed = attach_link_to_order(
            db, link_id=link_id, order_id=order_id, relation=relation,
            actor_user_id=session.get("user_id"))
        # 같은 버튼을 두 번 누르면 두 번째는 **아무것도 바꾸지 않는다**(금액 기록은 원래
        # 멱등). 그런데도 이력에 줄이 쌓이면 담당자가 "두 번 붙었나?" 를 의심하게 된다 —
        # 주문 변경 이력은 **무엇이 바뀌었나**를 말하는 자리다(2026-08-25 정책 확정).
        # 누가 눌렀는가는 아래 log_access 가 누른 횟수만큼 그대로 남긴다(감사 축은 불변).
        if changed:
            _record_link_history(db, order_id=target_order_id, link_id=link_id,
                                 event_type=ATTACH_EVENT_TYPE, relation=relation,
                                 summary=history)
        # 재결제가 실제로 그 주문에 붙었으면 '재결제 기다림' 표시는 사실이 아니다 —
        # 여기서 저절로 풀린다(관계와 무관: 붙은 순간 기다림이 끝난다).
        target_order = db.get(Order, int(target_order_id))
        if target_order is not None:
            clear_repay_expected(target_order)
        db.commit()
    except PromotionError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001 - 실패 사유를 사람에게 그대로 보여준다
        db.rollback()
        logger.warning("[NAVER] 기존 주문 연결 실패 link=%s order=%s: %s",
                       link_id, order_id, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 수집분 기존 주문 연결 (link {link_id} → order {target_order_id}, {relation})",
        session.get("user_id"),
        action="NAVER_INGEST_ATTACH_ORDER",
        target_type="order", target_id=target_order_id,
        detail={"link_id": link_id, "order_id": target_order_id,
                "relation": relation, "attached": attached},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "order_id": target_order_id,
                             "relation": relation, "attached": attached,
                             "edit_url": url_for("order_edit.edit_order",
                                                 order_id=target_order_id, open="erp-order")},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_repay_reconcile(link_id: int):
    """**재결제 정리** — 붙이기와 ERP 기존 주문 처리를 한 트랜잭션으로 (R-3 · 2026-08-25).

    갈래 둘 중 하나를 실행한다:

    * ``SUCCEED`` 승계 — 새 집을 기존 주문에 붙인다. 주문은 그대로 두고 예약금은
      **안내만** 한다(D-1 확정 — 시스템이 넣지 않는다).
    * ``DISCARD`` 취소 처리 — 기존 주문을 휴지통으로 보낸다(soft delete). **붙이지 않는다** —
      휴지통에 든 주문에 새 집을 묶으면 ``주문 만들기`` 가 막힌다.

    **네이버로 나가는 호출은 0 이다.** 옛 결제 취소는 고객이 하거나 판매자센터에서 한다
    (스펙 §2.5 개정 — 불가역을 시스템이 대신 눌러 주지 않는다).

    **후보 목록에 있는 주문만 받는다.** 목록 밖 주문 id 를 받아 처리하면 이 라우트가 범용
    삭제·연결 경로가 되는데, 그건 주문 화면의 일이고 권한 규칙도 다르다.
    """

    # 워크벤치 전용 기능이다 — 게이트를 끄는 것이 롤백 경로이므로 라우트도 함께 닫는다.
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 정리를 할 수 없습니다."}), 403

    payload = request.get_json(silent=True) or {}
    try:
        order_id = int(payload.get("order_id") or 0)
    except (TypeError, ValueError):
        order_id = 0
    relation = str(payload.get("relation") or "").strip().upper()
    fork = str(payload.get("fork") or "").strip().upper()
    # 접수 이후 단계를 접는 건은 **왜 접었나**가 유일한 방어선이다(유령 띠와 같은 규칙).
    discard_reason = str(payload.get("reason") or "").strip()[:500]
    if order_id <= 0:
        return jsonify({"success": False, "data": None, "error": "정리할 주문을 지정하세요."}), 400

    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": f"수집 기록을 찾을 수 없습니다 (link {link_id})."}), 400

    candidate = next((row for row in find_order_candidates(db, link)
                      if int(row["order_id"]) == order_id), None)
    if candidate is None:
        return jsonify({"success": False, "data": None,
                        "error": "이 건의 기존 주문 후보가 아닙니다. 화면을 새로 고친 뒤 "
                                 "다시 고르세요."}), 400

    # 옛 결제가 확정 전이면 **되돌리기 어려운 동작**이라 여기서 한 번 더 잠근다 —
    # 후보 계산이 나중에 바뀌어도 조용히 열리지 않게 한다(유령 띠 라우트와 같은 규율).
    claim_code = str(candidate.get("naver_claim_code") or "")
    can_run, run_block = run_gate(claim_code)
    if not can_run:
        return jsonify({"success": False, "data": None, "error": f"{run_block}."}), 400
    is_admin = _request_role() == "ADMIN"

    try:
        # 집 요약은 **변경 전에** 뽑는다 — 붙인 뒤에는 대상 집합·관계값이 이미 바뀌어 있다.
        history = summarize_link_household(db, link_id=link_id)
        result = run_reconcile(db, link_id=link_id, order_id=order_id, relation=relation,
                               fork=fork, actor_user_id=session.get("user_id"),
                               claim_code=claim_code, discard_reason=discard_reason,
                               actor_is_admin=is_admin)
        # 붙이기가 실제로 무언가를 바꿨을 때만 주문 변경 이력에 줄을 남긴다
        # (같은 버튼 두 번 = 이력 한 줄 — 2026-08-25 정책). 감사 축은 아래 log_access.
        if result["fork"] == "SUCCEED" and result["changed"]:
            _record_link_history(db, order_id=result["order_id"], link_id=link_id,
                                 event_type=ATTACH_EVENT_TYPE, relation=relation,
                                 summary=history)
        # 여기 한 번의 커밋이 이 흐름의 전부다 — 둘 다 되거나 둘 다 안 된다.
        db.commit()
    except (ReconcileError, PromotionError) as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001 - 실패 사유를 사람에게 그대로 보여준다
        db.rollback()
        logger.warning("[NAVER] 재결제 정리 실패 link=%s order=%s fork=%s: %s",
                       link_id, order_id, fork, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    order = db.get(Order, int(order_id))
    # 예약금 안내는 **승계일 때만** 뜻이 있다(취소 처리는 주문이 휴지통으로 간다).
    deposit = (deposit_guidance(order, new_amount=candidate.get("new_amount_total") or 0,
                                relation=relation,
                                current_claim_code=candidate.get("current_claim_code") or "")
               if order is not None and result["fork"] == "SUCCEED" else None)

    # 감사 detail 은 **호출 밖에서** 만든다. 칸이 여덟이라 인자 안에 두면 이 파일에서
    # 가장 긴 ``log_access`` 가 되고(1,100자 남짓), 어느 칸이 무엇인지 설명하는 주석이
    # 인자 목록 한가운데 끼어 호출의 뼈대(무엇을·누가·어떤 action)가 안 보인다.
    # 값도 인자 순서도 그대로고, 행위자(``session.get("user_id")``)도 여전히 인자다 —
    # 행위자 게이트(``tests/.../test_naver_refresh_all.py``)가 검사하는 계약은 그대로
    # 강제된다.
    audit_detail = {
        "link_id": link_id, "order_id": int(order_id), "relation": relation,
        "fork": result["fork"], "attached": result["attached"],
        "discarded": result["discarded"],
        # 접수 이후 단계를 접은 건은 사유가 유일한 방어선이라 감사에 남긴다.
        "discard_reason": result.get("discard_reason") or "",
        # ① 후보 집의 코드 — 실행 차단(:func:`run_gate`)이 읽는 바로 그 축이다.
        "naver_claim_code": claim_code,
        # ② 지금 집(붙이려는 수집분)의 코드. 관계(REPAY/ADDON)는 **두 집의 쌍**이
        # 정하므로 — 지금 집이 전부 취소된 옛 결제면 후보가 살아 있어도 재결제다
        # (2026-09-07 계약) — 한 쪽만 남기면 관계를 왜 그렇게 골랐는지 사후에
        # 되짚을 수 없다. 이번 오판이 그렇게 묻혔다 — 판정에 쓴 두 축을 모두 남긴다.
        # action 이름·라벨은 그대로다(새 감사 행위가 아니라 칸만 늘었다).
        "current_claim_code": str(candidate.get("current_claim_code") or ""),
        "external_order_no": history.get("external_order_no") or "",
        "amount_total": history.get("amount_total") or 0,
    }
    log_access(
        f"네이버 재결제 정리 (link {link_id} → order {order_id}, {relation}/{fork})",
        session.get("user_id"),
        action="NAVER_INGEST_REPAY_RECONCILE",
        target_type="order", target_id=int(order_id),
        detail=audit_detail,
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "order_id": int(order_id),
                             "relation": relation, "fork": result["fork"],
                             "attached": result["attached"],
                             "discarded": result["discarded"],
                             "deposit": deposit,
                             # 정리 성공 화면이 **남은 일**을 말하려면 살아 있는 옛 결제가
                             # 필요하다(2026-09-09 담당자 지적). 예전에는 이 사실이 실행
                             # **전** 카드에만 있어서, 성공 화면을 읽고 닫은 담당자가 환불을
                             # 통째로 빠뜨렸다. 값은 후보가 이미 세어 둔 것 그대로다 —
                             # 여기서 다시 세지 않는다(두 벌이 되면 숫자가 갈린다).
                             "origin_alive": (candidate.get("naver_alive_rows") or []
                                              ) if result["fork"] == "SUCCEED" else [],
                             "edit_url": url_for("order_edit.edit_order",
                                                 order_id=int(order_id), open="erp-order")},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_detach_order(link_id: int):
    """붙이기를 되돌린다 (T16-E) — 관계를 잘못 골랐을 때.

    주문 생성분(``NEW``)은 **주문 만들기 되돌리기**로 간다(2026-11-12, 운영 #6098):
    링크를 수집 직후로 돌리고 만든 주문은 휴지통으로 보낸다
    (:func:`promotion.undo_created_order`). 그 뒤 pane 에서 기존 주문에 붙인다.
    """

    db = get_db()
    head = _link_by_id(db, link_id)
    if head is not None and head.order_id and str(head.relation or "NEW") == "NEW":
        return _undo_created_order_response(db, link_id)
    try:
        # 되돌리기는 붙이기로 연결된 링크만 걷어낸다 — 같은 술어로 요약해야 숫자가 맞는다.
        history = summarize_link_household(db, link_id=link_id,
                                           relations=ATTACHABLE_RELATIONS)
        detached, previous_order_id = detach_link_from_order(
            db, link_id=link_id, actor_user_id=session.get("user_id"))
        if previous_order_id:
            _record_link_history(db, order_id=previous_order_id, link_id=link_id,
                                 event_type=DETACH_EVENT_TYPE,
                                 relation=history["relation"], summary=history)
        db.commit()
    except PromotionError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("[NAVER] 연결 되돌리기 실패 link=%s: %s", link_id, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 수집분 연결 되돌림 (link {link_id} ← order {previous_order_id})",
        session.get("user_id"),
        action="NAVER_INGEST_DETACH_ORDER",
        target_type="order", target_id=previous_order_id,
        detail={"link_id": link_id, "order_id": previous_order_id, "detached": detached},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "order_id": previous_order_id,
                             "detached": detached},
                    "error": None})


def _undo_created_order_response(db, link_id: int):
    """``/detach`` 의 NEW 갈래 — 주문 만들기 되돌리기 응답을 만든다.

    판정은 :func:`promotion.undo_created_order` 한 곳에 있다. 여기서는 사유를 읽고,
    커밋하고, 감사 기록을 남긴다.
    """

    note = str((request.get_json(silent=True) or {}).get("reason") or "").strip()[:500]
    try:
        result = undo_created_order(db, link_id=link_id,
                                    actor_user_id=int(session.get("user_id") or 0),
                                    is_admin=_request_role() == "ADMIN", note=note)
        db.commit()
    except PromotionError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001 - 실패 사유를 사람에게 그대로 보여준다
        db.rollback()
        logger.warning("[NAVER] 주문 만들기 되돌리기 실패 link=%s: %s", link_id, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 주문 만들기 되돌림 (link {link_id} ← order {result['order_id']}, 휴지통)",
        session.get("user_id"),
        action="NAVER_INGEST_UNDO_CREATE",
        target_type="order", target_id=result["order_id"],
        detail={"link_id": link_id, **result, "note": note},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "order_id": result["order_id"],
                             "detached": result["released"], "trashed": result["trashed"]},
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_attach_order": naver_ingest_attach_order,
    "admin.naver_ingest_repay_reconcile": naver_ingest_repay_reconcile,
    "admin.naver_ingest_detach_order": naver_ingest_detach_order,
}
