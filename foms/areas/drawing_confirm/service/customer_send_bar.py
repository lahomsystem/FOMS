"""고객에게 보내기 줄의 규칙.

PC 결정 바와 모바일 하단 바가 조건을 따로 셈하면 한쪽이 어긋나므로 여기서 한 번만 정한다. ``slot`` 은 모바일 바만
본다. 세 칸에 도면 쪽 버튼, 영업 쪽 주 버튼, 나머지 차례로 두고 넘치면 [더 보기]로 보낸다.
"""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.confirm_drawing_gate import normalize_stage_code

#: 키 → (라벨, 톤). 라벨은 모바일 기준 짧은 이름이다(PC 화면은 길게 바꿔 쓸 수 있다).
_LABELS: dict[str, tuple[str, str]] = {
    "send": ("고객에게 보내기", "primary"),
    "resend": ("다시 보내기", "secondary"),
    "rev_customer": ("수정 요청", "warning"),
    "rev_sales": ("수정 요청", "secondary"),
    "ok": ("고객컨펌 완료", "success"),
    "ok_no_customer": ("고객컨펌 완료", "secondary"),
    "rev_post": ("수정 요청", "warning"),
    "approve_confirm": ("생산으로 넘기기", "success"),
    "production": ("생산 현황 보기", "link"),
    "cancel_revision": ("수정요청 취소", "secondary"),
    "edit_revision": ("요청 고치기", "secondary"),
    "urgent_call": ("긴급 호출", "urgent"),
}

#: 모바일 바에 두는 칸 수(도면 쪽 버튼 포함, 긴급 호출 제외).
MOBILE_BAR_MAIN_SLOTS = 3


def _item(key: str, *, tone: str | None = None) -> dict[str, str]:
    label, default_tone = _LABELS[key]
    return {"key": key, "label": label, "tone": tone or default_tone, "slot": "main"}


def _sales_items(
    *, drawing_status: str, stage_code: str, can_send: bool, sent_this_round: bool,
    can_confirm_receipt: bool, can_cancel_revision: bool, can_edit_revision: bool,
    can_approve_after_confirm: bool,
) -> tuple[list[dict[str, str]], str | None]:
    """영업 쪽 버튼과 주 버튼 키."""
    status = (drawing_status or "").upper()
    items: list[dict[str, str]] = []
    primary: str | None = None
    if status == "TRANSFERRED" and sent_this_round:
        items, primary = _sent_items(can_send, can_confirm_receipt)
    elif status == "TRANSFERRED":
        items, primary = _arrived_items(can_send, can_confirm_receipt)
    elif status == "RETURNED":
        items = _returned_items(can_edit_revision, can_cancel_revision)
    elif status == "CONFIRMED":
        items, primary = _confirmed_items(stage_code, can_send, can_approve_after_confirm)
    if primary is None and items:
        primary = items[0]["key"]
    return items, primary


def _sent_items(can_send: bool, can_confirm_receipt: bool) -> tuple[list[dict[str, str]], str | None]:
    """이번 회차 도면을 고객에게 보낸 뒤의 버튼과 주 버튼 키."""
    items = [_item("resend")] if can_send else []
    items.append(_item("rev_customer"))
    if not can_confirm_receipt:
        return items, None
    return [*items, _item("ok")], "ok"


def _arrived_items(can_send: bool, can_confirm_receipt: bool) -> tuple[list[dict[str, str]], str | None]:
    """도면이 왔고 고객에게는 아직 보내지 않았을 때의 버튼과 주 버튼 키."""
    items = [_item("rev_sales")]
    if can_send:
        items.append(_item("send"))
    if can_confirm_receipt:
        items.append(_item("ok_no_customer"))
    return items, "send" if can_send else None


def _returned_items(can_edit_revision: bool, can_cancel_revision: bool) -> list[dict[str, str]]:
    """수정을 요청해 둔 동안의 버튼."""
    items = [_item("edit_revision")] if can_edit_revision else []
    if can_cancel_revision:
        items.append(_item("cancel_revision"))
    return items


def _confirmed_items(
    stage_code: str, can_send: bool, can_approve_after_confirm: bool,
) -> tuple[list[dict[str, str]], str | None]:
    """고객컨펌을 마친 뒤의 버튼과 주 버튼 키."""
    items = [_item("rev_post")]
    if can_send:
        items.append(_item("send", tone="secondary"))
    if normalize_stage_code(stage_code) != "CONFIRM":
        # 생산으로 넘어간 뒤에만 [생산 현황 보기]를 둔다. 고객컨펌 단계에서 최종 도면을
        # 기다리는 동안은 갈 곳이 없는 단추라 두지 않는다.
        return [*items, _item("production")], None
    if can_approve_after_confirm:
        return [*items, _item("approve_confirm")], "approve_confirm"
    return items, None


