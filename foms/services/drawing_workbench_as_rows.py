"""도면 작업실 목록의 AS 도면 행 (설계서 ``docs/specs/2026-11-11-as-drawing-after-completion_SPEC.md`` §6.1).

새 칸·새 열을 만들지 않는다. 열린 AS 도면 차수가 있는 주문은 지금 칸(상태 · 다음 액션 · 시공일)에
들어가는 글만 바꾼다. 검색으로 찾은 완료 주문은 "AS 도면 시작할 수 있어요"로 보여 준다.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.attachment_sort import attachment_sort_key
from foms.services.channel_as_push_cycle import judge_as_push
from foms.services.datetime_kst import format_datetime_kst
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.as_drawing import (
    STATUS_CANCELLED,
    STATUS_CONFIRMED,
    STATUS_IN_PROGRESS,
    STATUS_RETURNED,
    STATUS_TRANSFERRED,
    STATUS_WAITING,
    current_round,
    is_as_drawing_stage,
    open_as_cycle_id,
    round_no,
    round_sheet_ids,
    rounds,
)
from foms.services.orders.as_drawing_drafts import round_drafts
from foms.services.orders.as_drawing_views import needs_reception_first, room_push_round
from foms.services.orders.as_log import current_reception_entry
from foms.services.orders.as_schedule_link import read_as_visit_date
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from models import OrderAttachment

__all__ = ["AS_SEARCH_HIT_BUCKET", "as_round_row_fields", "as_search_hit_row_fields", "build_as_drawing_detail"]

#: 검색으로 찾은 완료 주문 칸 — 열린 큐 네 칸 밖이라 타일 숫자에 섞이지 않는다.
AS_SEARCH_HIT_BUCKET = "AS_START"

_STATUS_LABELS = {
    STATUS_WAITING: "대기중",
    STATUS_IN_PROGRESS: "작업중",
    STATUS_RETURNED: "수정 요청됨",
    STATUS_TRANSFERRED: "확정 대기",
    STATUS_CONFIRMED: "확인함",
    STATUS_CANCELLED: "그만둠",
}

#: 실행판 AS 카드 머리의 상태 글(시안 2026-12-24 ②). 없는 상태는 목록과 같은 글을 쓴다.
_CARD_STATUS_LABELS = {
    STATUS_WAITING: "도면팀 대기중",
    STATUS_IN_PROGRESS: "도면팀 작업중",
    STATUS_TRANSFERRED: "보냈어요 · 확인 기다림",
}


def _visit_text(sd: Mapping[str, Any]) -> str:
    raw = str(read_as_visit_date(dict(sd)) or "").strip()
    if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
        return f"AS 방문 {raw[5:10]}"
    return f"AS 방문 {raw}" if raw else "AS 방문 미정"


def _month_day(raw: Any) -> str:
    """``2026-12-23`` → ``12/23``. 날짜 모양이 아니면 받은 글 그대로."""
    text = str(raw or "").strip()
    return f"{text[5:7]}/{text[8:10]}" if len(text) >= 10 and text[4] == text[7] == "-" else text


def _card_reception_line(open_as: Mapping[str, Any], sd: Mapping[str, Any]) -> str:
    """카드의 AS 접수 한 줄 — ``AS 접수 12/23 · 문짝 걸림 · 방문일 미정``."""
    visit = _month_day(read_as_visit_date(dict(sd)))
    received = _month_day(open_as.get("received_date"))
    parts = (f"AS 접수 {received}".strip(), open_as.get("content"), f"방문 {visit}" if visit else "방문일 미정")
    return " · ".join(str(p) for p in parts if p)


def _pending_sheets(sd: Mapping[str, Any], rnd: Mapping[str, Any]) -> list[tuple[str, dict]]:
    """이번 차수 시트 중 마법사 대기함에 그림이 있는 것 ``(시트 id, 대기 항목)`` — 보내기와 같은 조건 · 순서."""
    wizard = sd.get("drawing_wizard") if isinstance(sd.get("drawing_wizard"), Mapping) else {}
    pending = wizard.get("pending") if isinstance(wizard.get("pending"), Mapping) else {}
    out = []
    for sid in round_sheet_ids(sd, str(rnd.get("round_id") or "")):
        entry = pending.get(sid)
        if isinstance(entry, dict) and str(entry.get("key") or "").strip():
            out.append((sid, entry))
    return out


def _send_items(sd: Mapping[str, Any], rnd: Mapping[str, Any]) -> list[dict[str, Any]]:
    """카드 '보낼 도면' 목록 — ERP 에서 그린 그림 다음에 올린 파일. 도면팀 화면에만 싣는다."""
    numbers = {sid: n for n, sid in enumerate(round_sheet_ids(sd, str(rnd.get("round_id") or "")), start=1)}
    items = [{"id": "", "name": f"{numbers[sid]}. {entry.get('sheet_name') or 'AS 도면'}", **_file_pic(entry["key"])}
             for sid, entry in _pending_sheets(sd, rnd)]
    return items + [{"id": d["id"], "name": d.get("name") or d.get("filename") or "AS 도면", **_file_pic(d["key"])}
                    for d in round_drafts(rnd)]


def as_round_row_fields(sd: Mapping[str, Any], *, is_drawing_assignee: bool,
                        is_sales_owner: bool) -> Optional[dict[str, Any]]:
    """열린 AS 도면 차수가 있으면 목록 행에 덮어쓸 값, 없으면 None.

    Args:
        sd: 주문 structured_data.
        is_drawing_assignee: 보는 사람이 이 주문 도면 담당인가(내 할 일 판정).
        is_sales_owner: 보는 사람이 이 주문 영업 담당인가(확인 차례 판정).

    Returns:
        ``bucket``·``drawing_status_label``·``next_action``·``construction_date`` 등.
    """
    rnd = current_round(sd)
    if rnd is None:
        return None
    status = str(rnd.get("status") or "")
    no = round_no(sd, rnd)
    drawing_turn = status in (STATUS_WAITING, STATUS_IN_PROGRESS, STATUS_RETURNED)
    next_action = {
        STATUS_WAITING: f"AS 도면 그리기 · {no}차 부탁받음",
        STATUS_IN_PROGRESS: f"AS 도면 그리기 · {no}차",
        STATUS_RETURNED: f"AS 고쳐 달라고 함 · {no}차",
        STATUS_TRANSFERRED: f"AS 확인 기다림 · {no}차",
    }.get(status, f"AS 도면 · {no}차")
    return {
        "as_round_no": no,
        "as_round_status": status,
        "bucket": status,
        "drawing_status_label": _STATUS_LABELS.get(status, status),
        "next_action": next_action,
        "next_action_tone": "mine" if drawing_turn else "other",
        "construction_date": _visit_text(sd),
        "construction_requested": "",
        "construction_badge_level": "info",
        "turn_label": "AS 도면 작업 차례" if drawing_turn else "AS 확인 차례",
        "turn_sub": f"AS {no}차 · 도면 {len(rnd.get('files') or [])}장",
        "turn_tone": "mine" if drawing_turn else "other",
        "primary_action_label": "AS 도면 그리기" if drawing_turn else "작업 열기",
        "primary_action_icon": "fa-magic" if drawing_turn else "fa-external-link-alt",
        "primary_action_query": "",
        "file_count": len(rnd.get("files") or []),
        "pending_count": len(_pending_sheets(sd, rnd)) + len(round_drafts(rnd)),
        "my_todo": bool((drawing_turn and is_drawing_assignee)
                        or (status == STATUS_TRANSFERRED and is_sales_owner)),
        "post_drawing_receipt": False,
    }


def as_search_hit_row_fields(can_start: bool) -> dict[str, Any]:
    """검색으로 찾은 완료 주문(열린 차수 없음) 행 값. ``can_start`` 가 거짓이면 AS 접수가 먼저라고 알린다."""
    return {
        "bucket": AS_SEARCH_HIT_BUCKET,
        "drawing_status_label": "완료된 주문",
        "next_action": "AS 도면 시작할 수 있어요" if can_start else "AS 접수부터 해 주세요",
        "next_action_tone": "other",
        "my_todo": False,
        "post_drawing_receipt": False,
    }


def _file_pic(key: Any) -> dict[str, Any]:
    """파일 칸 그림에 쓸 값. 저장된 URL 은 믿지 않는다 — key 로만 같은 출처 주소를 만든다(작업실 갤러리와 같은 규칙)."""
    text = str(key or "").strip()
    return {
        "view_url": "/api/files/view/" + text,
        # 칸 그림 = 320px 작은 그림 길(만들 수 없는 key 면 빈 값 → 원본). 링크(href)는 view_url 원본.
        "thumb_url": list_thumb_url(text) or "",
        "is_pdf": text.lower().endswith((".pdf", "_pdf")),
    }


def _files_view(files: Any) -> list[dict[str, Any]]:
    out = []
    for f in files if isinstance(files, list) else []:
        key = str((f or {}).get("key") or "").strip() if isinstance(f, Mapping) else ""
        if not key:
            continue
        out.append({
            "name": str(f.get("name") or f.get("filename") or "AS 도면"),
            **_file_pic(key),
        })
    return out


def _round_brief(sd: Mapping[str, Any], rnd: Mapping[str, Any]) -> dict[str, Any]:
    status = str(rnd.get("status") or "")
    return {
        "round_id": rnd.get("round_id"),
        "no": round_no(sd, rnd),
        "status": status,
        "status_label": _STATUS_LABELS.get(status, status),
        "card_status_label": _CARD_STATUS_LABELS.get(status) or _STATUS_LABELS.get(status, status),
        "memo": rnd.get("memo") or "",
        "registered_as": bool(rnd.get("registered_as")),
        "opened_by_name": rnd.get("opened_by_name") or "",
        "opened_at": format_datetime_kst(rnd.get("opened_at"), "%m/%d %H:%M") or "",
        "files": _files_view(rnd.get("files")),
        "sent": any(isinstance(h, Mapping) and h.get("action") == "TRANSFER" for h in rnd.get("history") or []),
        "last_revision": next((str(h.get("note") or "") for h in reversed(rnd.get("history") or [])
                               if isinstance(h, Mapping) and h.get("action") == "REQUEST_REVISION"), ""),
    }


def build_as_drawing_detail(order: Any, sd: Mapping[str, Any], user: Any) -> dict[str, Any]:
    """실행판 AS 카드·맨 위 단추 값(조회 0 — 이미 읽은 structured_data 로만).

    Returns:
        ``as_stage``·``current``·``past``·``open_as``·``can_*`` 키가 늘 있는 dict.
    """
    sd = sd if isinstance(sd, Mapping) else {}
    as_stage = bool(is_as_drawing_stage(order))
    drawing_ok = bool(user) and evaluate_policy(POLICY_REGISTRY["DRAWING_TEAM"], user).allowed
    review_ok = bool(user) and evaluate_policy(POLICY_REGISTRY["ERP_EDIT"], user).allowed
    cur = current_round(sd)
    current = _round_brief(sd, cur) if cur else None
    open_as = None
    if open_as_cycle_id(dict(sd)):
        cycle = current_cycle(dict(sd)) or {}
        shipment = sd.get("shipment") if isinstance(sd.get("shipment"), Mapping) else {}
        open_as = {
            "received_date": str(cycle.get("received_date") or ""),
            "content": as_content_html_to_text(shipment.get("as_content") or "")[:300],
        }
        open_as["line"] = _card_reception_line(open_as, sd)
    send_items = _send_items(sd, cur) if cur and drawing_ok else []
    status = (current or {}).get("status")
    reception_first = needs_reception_first(order, dict(sd))
    push_verdict = judge_as_push(dict(sd))
    return {
        "as_stage": as_stage,
        "show": bool(as_stage and (current or rounds(sd) or (drawing_ok and not reception_first))),
        "current": current,
        "past": [_round_brief(sd, r) for r in rounds(sd) if not cur or r.get("round_id") != cur.get("round_id")],
        "open_as": open_as,
        "pending_count": len(send_items),
        "send_items": send_items,
        "can_start": bool(as_stage and drawing_ok and cur is None and not reception_first),
        "reception_first": reception_first,
        "can_draw": bool(as_stage and drawing_ok and cur is not None),
        "can_send": bool(as_stage and drawing_ok and status in (STATUS_IN_PROGRESS, STATUS_RETURNED, STATUS_TRANSFERRED)
                         and bool(send_items)),
        "can_upload": bool(as_stage and drawing_ok and cur is not None),
        "can_cancel": bool(as_stage and drawing_ok and status in (STATUS_WAITING, STATUS_IN_PROGRESS)
                           and not (current or {}).get("sent")),
        "can_review": bool(as_stage and review_ok and status == STATUS_TRANSFERRED),
        "can_room_push": bool(as_stage and drawing_ok and room_push_round(sd) is not None),
        # 이 AS 건에서 아직 AS방에 못 올렸을 때만 — 지난 건의 PUSH 이력은 치지 않는다(본사 AS PUSH 와 같은 판정).
        # 차수는 AS 건이 끝나도 닫히지 않아 다음 건까지 남을 수 있다 — 이 차수가 접수한 건이 지금 건일 때만
        # (건 번호가 없는 옛 차수는 가를 수 없어 그대로 보인다).
        "can_channel_retry": bool(as_stage and drawing_ok and current and current.get("registered_as")
                                  and not push_verdict.resend
                                  and (not cur.get("cycle_id") or cur.get("cycle_id") == push_verdict.cycle_id)),
    }


def build_as_media(db: Any, order_id: int, sd: Mapping[str, Any]) -> dict[str, Any]:
    """실행판 AS 카드의 사진 · 동영상(설계서 §4.4 2판) — 조회 1번.

    AS 첨부(``category='as'``) 중 지금 차수 부탁 기록(``request_log_id``)과 지금 AS 접수 기록에 묶인 것만.
    흐름 1(접수 창 사진) · 흐름 2(시작 창 사진) · AS 화면 부탁(작은 창 사진)이 모두 여기에 모인다.
    다른 AS 기록의 사진은 주문 화면 AS 기록에서 본다.

    Returns:
        ``{"groups": [{"label", "items"}], "total"}`` — 사진은 실행판 이미지 보기(``as_media``)의 차례를 든다.
    """
    sd = dict(sd) if isinstance(sd, Mapping) else {}
    cur = current_round(sd) or {}
    reception = current_reception_entry(sd) or {}
    request_id = str(cur.get("request_log_id") or "")
    reception_id = str(reception.get("id") or "")
    ids = [i for i in (request_id, reception_id) if i]
    if not ids:
        return {"groups": [], "total": 0}
    rows = (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id == order_id, OrderAttachment.category == "as",
                    OrderAttachment.as_log_id.in_(ids))
            .all())
    rows.sort(key=attachment_sort_key)
    viewer_index = 0
    groups = []
    for label, log_id in (("도면 부탁 때", request_id), ("AS 접수 때", reception_id)):
        items = []
        for att in rows:
            if not log_id or str(att.as_log_id or "") != log_id or not att.storage_key:
                continue
            is_video = str(att.file_type or "") == "video"
            item = {
                "filename": att.filename or "file",
                "is_video": is_video,
                "key": att.storage_key,
                "view_url": "/api/files/view/" + att.storage_key,
                "download_url": "/api/files/download/" + att.storage_key,
                # 88px 칸 — 320px 작은 그림 길 먼저(30일 캐시), 만들 수 없으면 옛 썸네일 · 원본. 크게 보기는 data-view-url.
                "thumb_url": (list_thumb_url(att.storage_key)
                              or "/api/files/view/" + (att.thumbnail_key or att.storage_key)),
                "viewer_index": None,
            }
            if not is_video:
                item["viewer_index"] = viewer_index
                viewer_index += 1
            items.append(item)
        if items:
            groups.append({"label": label, "items": items})
    return {"groups": groups, "total": sum(len(g["items"]) for g in groups)}
