"""AS 기사가 정한 방문 결과(완결 · 미결)를 검사하고 저장한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.api.cs.as_orders import (
    POLICY_AS_VERDICT,
    _audit_as,
    _guard_as_log_raw_size,
    _invalidate_shipment_asrec_caches,
    _request_hash,
    _run_sd_mutation,
)
from foms.areas.as_installer.queries.receipt import find_receipt
from foms.areas.as_installer.service.as_done import mark_installer_done
from foms.areas.as_installer.service.board import installer_verdict_denial, round_verdict
from foms.core.auth import get_user_by_id
from foms.services.as_content_safety import sanitize_as_content_html
from foms.services.construction.as_installer import account_as_installer
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.as_cycle_service import (
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_RECEIVED,
    complete_as_cycle,
    current_cycle,
    cycle_status,
)
from foms.services.orders.as_log import (
    AS_LOG_TEXT_MAX,
    AS_VERDICT_LABELS,
    AS_VERDICT_RESOLVED,
    AS_VERDICT_UNRESOLVED,
    append_completion_log,
    append_verdict_log,
    current_as_round,
    sync_as_pending_with_verdict,
)
from models import OrderMutationReceipt

_MSG_ALREADY = "사무실에서 이미 정했습니다."
_MSG_KEY_REUSED = "같은 요청 번호로 다른 내용이 왔습니다. 화면을 새로 열어 주세요."

#: 처음 응답을 영수증에 함께 적어 두는 칸 — 같은 요청을 다시 보내면 이 몸을 그대로 돌려준다(item_done 과 같은 방식).
_RESPONSE_KEY = "installer_verdict"
_MSG_ROUND_MOVED = "그사이 회차가 바뀌었습니다. 화면을 새로 열어 주세요."
_MSG_BAD_VERDICT = "완결이나 미결 가운데 하나를 골라 주세요."
_MSG_TOO_LONG = "글이 너무 깁니다."
_DEFAULT_TEXT = {AS_VERDICT_RESOLVED: "AS 완결", AS_VERDICT_UNRESOLVED: "AS 미결"}


class VerdictDenied(Exception):
    """이 건을 정할 권한이 없다 — 403."""


class VerdictConflict(Exception):
    """이미 판정된 회차 · 회차가 바뀜 · 요청 번호를 다른 내용에 다시 씀 — 409."""


@dataclass(frozen=True)
class VerdictAsk:
    """완결 · 미결 요청 하나.

    Attributes:
        data: 요청 본문 그대로(요청 지문을 만든다).
        verdict: 완결인지 미결인지.
        text: 정리한 글. 안 적었으면 빈 글이다.
        expect_round: 화면이 보고 있던 회차. 안 보냈으면 None.
        office: 사무실 권한이 있는 사람인가(담당 기사인지 따지지 않는다).
        today: 오늘(KST) ``YYYY-MM-DD``.
        key: 같은 요청을 알아보는 번호. 없으면 None.
        scope: 이 주소와 이 주문의 지문.
    """

    order_id: int
    data: dict[str, Any]
    verdict: str
    text: str
    expect_round: int | None
    user: Any
    user_id: Any
    office: bool
    today: str
    key: str | None
    scope: str


def parse_body(data: dict) -> tuple[str, str, int | None]:
    """본문 검사 — (판정, 글, 기대 회차). 잘못되면 화면에 보일 글로 ValueError."""
    verdict = str(data.get("verdict") or "").strip().lower()
    if verdict not in (AS_VERDICT_RESOLVED, AS_VERDICT_UNRESOLVED):
        raise ValueError(_MSG_BAD_VERDICT)
    try:
        _guard_as_log_raw_size(data.get("text"))
        text = sanitize_as_content_html(data.get("text")).strip()
    except ValueError:
        raise ValueError(_MSG_TOO_LONG) from None
    if len(text) > AS_LOG_TEXT_MAX:
        raise ValueError(_MSG_TOO_LONG)
    try:
        expect_round = int(data["round"]) if data.get("round") not in (None, "") else None
    except (TypeError, ValueError):
        raise ValueError("회차 값이 올바르지 않습니다.") from None
    return verdict, text, expect_round


def _already_message(entry: dict, user: Any) -> str:
    """이미 정한 회차를 누가 정했는지 맞게 알린다 — 본인 · 다른 AS 담당 기사님 · 사무실."""
    by_id = entry.get("by_id")
    if by_id is not None and str(by_id) == str(getattr(user, "id", "")):
        return f"이미 {AS_VERDICT_LABELS.get(entry.get('verdict'), '완결')}로 정했습니다."
    decider = get_user_by_id(by_id) if by_id is not None else None
    if decider is not None and account_as_installer(decider) and not can_edit_erp(decider):
        return f"{decider.name} 기사님이 이미 정했습니다."
    return _MSG_ALREADY


def check_verdict(sd: dict, ask: VerdictAsk) -> None:
    """판정해도 되는지 — 이미 판정 409, 회차 어긋남 409, AS 담당 조건 403. 잠근 sd 로 다시 부른다."""
    decided = round_verdict(sd)
    if decided is not None:
        raise VerdictConflict(_already_message(decided, ask.user))
    if ask.expect_round is not None and ask.expect_round != current_as_round(sd):
        raise VerdictConflict(_MSG_ROUND_MOVED)
    if not ask.office:
        denial = installer_verdict_denial(sd, ask.user, ask.today)
        if denial:
            raise VerdictDenied(denial)


def _stored_payload(receipt: OrderMutationReceipt | None) -> dict | None:
    """영수증에 적어 둔 처음 응답 data. 없으면 None."""
    body = receipt.response_body if receipt is not None else None
    stored = body.get(_RESPONSE_KEY) if isinstance(body, dict) else None
    return stored if isinstance(stored, dict) else None


def seen_answer(db: Any, ask: VerdictAsk) -> dict | None:
    """살아 있는 같은 요청 영수증에 적힌 처음 응답(``replayed`` 만 참). 처음 온 요청이면 None.

    Raises:
        VerdictConflict: 같은 요청 번호로 다른 내용이 왔다.
    """
    seen = find_receipt(db, ask.user_id, ask.key, ask.scope)
    if seen is None or seen.expires_at is None or now_utc_naive() > seen.expires_at:
        return None
    if seen.request_hash != _request_hash(ask.data):
        raise VerdictConflict(_MSG_KEY_REUSED)
    stored = _stored_payload(seen)
    return {**stored, "replayed": True} if stored is not None else None


def closes_case(sd: dict, verdict: str) -> bool:
    """완결이 그 건을 끝내는가. 미결이거나 이미 끝난 건이면 기록만 덧붙인다."""
    cycle = current_cycle(sd)
    return verdict == AS_VERDICT_RESOLVED and (cycle is None or cycle_status(cycle) in (AS_RECEIVED, AS_IN_PROGRESS))


def _record(sd: dict, ask: VerdictAsk, *, completed: bool) -> dict[str, Any]:
    """잠근 문서에 방문 기록과 판정을 남기고, 응답에 실을 값을 돌려준다."""
    check_verdict(sd, ask)
    by = str(getattr(ask.user, "name", "") or "")
    entry = append_completion_log(sd, text=ask.text or _DEFAULT_TEXT[ask.verdict], by=by, by_id=ask.user_id)
    entry["visit_verdict"] = ask.verdict  # 미결 방문이 기록에 'AS 완료'로 뜨지 않게(as_log.decorate_entry)
    if completed:
        mark_installer_done(sd, entry["id"])
    round_no = current_as_round(sd)
    case_closed = cycle_status(current_cycle(sd)) == AS_COMPLETED
    verdict_entry = append_verdict_log(sd, verdict=ask.verdict, text=ask.text or "", by=by, by_id=ask.user_id)
    if ask.verdict == AS_VERDICT_UNRESOLVED and case_closed:  # 끝난 AS 에 미결 표시를 다시 켜지 않는다
        pending = ((sd.get("shipment") or {}).get("as_pending") is True)
    else:
        pending = sync_as_pending_with_verdict(sd, ask.verdict)
    return {"round": round_no, "log_id": entry["id"], "verdict_id": verdict_entry["id"], "as_pending": pending,
            "current_round": current_as_round(sd)}


def save_verdict(db: Any, ask: VerdictAsk, *, close_cycle: bool) -> dict[str, Any]:
    """방문 결과를 저장하고 새로 남긴 값을 돌려준다. 이미 처리한 요청이면 빈 묶음이다."""
    captured: dict[str, Any] = {}

    def _keep(sd: dict, _order: Any = None) -> None:
        captured.update(_record(sd, ask, completed=close_cycle))

    if close_cycle:  # 완결 = 그 건을 끝낸다(installer-done 과 같은 길)
        complete_as_cycle(
            db, order_id=ask.order_id, actor_user_id=ask.user_id, note=ask.text or _DEFAULT_TEXT[ask.verdict],
            scope_hash=ask.scope, request_hash=_request_hash(ask.data), idempotency_key=ask.key,
            completed_date=ask.today, allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
            legacy_bridge=True, sd_hook=_keep,
        )
    else:  # 미결(또는 이미 끝난 건의 완결) = 기록만 덧붙인다
        _run_sd_mutation(
            db, order_id=ask.order_id, actor_user_id=ask.user_id, policy_id=POLICY_AS_VERDICT,
            command_id="AS_INSTALLER_VERDICT", apply=_keep, body=ask.data,
        )
    return captured


def _payload(order: Any, captured: dict, verdict: str, close_cycle: bool) -> dict:
    """응답 본문 — 잠금 뒤 재생이면 저장된 주문 값으로 채운다."""
    sd1 = order.structured_data or {}
    return {
        "log_id": captured.get("log_id"),
        "verdict_id": captured.get("verdict_id"),
        "verdict": verdict,
        "round": captured.get("round"),
        "current_round": captured.get("current_round", current_as_round(sd1)),
        "as_pending": captured.get("as_pending", ((sd1.get("shipment") or {}).get("as_pending") is True)),
        "completed": close_cycle,
    }


def confirm_verdict(db: Any, order: Any, ask: VerdictAsk, captured: dict, *, close_cycle: bool) -> dict:
    """감사 기록과 영수증에 처음 응답을 남기고 확정한 뒤, 응답에 실을 값을 돌려준다."""
    if not captured:  # 같은 요청이 잠금 뒤에서 재생됐다 — 처음 응답을 돌려준다
        stored = _stored_payload(find_receipt(db, ask.user_id, ask.key, ask.scope))
        db.commit()
        if stored is not None:
            return {**stored, "replayed": True}
    else:
        _audit_as(order, "AS_ROUND_VERDICT", ask.user_id, note=ask.verdict,
                  extra={"verdict": ask.verdict, "source": "installer", "log_id": captured["log_id"]})
    payload = _payload(order, captured, ask.verdict, close_cycle)
    receipt = find_receipt(db, ask.user_id, ask.key, ask.scope) if captured else None
    if receipt is not None:
        receipt.response_body = {**(receipt.response_body or {}), _RESPONSE_KEY: payload}
    db.commit()
    if close_cycle:
        _invalidate_shipment_asrec_caches("api_as_installer_verdict")
    else:
        _invalidate_shipment_asrec_caches("api_as_installer_verdict", record_only=True, shipment=True)
    return {**payload, "replayed": not captured}
