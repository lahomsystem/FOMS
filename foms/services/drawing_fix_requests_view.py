"""도면 작업실 상세 요청사항 칸의 공장 요청 줄 값(설계서 2026-11-25 §2-2 · §10, D4). 순수 계산 — 쿼리 0(이미 든 주문 JSON).

공장 요청(``drawing_fix.requests``, ``from == "factory"``)을 영업 요청과 같은 목록(요청사항 칸) 맨 위에 새 것부터 그린다
(``templates/drawing/partials/workbench_fix_requests.html``). 한 줄 = "수정 요청 · 공장" · 시각 · 요청한 사람 · 대상 도면 칩 ·
"사유: …" · 사진(지금 사진 보기 길 — ``drawing_revision_files.revision_reference_display_rows``, 내 펜 기록을 붙여 온 요청은 맨 앞에 "펜 기록"
한 칸 — 설계서 2026-12-19 §6-6) · [반영 완료] · [요청 반려], 반려된 요청은
"반려 · 오도면 · 11/25 16:02 · 사유: …" 기록 줄.

* 상태 표: [반영 완료]를 누른 요청 = "반영 완료"(지금 글 — 초록), 누르지 않은 열린 요청 = "미완료"(지금 글 — 색 있는 표, 회색 아님).
  반려된 요청은 표 대신 기록 줄. 단계가 생산 밖으로 나가 닫힌 요청(``via: stage_exit``)은 [반영 완료]를 안 눌렀으면 표 대신 기록 줄
  "주문 단계 변경으로 수정불가 · M/D HH:MM"(사장님 2026-11-25 답), 눌렀으면 "반영 완료" 그대로.
* 단추: ``can_fix_production_drawing``(도면팀 누구나 + 관리자, 생산 · 시공 단계) 이고 요청이 열려 있을 때만 — [반영 완료] ↔ [완료 해제]
  (영업 요청 줄의 지금 단추 글) · [요청 반려].
"""

from __future__ import annotations

from typing import Any, Optional

from foms.services.datetime_kst import md_hm
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.drawing_factory import DRAWING_FIX_KEY
from foms.services.orders.drawing_fix import REQUEST_OPEN, fix_ident, request_checked
from foms.services.orders.drawing_fix_requests import STATE_REJECTED, VIA_STAGE_EXIT, left_numbers, reject_body
from foms.services.orders.drawing_fix_transfer import can_fix_production_drawing
from foms.services.orders.drawing_key_safety import is_own_order_key
from foms.services.orders.drawing_revision_files import is_revision_reference_key, revision_reference_display_rows

_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".heif")


