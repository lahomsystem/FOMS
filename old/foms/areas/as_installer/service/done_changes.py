"""AS 기사가 AS 를 끝내고, 완료 글을 고치고, 완료를 취소하는 저장."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.api.cs.as_orders import (
    POLICY_AS_LOG_PATCH,
    _audit_as,
    _clean_as_log_text,
    _invalidate_shipment_asrec_caches,
    _request_hash,
    _run_sd_mutation,
    _scope_hash,
)
from foms.areas.as_installer.service.as_done import can_modify_installer_done, installer_done_entry, mark_installer_done
from foms.areas.as_installer.service.board import require_as_completer
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_cycle_service import (
    AS_IN_PROGRESS,
    AS_RECEIVED,
    complete_as_cycle,
    current_cycle,
    reopen_as_cycle,
)
from foms.services.orders.as_log import append_completion_log, append_system_log

#: 처리 내용 글자 수 상한(화면 입력칸과 같다).
NOTE_MAX = 500
_MSG_NEED_NOTE = "처리 내용을 적어 주세요."
_MSG_TOO_LONG = f"처리 내용은 {NOTE_MAX}자까지 적을 수 있습니다."
_MSG_NOT_INSTALLER = "기사님이 직접 끝낸 AS만 고치거나 취소할 수 있습니다."
_MSG_DAY_PASSED = "완료한 날이 지나 고칠 수 없습니다. 사무실에 알려 주세요."
_MSG_NOT_OWNER = "다른 분이 쓴 완료 글은 고칠 수 없습니다."
_CANCEL_REASON = "기사 완료 취소"
_CANCEL_LOG_TEXT = "AS 완료 취소"


class DoneDenied(Exception):
    """잠근 뒤 다시 본 결과 권한이 없다(ValueError 가 아니라 409 로 흘러가지 않는다) — 403 으로 바꾼다."""


@dataclass(frozen=True)
class DoneAsk:
    """끝내기 · 고치기 · 취소 요청 하나.

    Attributes:
        order_id: 주문 번호.
        order: 잠그기 전에 읽은 주문.
        data: 요청 본문 그대로(요청 지문을 만든다).
        text: 정리한 처리 내용. 취소는 빈 글이다.
        user_id: 로그인한 사람 번호.
        today: 오늘(KST) ``YYYY-MM-DD``.
    """

    order_id: int
    order: Any
    data: dict[str, Any]
    text: str
    user: Any
    user_id: Any
    today: str

    @property
    def by(self) -> str:
        """기록에 남길 이름."""
        return getattr(self.user, "name", "") or ""

    def denial(self) -> str:
        """잠그기 전의 주문으로 본, 고치기 · 취소가 안 되는 까닭(되면 빈 글)."""
        return deny_message(self.order.structured_data or {}, self.user, self.today)


def read_note(data: dict) -> str:
    """처리 내용을 읽어 정리한다. 비었거나 500자를 넘으면 ValueError(400)."""
    raw = str(data.get("note") or "").strip()
    if not raw:
        raise ValueError(_MSG_NEED_NOTE)
    if len(raw) > NOTE_MAX:
        raise ValueError(_MSG_TOO_LONG)
    try:
        return _clean_as_log_text(raw)
    except ValueError as exc:
        # 정리하고 나니 빈 글이면 같은 안내, 그 밖(너무 큼)은 원래 글.
        raise ValueError(_MSG_NEED_NOTE if "입력" in str(exc) else str(exc)) from exc


def deny_message(sd: dict, user: Any, today: str) -> str:
    """고치기 · 취소가 안 되는 까닭을 직원 말로 돌려준다(되면 빈 글)."""
    if can_modify_installer_done(sd, user, today):
        return ""
    entry = installer_done_entry(sd)
    if entry is None:
        return _MSG_NOT_INSTALLER
    cycle = current_cycle(sd) or {}
    if cycle.get("completed_date") != today:
        return _MSG_DAY_PASSED
    return _MSG_NOT_OWNER


def _entry_to_change(sd: dict, ask: DoneAsk) -> dict:
    """잠근 문서에서 고칠 완료 줄. 잠그기 전에 본 뒤로 날이 넘어갔거나 완료가 취소됐으면 :class:`DoneDenied`."""
    reason = deny_message(sd, ask.user, ask.today)
    if reason:
        raise DoneDenied(reason)
    return installer_done_entry(sd)


def save_done(db: Any, ask: DoneAsk, key: str | None) -> str | None:
    """완료 글을 남기고 그 건을 끝낸다. 새 줄의 번호를 돌려주고, 같은 요청 번호 ``key`` 로 이미 처리했으면 None 이다."""
    saved: list[str] = []

    def _hook(sd: dict) -> None:
        require_as_completer(sd, ask.user)
        entry = append_completion_log(sd, text=ask.text, by=ask.by, by_id=ask.user_id)
        mark_installer_done(sd, entry["id"])
        saved.append(entry["id"])

    complete_as_cycle(
        db, order_id=ask.order_id, actor_user_id=ask.user_id, note=ask.text,
        scope_hash=_scope_hash("AS_INSTALLER_DONE", ask.order_id),
        request_hash=_request_hash(ask.data), idempotency_key=key,
        completed_date=ask.today, allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
        legacy_bridge=True, sd_hook=_hook,
    )
    return saved[0] if saved else None


def confirm_done(db: Any, ask: DoneAsk, log_id: str | None) -> str | None:
    """끝낸 저장을 확정하고 완료 줄의 번호를 돌려준다. 이미 처리한 요청이면 감사 기록을 다시 쓰지 않는다."""
    if log_id:
        _audit_as(ask.order, "AS_INSTALLER_DONE", ask.user_id, extra={"log_id": log_id})
    else:
        log_id = (installer_done_entry(ask.order.structured_data or {}) or {}).get("id")
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_installer_done")
    return log_id


def save_patch(db: Any, ask: DoneAsk) -> str | None:
    """완료 글과 고친 표시만 바꾼다. 바꾼 줄의 번호를 돌려주고, 이미 처리한 요청이면 None 이다."""
    saved: list[str | None] = []

    def _patch(sd: dict, _order: Any) -> None:
        entry = _entry_to_change(sd, ask)
        entry["text"] = ask.text
        entry["edited_at"] = now_utc_naive().isoformat()
        entry["edited_by"] = ask.by
        saved.append(entry.get("id"))

    _run_sd_mutation(
        db, order_id=ask.order_id, actor_user_id=ask.user_id, policy_id=POLICY_AS_LOG_PATCH,
        command_id="AS_INSTALLER_DONE_PATCH", apply=_patch, body=ask.data,
    )
    return saved[0] if saved else None


def confirm_patch(db: Any, ask: DoneAsk, log_id: str | None) -> None:
    """고친 저장을 감사 기록에 남기고 확정한다."""
    _audit_as(ask.order, "AS_INSTALLER_DONE_EDITED", ask.user_id, extra={"log_id": log_id})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_installer_done_patch", record_only=True)


def save_cancel(db: Any, ask: DoneAsk, key: str | None) -> None:
    """완료 글을 감추고 그 건을 접수 상태로 되돌린다. 같은 요청 번호 ``key`` 로 이미 처리했으면 그대로 둔다."""

    def _hook(sd: dict) -> None:
        # 되돌리기가 표시를 걷기 전에 불려서 완료 표시와 완료일이 아직 그대로 있다.
        entry = _entry_to_change(sd, ask)
        entry["deleted"] = True
        entry["deleted_at"] = now_utc_naive().isoformat()
        entry["deleted_by"] = ask.by
        append_system_log(sd, text=_CANCEL_LOG_TEXT)

    reopen_as_cycle(
        db, order_id=ask.order_id, actor_user_id=ask.user_id, reason=_CANCEL_REASON,
        scope_hash=_scope_hash("AS_INSTALLER_DONE_CANCEL", ask.order_id),
        request_hash=_request_hash(ask.data), idempotency_key=key,
        sd_hook=_hook,
    )


def confirm_cancel(db: Any, ask: DoneAsk) -> None:
    """취소한 저장을 감사 기록에 남기고 확정한다."""
    _audit_as(ask.order, "AS_INSTALLER_DONE_CANCELED", ask.user_id, note=_CANCEL_REASON)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_installer_done_cancel")
