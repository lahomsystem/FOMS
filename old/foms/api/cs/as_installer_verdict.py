"""기사님 폰 AS [완결] / [미결] API · AS 담당 AS 탭 목록 API (ASINST-01).

- ``POST /api/orders/<id>/as/installer-verdict`` : 한 번 저장에 두 기록을 한 트랜잭션으로 남긴다 —
  ① 기사님 완료 기록(as_log ``completion``, 사진을 묶을 자리) ② PC 와 같은 회차 판정(``append_verdict_log``).
  완결이면 그 건을 끝내고(installer-done 과 같은 ``complete_as_cycle``), 미결이면 건을 열어 둔 채 다음 회차가 열린다.
  판정에 맞춰 목록 미결 표시(``shipment.as_pending``)도 같이 바꾼다.
- ``GET /api/as/installer-board`` : 한 주 AS 목록(날짜별 · 지역별) — :mod:`foms.services.construction.as_board`.

설계서 ``docs/specs/2026-12-16-as-installer-as-tab_SPEC.md`` §3 · §3-1 · §4 · §5. 권한: ERP 수정 권한자 또는 AS 담당 기사님.
AS 담당은 본인이 그 회차 AS 기사이고 방문일이 오늘이거나 지난 건만(잠근 sd 로 다시 본다). PC 판정 API 와
installer-done 의 권한은 그대로다. ``as_orders`` 맨 아래에서 불러 와 같은 블루프린트에 붙는다.
"""
from __future__ import annotations

import logging
from typing import Any

from flask import Blueprint, g, jsonify, request, session

from db import get_db
from foms.api.cs.as_orders import (
    POLICY_AS_VERDICT,
    _as_error_response,
    _audit_as,
    _guard_as_log_raw_size,
    _idempotency_key,
    _invalidate_shipment_asrec_caches,
    _load_active_order,
    _request_hash,
    _run_sd_mutation,
    _scope_hash,
    erp_orders_as_bp,
    get_user_by_id,
    login_required,
)
from foms.services.as_content_safety import sanitize_as_content_html
from foms.services.construction.as_board import (
    build_installer_board,
    installer_verdict_denial,
    round_verdict,
)
from foms.services.construction.as_installer import account_as_installer
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.as_cycle_service import (
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_RECEIVED,
    POLICY_AS_COMPLETE,
    complete_as_cycle,
    current_cycle,
    cycle_status,
)
from foms.services.orders.as_installer_done import mark_installer_done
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

logger = logging.getLogger(__name__)

as_installer_board_bp = Blueprint("as_installer_board", __name__, url_prefix="/api/as")

_MSG_NO_RIGHT = "AS 담당 기사님만 완결 · 미결을 정할 수 있습니다."
_MSG_ALREADY = "사무실에서 이미 정했습니다."
_MSG_KEY_REUSED = "같은 요청 번호로 다른 내용이 왔습니다. 화면을 새로 열어 주세요."
#: 처음 응답을 영수증에 함께 적어 두는 칸 — 같은 요청을 다시 보내면 이 몸을 그대로 돌려준다(item_done 과 같은 방식).
_RESPONSE_KEY = "installer_verdict"
_MSG_ROUND_MOVED = "그사이 회차가 바뀌었습니다. 화면을 새로 열어 주세요."
_MSG_BAD_VERDICT = "완결이나 미결 가운데 하나를 골라 주세요."
_MSG_TOO_LONG = "글이 너무 깁니다."
_DEFAULT_TEXT = {AS_VERDICT_RESOLVED: "AS 완결", AS_VERDICT_UNRESOLVED: "AS 미결"}


class _Denied(Exception):
    """잠근 뒤 다시 본 결과 권한이 없다 — 403."""


class _Conflict(Exception):
    """이미 판정된 회차 · 회차가 바뀜 — 409."""


def _fail(message: str, status: int):
    """실패 응답 — ``error`` 가 정본이고 옛 AS API 와 맞추려 ``message`` 에도 같은 글을 싣는다."""
    return jsonify({"success": False, "data": None, "error": message, "message": message}), status


def _already_message(entry: dict, user: Any) -> str:
    """이미 정한 회차를 누가 정했는지 맞게 알린다 — 본인 · 다른 AS 담당 기사님 · 사무실."""
    by_id = entry.get("by_id")
    if by_id is not None and str(by_id) == str(getattr(user, "id", "")):
        return f"이미 {AS_VERDICT_LABELS.get(entry.get('verdict'), '완결')}로 정했습니다."
    decider = get_user_by_id(by_id) if by_id is not None else None
    if decider is not None and account_as_installer(decider) and not can_edit_erp(decider):
        return f"{decider.name} 기사님이 이미 정했습니다."
    return _MSG_ALREADY