def _target_chips(order_id: int, request: dict[str, Any], current: dict[str, tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    """대상 도면 칩(영업 요청 줄 ``dw_target_chips`` 와 같은 꼴 ``{no, name, view_url, thumb_url}``) — 지금 도면이면 그 번호 · 이름 ·
    그림, 바뀌어 없으면 적힌 번호만("3번 대상")."""
    stored = dict(zip(request.get("targets") or [], request.get("numbers") or []))
    rows = []
    for ident in request.get("targets") or []:
        hit = current.get(ident)
        if hit is None:
            no = stored.get(ident)
            if isinstance(no, int) and not isinstance(no, bool):
                rows.append({"no": no, "name": "", "view_url": ""})
            continue
        no, entry = hit
        key = str(entry.get("key") or "")
        filename = str(entry.get("filename") or key.rsplit("/", 1)[-1])
        image = filename.lower().endswith(_IMAGE_EXTENSIONS) and is_own_order_key(order_id, key)
        view_url = f"/api/files/view/{key}" if image else ""
        rows.append({"no": no, "name": filename.rsplit(".", 1)[0], "view_url": view_url,
                     "thumb_url": (list_thumb_url(key) or "") if view_url else ""})
    return rows


#: 단계가 생산 밖으로 나가며 닫힌 요청의 기록 줄 앞글(사장님 2026-11-25 답 글자 그대로).
STAGE_CLOSED_TEXT = "주문 단계 변경으로 수정불가"


def _status(request: dict[str, Any]) -> tuple[Optional[str], str, str]:
    """(상태 표 — ``checked`` · ``open`` · None, 반려 기록 줄, 단계 나감 기록 줄).

    [반영 완료]를 안 누른 채 단계가 생산 밖으로 나가 닫힌 요청(``via: stage_exit``)은 표 없이 기록 줄
    "주문 단계 변경으로 수정불가 · 11/25 18:25"(반려 기록 줄과 같은 꼴). [반영 완료]를 누른 뒤 닫힌 요청은 "반영 완료" 그대로.
    """
    if request.get("state") == STATE_REJECTED:
        parts = ["반려", str(request.get("rejected_by_name") or "").strip(), md_hm(request.get("rejected_at")),
                 f"사유: {request.get('reject_note') or ''}"]
        return None, " · ".join(p for p in parts if p), ""
    if request_checked(request):
        return "checked", "", ""
    if request.get("state") == REQUEST_OPEN:
        return "open", "", ""
    if request.get("via") == VIA_STAGE_EXIT:
        return None, "", " · ".join(p for p in (STAGE_CLOSED_TEXT, md_hm(request.get("done_at"))) if p)
    return None, "", ""


def _pen_row(order_id: int, request: dict[str, Any]) -> Optional[dict[str, Any]]:
    """요청에 붙은 내 펜 기록(``pen`` 칸)을 사진 칸 한 장으로 — 시안 ⑥. 그림 key 가 이 주문 도면 창구 경로가 아니면 None(칸을 그리지 않는다).

    ``filename`` 은 실제 파일 이름(그림인지 가르는 데 쓴다), 화면에 보일 글은 ``pen_label`` "펜 기록 · 이름".
    """
    pen = request.get("pen")
    key = pen.get("key") if isinstance(pen, dict) else None
    if not is_revision_reference_key(order_id, key):
        return None
    name = str(pen.get("by") or request.get("by_name") or "").strip()
    return {"key": key, "filename": str(pen.get("filename") or "").strip() or key.rsplit("/", 1)[-1], "is_pen": True,
            "pen_label": f"펜 기록 · {name}" if name else "펜 기록"}


def _row(order_id: int, sd: Any, request: dict[str, Any], current: dict[str, tuple[int, dict[str, Any]]],
         can_fix: bool) -> dict[str, Any]:
    badge, reject_line, closed_line = _status(request)
    photos, hidden = revision_reference_display_rows(order_id, request.get("photos"))
    pen_row = _pen_row(order_id, request)
    if pen_row is not None:  # 펜 기록은 사진 줄 맨 앞(같은 크게 보기 묶음의 0번)
        photos = [pen_row, *photos]
    is_open = request.get("state") == REQUEST_OPEN
    checked_by = " · ".join(p for p in (str(request.get("checked_by_name") or "").strip(), md_hm(request.get("checked_at"))) if p)
    return {
        "id": str(request.get("id") or ""), "at_text": md_hm(request.get("at")), "by_name": str(request.get("by_name") or "").strip(),
        "targets": _target_chips(order_id, request, current), "note": str(request.get("note") or ""),
        "photos": photos, "photos_hidden": hidden, "badge": badge, "checked_by": checked_by if badge == "checked" else "",
        "reject_line": reject_line, "closed_line": closed_line, "can_act": can_fix and is_open, "checked": request_checked(request),
        "reject_body": reject_body(left_numbers(sd, request)) if is_open else "",
    }


def factory_requests_view(order: Any, sd: Any, user: Any) -> list[dict[str, Any]]:
    """요청사항 칸 공장 요청 줄들(새 것부터). 공장 요청이 없으면 빈 목록(칸은 지금 그대로).

    Args:
        order: 주문. sd: 그 주문 ``structured_data``(읽기만). user: 보는 사람(단추 술어).
    """
    table = sd.get(DRAWING_FIX_KEY) if isinstance(sd, dict) else None
    requests = [r for r in (table.get("requests") if isinstance(table, dict) else None) or []
                if isinstance(r, dict) and (r.get("from") or "factory") == "factory" and r.get("id")]
    if not requests:
        return []
    current = {fix_ident(entry): (no, entry) for no, entry in enumerate(resolve_final_drawing_files(sd), 1)}
    can_fix = can_fix_production_drawing(user, order)
    rows = [_row(int(order.id), sd, r, current, can_fix) for r in requests]
    return list(reversed(rows))


def mark_focus(rows: list[dict[str, Any]], fix_id: Any) -> bool:
    """서랍 [작업실에서 열기]가 ``?fix=<요청 번호>`` 로 가리킨 공장 카드에 ``focus`` 표지를 단다. 맞는 카드가 있으면 True(없으면 False — 지금처럼 칸만 연다)."""
    want = str(fix_id or "").strip()
    hit = False
    for row in rows:
        row["focus"] = bool(want) and row["id"] == want
        hit = hit or row["focus"]
    return hit


__all__ = ["STAGE_CLOSED_TEXT", "factory_requests_view", "mark_focus"]