def _drawing_team_items(
    *, drawing_status: str, stage_code: str, sent_this_round: bool, can_confirm_receipt: bool,
    can_edit_revision: bool, can_approve_after_confirm: bool, drawing_mobile_buttons: int,
) -> list[dict[str, str]]:
    """영업 쪽이 아닌 사람에게 보일 버튼. 많아야 하나다."""
    status = (drawing_status or "").upper()
    if can_approve_after_confirm and status == "CONFIRMED" and normalize_stage_code(stage_code) == "CONFIRM":
        # 도면팀은 고객컨펌 뒤 최종 도면을 올리고 생산으로 넘긴다.
        key = "approve_confirm"
    elif can_confirm_receipt and status == "TRANSFERRED":
        # 도면팀도 모든 주문의 고객컨펌을 마칠 수 있다. 보내기와 수정 요청은 영업 몫이라 뺀다.
        items = [_item("ok" if sent_this_round else "ok_no_customer")]
        # 모바일 바는 도면 쪽 버튼과 긴급 호출 한 칸을 먼저 두고, 자리가 없으면 [더 보기]로 보낸다.
        room = MOBILE_BAR_MAIN_SLOTS - 1 - max(0, int(drawing_mobile_buttons or 0))
        items[0]["slot"] = "main" if room > 0 else "more"
        return items
    elif can_edit_revision and status == "RETURNED":
        # 담당이 바뀌어 영업 쪽이 아니게 된 요청자도 제 요청은 고칠 수 있다.
        key = "edit_revision"
    else:
        return []
    items = [_item(key)]
    _assign_slots(items, key, drawing_mobile_buttons)
    return items


def _assign_slots(items: list[dict[str, str]], primary: str | None, drawing_mobile_buttons: int) -> None:
    """모바일 바에 남길 버튼과 [더 보기]로 보낼 버튼을 가른다. 주 버튼은 늘 바에 남는다."""
    capacity = max(1, MOBILE_BAR_MAIN_SLOTS - max(0, int(drawing_mobile_buttons or 0)))
    order = sorted(range(len(items)), key=lambda i: (0 if items[i]["key"] == primary else 1, i))
    for rank, idx in enumerate(order):
        items[idx]["slot"] = "main" if rank < capacity else "more"


def build_customer_send_bar(
    *, drawing_status: str, stage_code: Any, sales_side: bool, can_send: bool, sent_this_round: bool,
    can_confirm_receipt: bool, can_cancel_revision: bool, can_edit_revision: bool,
    can_approve_after_confirm: bool, show_urgent_call: bool, drawing_mobile_buttons: int,
) -> list[dict[str, str]]:
    """버튼 목록을 만든다.

    Args:
        drawing_status: 지금 도면 상태(``effective_drawing_status``).
        stage_code: 주문 단계값(영문·한글 모두 받는다).
        sales_side: 영업 쪽인가(``is_admin or (can_sales_domain and not is_drawing_team)``).
        can_send: 영업 쪽이고, 도면이 왔거나 확정됐고, 지금 도면이 1장 이상인가.
        sent_this_round: 이번 회차 도면을 고객에게 보냈나.
        can_confirm_receipt: 고객컨펌을 마칠 수 있나(도면 상태까지 본 값).
        can_cancel_revision: 수정 요청을 취소할 권한이 있나(도면 상태는 여기서 본다).
        can_edit_revision: 수정 요청을 고칠 수 있나. 담당이 바뀐 요청자처럼 영업 쪽이 아니어도 참일 수 있다.
        can_approve_after_confirm: 확정한 뒤 고객컨펌을 승인할 수 있나.
        show_urgent_call: 도면 쪽 PC 긴급 호출을 보이나.
        drawing_mobile_buttons: 모바일 바에 템플릿이 따로 그리는 도면 쪽 버튼 수(전달·전달 취소).

    Returns:
        ``[{key, label, tone, slot}]``.
    """
    stage = str(stage_code or "")
    if sales_side:
        items, primary = _sales_items(
            drawing_status=drawing_status, stage_code=stage, can_send=can_send,
            sent_this_round=sent_this_round, can_confirm_receipt=can_confirm_receipt,
            can_cancel_revision=can_cancel_revision, can_edit_revision=can_edit_revision,
            can_approve_after_confirm=can_approve_after_confirm,
        )
        _assign_slots(items, primary, drawing_mobile_buttons)
    else:
        items = _drawing_team_items(
            drawing_status=drawing_status, stage_code=stage, sent_this_round=sent_this_round,
            can_confirm_receipt=can_confirm_receipt, can_edit_revision=can_edit_revision,
            can_approve_after_confirm=can_approve_after_confirm, drawing_mobile_buttons=drawing_mobile_buttons,
        )
    if show_urgent_call:
        items.append(_item("urgent_call"))
    return items


__all__ = ["MOBILE_BAR_MAIN_SLOTS", "build_customer_send_bar"]
