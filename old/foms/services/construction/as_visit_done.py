"""폰 시공 탭 AS 방문 현장 상세 — 'AS 처리 완료' 화면에 쓸 값(설계서 as-complete-mock SPEC §4.2).

``build_as_done_view`` 는 주문 하나의 AS 건(cycle) 상태를 화면 값 하나로 줄인다. 쿼리는 부르는 쪽이 읽어 넘긴
첨부 목록 말고는 내지 않는다(접수한 사람 팀 글 때문에 사용자 1건만 더 읽는다).

상태 셋(``state``):

* ``open`` — 접수 · 진행 중. 그 건 AS 기사와 사무실만 [AS 처리 완료]를 할 수 있다(사장님 2026-12-23).
  담당이 아닌 기사에게는 까닭(``deny``)을 보인다.
* ``done_installer`` — 기사님이 직접 끝낸 건. 당일에는 본인(또는 사무)이 고치기 · 취소할 수 있다.
* ``done_office`` — 사무실이 끝낸 건(기사 완료 표시가 없다). 배지 · 완료일만 보이고 단추는 없다.
  표시가 풀린 옛 기사 완료 줄은 이 건의 글이 아니므로 이름 · 글을 싣지 않는다.

기사 완료 건은 날이 지나도 완결 사진까지 싣는다(고치기 · 취소만 그날 — 사장님 2026-12-22).
접수 글 · 처리 내용은 정리된 HTML 로 저장돼 있어 글로 바꿔 싣는다(템플릿이 한 번 더 이스케이프해도 ``&amp;amp;`` 가 안 되게).
"""
from __future__ import annotations

import datetime
from typing import Any

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.construction.as_board import as_complete_denial
from foms.services.datetime_kst import format_datetime_kst
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_cycle_service import AS_COMPLETED, current_cycle, cycle_status
from foms.services.orders.as_installer_done import can_modify_installer_done, installer_done_entry
from foms.services.orders.as_log import current_reception_entry
from foms.services.orders.team_labels import TEAM_LABELS

STATE_OPEN = "open"
STATE_DONE_INSTALLER = "done_installer"
STATE_DONE_OFFICE = "done_office"


def _month_day(iso: Any) -> str:
    """``2026-12-15`` · ``2026-12-15 09:10`` → ``12월 15일``. 읽을 수 없으면 빈 글."""
    text = str(iso or "").strip()[:10]
    try:
        d = datetime.date.fromisoformat(text)
    except ValueError:
        return ""
    return f"{d.month}월 {d.day}일"


def _team_short(user: Any) -> str:
    """'영업팀' → '영업' — 접수한 사람 앞에 붙이는 말."""
    label = TEAM_LABELS.get(str(getattr(user, "team", "") or "").strip(), "")
    return label[:-1] if label.endswith("팀") else label


def _plain(html: Any) -> str:
    """저장된(이미 정리된) HTML 글 → 줄바꿈만 남긴 글. 템플릿이 이스케이프하므로 엔티티를 풀어 둔다."""
    return as_content_html_to_text(html, already_sanitized=True)


def _reception_view(sd: dict, by_user: Any) -> dict:
    entry = current_reception_entry(sd) or {}
    by = str(entry.get("by") or "").strip()
    who = f"{_team_short(by_user)} {by}".strip() if by_user is not None else by
    ts = entry.get("ts")
    return {
        "text": _plain(entry.get("text")),
        "by": who,
        "date_label": _month_day(format_datetime_kst(ts, "%Y-%m-%d %H:%M")) if ts else "",
    }


def _photo_views(attachments: list[Any], log_id: str) -> list[dict]:
    out: list[dict] = []
    for att in attachments or []:
        if getattr(att, "category", "") != "as" or getattr(att, "as_log_id", None) != log_id:
            continue
        if getattr(att, "deleted_at", None) is not None:
            continue
        key = str(getattr(att, "storage_key", "") or "")
        if not key:
            continue
        is_video = str(getattr(att, "file_type", "") or "") == "video"
        thumb = "" if is_video else (list_thumb_url(key) or "")
        out.append({"id": att.id, "url": f"/api/files/view/{key}", "thumb_url": thumb, "is_video": is_video})
    return out


