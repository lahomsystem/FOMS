"""영업 택배 주소."""

import logging
from typing import Any, Dict, Optional

from flask import jsonify, request, session

from foms.areas.as_visits.routes.answers import _as_error_response, _load_active_order, _run_sd_mutation
from foms.areas.as_visits.routes.sales_delivery_plan import _SALES_DELIVERY_ACTION_LABELS, _plan_sales_delivery
from foms.areas.as_visits.schemas.policies import POLICY_AS_SALES_DELIVERY
from foms.areas.as_visits.service.log import append_system_log
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders import sales_delivery_link as sdl
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")


def _apply_sales_delivery(
    sd: Dict[str, Any], *, action: str, ref_order_id: Optional[int], ref_date: Optional[str],
    ref_manager: Optional[str], ref_current_date: Optional[str],
    user_id: Optional[int], user_name: str, carrier: Optional[str], tracking_no: Optional[str],
) -> Dict[str, Any]:
    """잠긴 sd 에 전달 배정 액션을 적용한다(``_run_sd_mutation`` 의 apply 본체).

    AS 타임라인 system 항목은 ``assign``·``unassign``·``deliver``·``parcel`` 4개와, 담당이 실제로
    바뀐 ``set_manager`` 만 남긴다 —
    ``ack``/``reassign``/``undeliver``/``parcel_cancel`` 은 정정·확인이라 노이즈만 늘린다
    (스펙 §5). 같은 액션을 두 번 눌러도 상태가 실제로 바뀔 때만 남긴다.

    Args:
        sd: 잠긴 주문 structured_data 사본. action: 9종 액션 중 하나.
        ref_order_id: 기준 실측 주문 id(assign/reassign 만). ref_date: 서버 재조회 실측일.
        ref_manager: 서버 재조회 담당자 스냅샷(set_manager 는 새 전달 담당). ref_current_date: ack 가 굳힐 현재 실측일.
        user_id: actor id. user_name: actor 표시명.
        carrier: 택배사(parcel). tracking_no: 송장번호(parcel).

    Returns:
        ``{'link': 갱신된 링크 or None, 'cleared': bool}``.

    Raises:
        ValueError: 잠근 뒤 링크가 사라진 경우(경쟁) → 호출부에서 409.
    """
    cleared = False
    # 스칼라로 떠 둔다 — read_link 는 sd 안의 **살아있는 dict** 를 돌려주므로 아래
    # mutate 후 다시 읽으면 "바뀌기 전 상태"가 이미 덮여 있다(로그 중복 판정 오염).
    existing_link = sdl.read_link(sd)
    had_link = existing_link is not None
    before_status = (existing_link or {}).get("status")
    if action in ("assign", "reassign"):
        sdl.write_link(sd, ref_order_id=ref_order_id, ref_date=ref_date, ref_manager=ref_manager,
                       actor_user_id=user_id, actor_name=user_name, now=now_utc_naive())
        if action == "assign":
            append_system_log(sd, text=f"전달 배정: 실측 주문 #{ref_order_id} ({ref_date})")
    elif action == "ack":
        if not sdl.ack_link(sd, ref_current_date):
            raise ValueError("배정된 실측 일정이 없습니다.")
    elif action == "unassign":
        cleared = sdl.clear_link(sd)
        if cleared:
            append_system_log(sd, text="전달 배정 해제")
    elif action == "deliver":
        if not sdl.mark_delivered(sd, at=now_utc_naive(), by=user_name):
            raise ValueError("배정된 실측 일정이 없습니다.")
        if before_status != sdl.STATUS_DELIVERED:
            append_system_log(sd, text="전달 완료")
    elif action == "undeliver":
        if sdl.read_link(sd) is None:
            raise ValueError("배정된 실측 일정이 없습니다.")
        sdl.unmark_delivered(sd)
    elif action == "set_manager":
        changed, before = sdl.set_ref_manager(sd, ref_manager)
        if changed:
            append_system_log(sd, text=f"전달 담당 변경: {before or '미정'} → {ref_manager}")
    elif action == "parcel":
        was_parcel = sdl.read_method(sd) == sdl.METHOD_PARCEL
        sdl.set_method(sd, sdl.METHOD_PARCEL,
                       parcel={"carrier": carrier, "tracking_no": tracking_no},
                       actor_name=user_name, now=now_utc_naive())
        cleared = had_link
        if not was_parcel:
            suffix = " ".join(t for t in (carrier, tracking_no) if t)
            append_system_log(sd, text=f"택배 전환: {suffix}" if suffix else "택배 전환")
    else:  # parcel_cancel
        sdl.set_method(sd, sdl.METHOD_SALES)
    return {"link": sdl.read_link(sd), "cleared": cleared}


