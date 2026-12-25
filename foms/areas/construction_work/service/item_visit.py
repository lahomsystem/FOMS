"""제품별로 나눠 시공하는 집에서 누른 [시공 완료]. 다 끝났는지 일부만 끝났는지 가려 이어 준다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from foms.areas.construction_work.queries.attempts import receipt_exists
from foms.areas.construction_work.schemas.policy import POLICY_COMPLETE
from foms.areas.construction_work.service.complete import evidence_refusal, stage_refusal
from foms.areas.construction_work.service.requests import Reply, WorkRequest, is_gone
from foms.areas.construction_work.service.visit_finish import full_complete
from foms.areas.construction_work.service.visit_parts import (
    ERR_NOT_FOUND,
    POLICY_VISIT,
    PRODUCTION_STAGES,
    Visit,
    refuse,
)
from foms.areas.construction_work.service.visit_partial import partial_visit
from foms.core.clock import get_today_kst
from foms.core.order_doc import lock_order_row, read_doc
from foms.services.measurement.visit_check import normalize_visit_date
from foms.services.orders.construction_finish_service import FINISH_GATE_MESSAGES, finish_gate_code
from foms.services.orders.gate_helpers import punch_or_return
from foms.services.orders.item_construction_done import apply_done_marks, remaining_lines
from models import Order

#: 고를 수 있는 시공한 날. 오늘까지 14일이고 앞날은 안 된다.
VISIT_DATE_WINDOW_DAYS = 14
_ERR_DONE_ITEMS = "오늘 끝낸 제품을 골라 주세요"
_ERR_PRODUCTION = "제작 완료를 먼저 눌러 주세요"
_ERR_STALE = "목록이 바뀌었어요. 다시 열어 골라 주세요"
_ERR_VISIT_DATE = f"시공한 날은 오늘부터 {VISIT_DATE_WINDOW_DAYS - 1}일 전까지만 고를 수 있어요"


def split_complete_response(db: Any, order_id: int, work: WorkRequest) -> Reply:
    """나눠 시공하는 주문의 [시공 완료]. 남은 제품을 다 끝냈으면 주문을 완료하고, 아니면 이번 방문만 닫는다.

    그사이 바뀐 주문을 보고 판단하지 않도록 주문을 잠그고 다시 읽은 뒤에 검사한다.
    """
    order = lock_order_row(db, order_id)
    if is_gone(order):
        return refuse(ERR_NOT_FOUND, 404)
    note = (work.body.get("completion_note") or "").strip()
    visit = Visit(work, get_today_kst().isoformat(), note, wanted=[], punched=[])
    # 다시 보낸 요청은 검사하지 않는다. 저장하는 쪽이 영수증을 찾아 처음 답을 돌려준다.
    if receipt_exists(db, work.user_id, POLICY_VISIT, work.idem_key):
        return partial_visit(db, order, visit)
    if receipt_exists(db, work.user_id, POLICY_COMPLETE, work.idem_key):
        return full_complete(db, order, visit, replay=True)

    day_iso = _visit_day(work.body)
    if day_iso is None:
        return refuse(_ERR_VISIT_DATE, 400, code="VISIT_DATE_OUT_OF_RANGE")
    visit = visit._replace(day_iso=day_iso, wanted=_done_refs(work.body))
    refusal = _items_refusal(order, visit.wanted)
    if refusal is not None:
        return refusal
    full = _finishes_order(order, visit)
    refusal = _work_refusal(order, visit, full)
    if refusal is not None:
        return refusal
    return full_complete(db, order, visit) if full else partial_visit(db, order, visit)


def _done_refs(body: dict[str, Any]) -> list[str]:
    raw = body.get("done_item_uids")
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for ref in raw:
        text = str(ref).strip() if isinstance(ref, (str, int)) and not isinstance(ref, bool) else ""
        if text and text not in out:
            out.append(text)
    return out


def _visit_day(body: dict[str, Any]) -> Optional[str]:
    """시공한 날. 안 적었으면 오늘이고, 형식이 틀렸거나 고를 수 있는 날이 아니면 None 이다."""
    raw = body.get("visit_date")
    today = get_today_kst()
    if raw is None or raw == "":
        return today.isoformat()
    day_iso = normalize_visit_date(raw)
    earliest = (today - datetime.timedelta(days=VISIT_DATE_WINDOW_DAYS - 1)).isoformat()
    if day_iso is None or not earliest <= day_iso <= today.isoformat():
        return None
    return day_iso


def _items_refusal(order: Order, wanted: list[str]) -> Optional[Reply]:
    """고른 제품이 없거나 남은 제품이 아니면 거절하는 답."""
    open_refs = {line.ref for line in remaining_lines(read_doc(order.structured_data))}
    if open_refs and not wanted:
        return refuse(_ERR_DONE_ITEMS, 400, code="DONE_ITEMS_REQUIRED")
    # 창을 연 뒤 제품이 끝났거나 취소됐을 수 있다. 하나라도 모르는 제품이면 고른 것을 모두 믿지 않는다.
    if any(ref not in open_refs for ref in wanted):
        return refuse(_ERR_STALE, 409, code="VISIT_ITEMS_STALE")
    return None


def _finishes_order(order: Order, visit: Visit) -> bool:
    """고른 제품을 끝내면 남는 제품이 없는가. 사본에 찍어 보기만 한다."""
    preview = copy.deepcopy(read_doc(order.structured_data))
    apply_done_marks(preview, visit.wanted, day_iso=visit.day_iso, at_iso="", user_id=None, user_name="")
    return not remaining_lines(preview)


def _work_refusal(order: Order, visit: Visit, full: bool) -> Optional[Reply]:
    """제작 · 증빙 · 단계 · 보류를 차례로 보고, 막히면 거절하는 답을 준다. 건너뛴 검사는 `visit.punched` 에 적는다."""
    override, punched = visit.work.override, visit.punched
    in_production = order.erp_stage_code in PRODUCTION_STAGES
    if full and in_production:  # 제작이 안 끝난 주문은 관리자도 완료하지 못한다.
        return refuse(_ERR_PRODUCTION, 400, code="PRODUCTION_NOT_DONE")
    refusal = punch_or_return(evidence_refusal(order), "EVIDENCE_MISSING", override, punched)
    if refusal is not None:
        return refusal
    if not in_production:  # 일부만 끝내는 방문은 제작 중에도 된다.
        refusal = punch_or_return(stage_refusal(order), "INVALID_STAGE", override, punched)
    if refusal is not None or not full:
        return refusal
    code = finish_gate_code(order)  # 마지막 방문은 주문을 완료하므로 보류와 열린 AS 도 본다.
    if code is None:
        return None
    message = FINISH_GATE_MESSAGES[code]
    return punch_or_return(({"success": False, "code": code, "message": message, "error": message}, 409),
                           code, override, punched)