def _load_by_user(db: Any, sd: dict) -> Any:
    """접수한 사람(팀 표기용) — 접수 줄의 ``by_id`` 로 1건만 읽는다. 없으면 None."""
    from models import User

    by_id = (current_reception_entry(sd) or {}).get("by_id")
    return db.get(User, by_id) if db is not None and isinstance(by_id, int) else None


def _load_attachments(db: Any, order_id: int, log_id: str) -> list[Any]:
    from sqlalchemy import select

    from models import OrderAttachment

    stmt = (select(OrderAttachment)
            .where(OrderAttachment.order_id == order_id, OrderAttachment.category == "as",
                   OrderAttachment.as_log_id == log_id)
            .order_by(OrderAttachment.sort_order.asc().nulls_last(), OrderAttachment.id.asc()))
    return list(db.execute(stmt).scalars())


def build_as_done_view(order: Any, user: Any, today: str, attachments: list[Any] | None = None, *,
                       can_act: bool = False, by_user: Any = None, db: Any = None) -> dict:
    """AS 방문 현장 상세 한 건의 'AS 처리' 값.

    Args:
        order: 현장 주문(ORM — ``structured_data`` 를 읽기만 한다).
        user: 로그인한 사람.
        today: 오늘(KST, ``YYYY-MM-DD``) — ``date.today()`` 가 아니라 ``get_today_kst()`` 값을 넘긴다.
        attachments: 이 주문의 AS 첨부(``category='as'``). 기사 완료 줄에 묶인 것만 고른다.
        can_act: 시공 단추를 누를 수 있는 사람인지(``can_act_construction``).
        by_user: 접수한 사람(팀 이름 표기용, 없으면 이름만).
        db: 넘기면 ``by_user`` · ``attachments`` 가 비었을 때 여기서 읽는다(쿼리 최대 2번, 끝난 건만 첨부).

    Returns:
        ``{state, reception, done, can_complete, can_modify, deny}`` — ``done`` 은 끝난 건만 값이 든다.
        ``deny`` 는 담당이 아니라 끝낼 수 없는 까닭(없으면 빈 글).
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    cycle = current_cycle(sd)
    if by_user is None:
        by_user = _load_by_user(db, sd)
    view: dict = {
        "state": STATE_OPEN, "reception": _reception_view(sd, by_user), "done": None,
        "can_complete": False, "can_modify": False, "deny": "",
    }
    if cycle is None or cycle_status(cycle) != AS_COMPLETED:
        view["deny"] = as_complete_denial(sd, user) if can_act else ""
        view["can_complete"] = bool(can_act) and not view["deny"]
        return view
    date_label = _month_day(cycle.get("completed_date"))
    entry = installer_done_entry(sd, cycle)
    if entry is None:
        view["state"] = STATE_DONE_OFFICE
        view["done"] = {"log_id": "", "date_label": date_label, "by": "", "text": "", "photos": []}
        return view
    log_id = str(entry.get("id") or "")
    can_modify = can_modify_installer_done(sd, user, today)
    # 완결 사진은 다음 날에도 보인다(사장님 2026-12-22 "다음 날에도 보이기").
    if attachments is None and db is not None and log_id:
        attachments = _load_attachments(db, order.id, log_id)
    photos = _photo_views(attachments or [], log_id)
    view["state"] = STATE_DONE_INSTALLER
    view["done"] = {"log_id": log_id, "date_label": date_label, "by": str(entry.get("by") or "").strip(),
                    "text": _plain(entry.get("text")), "photos": photos}
    view["can_modify"] = can_modify
    return view