def _check(sd: dict, user: Any, office: bool, today: str, expect_round: int | None) -> None:
    """판정해도 되는지 — 이미 판정 409, 회차 어긋남 409, AS 담당 조건 403. 잠근 sd 로 다시 부른다."""
    decided = round_verdict(sd)
    if decided is not None:
        raise _Conflict(_already_message(decided, user))
    if expect_round is not None and expect_round != current_as_round(sd):
        raise _Conflict(_MSG_ROUND_MOVED)
    if not office:
        denial = installer_verdict_denial(sd, user, today)
        if denial:
            raise _Denied(denial)


def _receipt(db: Any, user_id: Any, key: str | None, scope: str) -> OrderMutationReceipt | None:
    """같은 사람 · 같은 요청 번호 · 이 경로의 영수증(완결은 건 끝내기 정책, 미결은 판정 정책으로 남는다)."""
    if not key or user_id is None:
        return None
    return (db.query(OrderMutationReceipt)
            .filter(OrderMutationReceipt.actor_user_id == user_id,
                    OrderMutationReceipt.policy_id.in_((POLICY_AS_COMPLETE, POLICY_AS_VERDICT)),
                    OrderMutationReceipt.idempotency_key == key,
                    OrderMutationReceipt.scope_hash == scope)
            .first())


def _stored_payload(receipt: OrderMutationReceipt | None) -> dict | None:
    """영수증에 적어 둔 처음 응답 data. 없으면 None."""
    body = receipt.response_body if receipt is not None else None
    stored = body.get(_RESPONSE_KEY) if isinstance(body, dict) else None
    return stored if isinstance(stored, dict) else None


def _replayed(payload: dict):
    """같은 요청을 다시 보냈을 때 — 처음 응답 그대로(``replayed`` 만 참)."""
    return jsonify({"success": True, "data": {**payload, "replayed": True}, "error": None})


def _replay_if_seen(db: Any, user_id: Any, key: str | None, scope: str, data: dict):
    """살아 있는 같은 요청 영수증이 있으면 처음 응답(또는 키 재사용 409)을 돌려준다."""
    seen = _receipt(db, user_id, key, scope)
    if seen is None or seen.expires_at is None or now_utc_naive() > seen.expires_at:
        return None
    if seen.request_hash != _request_hash(data):
        return _fail(_MSG_KEY_REUSED, 409)
    stored = _stored_payload(seen)
    return _replayed(stored) if stored is not None else None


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


def _parse_body(data: dict) -> tuple[str, str, int | None]:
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