def _sales_delivery_payload(sd: Optional[dict], ref_current_date: Optional[str]) -> Dict[str, Any]:
    """성공 응답 조립 — 링크·드리프트·표시 상태·전달 수단(읽기 SSOT 는 순수 서비스).

    Args:
        sd: 커밋 대상 structured_data. ref_current_date: 기준 주문의 현재 실측일(Ds).

    Returns:
        ``{'success', 'link', 'drift', 'display_state', 'method'}``.
    """
    return {
        "success": True,
        "link": sdl.read_link(sd),
        "drift": sdl.evaluate_drift(sd, ref_current_date),
        "display_state": sdl.derive_display_state(sd),
        "method": sdl.read_method(sd),
    }


def _sales_delivery_text(value: object, limit: int = 60) -> Optional[str]:
    """택배사/송장번호 같은 짧은 자유 입력을 정리한다(공백 제거 + 길이 상한).

    Args:
        value: 요청 body 값. limit: 최대 길이.

    Returns:
        정리된 문자열, 비었으면 None.
    """
    text = str(value or "").strip()
    return text[:limit] if text else None


@login_required
@erp_edit_required
def api_as_sales_delivery(order_id: int):
    """AS 영업 전달 배정 쓰기. body ``{action, ref_order_id?, carrier?, tracking_no?, manager_name?}``.

    실측일(D0)·담당자는 서버가 기준 실측 주문에서 다시 읽는다 — 클라이언트가 보낸
    값은 참고도 하지 않는다(스펙 §5, stale 방지).

    Args:
        order_id: 대상 전달 건 주문 PK.

    Returns:
        200 ``{'success', 'link', 'drift', 'display_state', 'method'}`` /
        400 잘못된 action·ref 없음·자기참조·실측일 없음·프리랜서 실측 일정·고를 수 없는 담당 / 404 기준 주문 없음·삭제됨 /
        409 링크 없음·무결성.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    plan, plan_err = _plan_sales_delivery(db, order, data)
    if plan_err:
        return plan_err
    action, ref_id, ref_date, ref_manager, ref_current, existing = plan
    if action == "unassign" and existing is None:
        # 멱등: 이미 해제된 배정의 재요청에 REV bump·receipt·system 로그를 남기지 않는다
        # (schedule-link unlink 선례 — 무변경에 mutation 을 돌리지 않는다).
        return jsonify(_sales_delivery_payload(order.structured_data, None))
    if action == "set_manager" and existing.get("ref_manager") == ref_manager:
        # 멱등: 같은 사람으로 다시 보내면 REV bump·receipt·system 로그를 남기지 않는다.
        return jsonify(_sales_delivery_payload(order.structured_data, ref_current))
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: Dict[str, Any] = {}

    def _apply(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 sd 에 액션을 적용하고 응답 조립용 사본을 붙든다."""
        captured["sd"] = sd
        captured.update(_apply_sales_delivery(
            sd, action=action, ref_order_id=ref_id, ref_date=ref_date,
            ref_manager=ref_manager, ref_current_date=ref_current,
            user_id=user_id, user_name=(user.name if user else ""),
            carrier=_sales_delivery_text(data.get("carrier")),
            tracking_no=_sales_delivery_text(data.get("tracking_no"))))

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id,
            policy_id=POLICY_AS_SALES_DELIVERY, command_id="AS_SALES_DELIVERY", body=data,
            apply=_apply,
        )
    except Exception as exc:  # noqa: BLE001
        # 409(낙관적 경쟁·무결성)까지 포함해 남긴다 — 배정 실패는 화면에 조용히 묻히면
        # "눌렀는데 안 됐다" 로만 보고되어 재현 근거가 사라진다.
        logger.warning("[AS-SD] sales-delivery mutation failed (order=%s, action=%s)",
                       order_id, action, exc_info=True)
        return _as_error_response(db, exc)

    _audit_as(order, "AS_SALES_DELIVERY_CHANGED", user_id,
              note=_SALES_DELIVERY_ACTION_LABELS[action],
              extra={"delivery_action": action, "ref_order_id": ref_id, "ref_date": ref_date})
    payload = _sales_delivery_payload(captured["sd"], ref_current)  # commit 앞 조립
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_sales_delivery", record_only=True, shipment=True)
    return jsonify(payload)