@erp_orders_as_bp.route("/<int:order_id>/as/installer-verdict", methods=["POST"])
@login_required
def api_as_installer_verdict(order_id: int):
    """기사님 폰 [완결] / [미결] 저장.

    본문 ``{verdict: resolved|unresolved, text?, round?, idempotency_key?}`` →
    ``{'success', 'data': {log_id, verdict_id, verdict, round, current_round, as_pending, completed}, 'error'}``.
    403 권한 · 남의 건 · 방문 전, 409 이미 판정 · 회차 바뀜 · 끝낼 수 없는 상태.
    """
    user = getattr(g, "current_user", None)
    office = bool(can_edit_erp(user))
    if not office and not account_sees_as_tab(user):
        return _fail(_MSG_NO_RIGHT, 403)
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return _fail("주문을 찾을 수 없습니다.", 404)
    data = request.get_json(silent=True) or {}
    try:
        verdict, text, expect_round = _parse_body(data)
    except ValueError as exc:
        return _fail(str(exc), 400)

    user_id = session.get("user_id")
    by = str(getattr(user, "name", "") or "")
    today = get_today_kst().strftime("%Y-%m-%d")
    key, scope = _idempotency_key(data), _scope_hash("AS_INSTALLER_VERDICT", order_id)
    early = _replay_if_seen(db, user_id, key, scope, data)  # 같은 요청 재전송은 판정 검사보다 먼저 본다
    if early is not None:
        return early
    sd0 = order.structured_data or {}
    try:
        _check(sd0, user, office, today, expect_round)  # 빠른 답(잠근 뒤 다시 본다)
    except _Denied as exc:
        return _fail(str(exc), 403)
    except _Conflict as exc:
        return _fail(str(exc), 409)

    captured: dict[str, Any] = {}

    def _record(sd: dict, *, completed: bool) -> None:
        _check(sd, user, office, today, expect_round)
        entry = append_completion_log(sd, text=text or _DEFAULT_TEXT[verdict], by=by, by_id=user_id)
        entry["visit_verdict"] = verdict  # 미결 방문이 기록에 'AS 완료'로 뜨지 않게(as_log.decorate_entry)
        if completed:
            mark_installer_done(sd, entry["id"])
        captured["round"] = current_as_round(sd)
        case_closed = cycle_status(current_cycle(sd)) == AS_COMPLETED
        verdict_entry = append_verdict_log(sd, verdict=verdict, text=text or "", by=by, by_id=user_id)
        if verdict == AS_VERDICT_UNRESOLVED and case_closed:  # 끝난 AS 에 미결 표시를 다시 켜지 않는다
            pending = ((sd.get("shipment") or {}).get("as_pending") is True)
        else:
            pending = sync_as_pending_with_verdict(sd, verdict)
        captured.update(log_id=entry["id"], verdict_id=verdict_entry["id"], as_pending=pending,
                        current_round=current_as_round(sd))

    cycle = current_cycle(sd0)
    close_cycle = verdict == AS_VERDICT_RESOLVED and (cycle is None or cycle_status(cycle) in (AS_RECEIVED, AS_IN_PROGRESS))
    try:
        if close_cycle:  # 완결 = 그 건을 끝낸다(installer-done 과 같은 길)
            complete_as_cycle(
                db, order_id=order_id, actor_user_id=user_id, note=text or _DEFAULT_TEXT[verdict],
                scope_hash=scope, request_hash=_request_hash(data), idempotency_key=key,
                completed_date=today, allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
                legacy_bridge=True, sd_hook=lambda sd: _record(sd, completed=True),
            )
        else:  # 미결(또는 이미 끝난 건의 완결) = 기록만 덧붙인다
            _run_sd_mutation(
                db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_VERDICT,
                command_id="AS_INSTALLER_VERDICT", apply=lambda sd, _o: _record(sd, completed=False), body=data,
            )
    except _Denied as exc:
        db.rollback()
        return _fail(str(exc), 403)
    except _Conflict as exc:
        db.rollback()
        return _fail(str(exc), 409)
    except Exception as exc:  # noqa: BLE001
        logger.warning("api_as_installer_verdict 저장 실패 order=%s", order_id, exc_info=True)
        resp, status = _as_error_response(db, exc)
        body = resp.get_json() or {}
        return _fail(str(body.get("message") or "저장하지 못했습니다."), status)

    if not captured:  # 같은 요청이 잠금 뒤에서 재생됐다 — 처음 응답을 돌려준다
        stored = _stored_payload(_receipt(db, user_id, key, scope))
        db.commit()
        if stored is not None:
            return _replayed(stored)
    else:
        _audit_as(order, "AS_ROUND_VERDICT", user_id, note=verdict,
                  extra={"verdict": verdict, "source": "installer", "log_id": captured["log_id"]})
    payload = _payload(order, captured, verdict, close_cycle)
    receipt = _receipt(db, user_id, key, scope) if captured else None
    if receipt is not None:
        receipt.response_body = {**(receipt.response_body or {}), _RESPONSE_KEY: payload}
    db.commit()
    if close_cycle:
        _invalidate_shipment_asrec_caches("api_as_installer_verdict")
    else:
        _invalidate_shipment_asrec_caches("api_as_installer_verdict", record_only=True, shipment=True)
    return jsonify({"success": True, "data": {**payload, "replayed": not captured}, "error": None})


@as_installer_board_bp.route("/installer-board", methods=["GET"])
@login_required
def api_as_installer_board():
    """AS 담당 AS 탭 목록 — ``?view=date|region&week=YYYY-MM-DD&state=open|done``.

    AS 담당 기사님, 그리고 시공팀이 아닌 직원(AS 탭을 원래 보는 사람)이 쓴다. 그 밖 시공팀은 403.
    """
    user = getattr(g, "current_user", None)
    team = str(getattr(user, "team", "") or "").strip().upper()
    if user is None or (team == "CONSTRUCTION" and not account_sees_as_tab(user)):
        return _fail("AS 담당 기사님만 볼 수 있습니다.", 403)
    data = build_installer_board(
        get_db(), user,
        view=str(request.args.get("view") or "date"),
        week=request.args.get("week"),
        state=str(request.args.get("state") or "open"),
        today=get_today_kst(),
    )
    return jsonify({"success": True, "data": data, "error": None})
