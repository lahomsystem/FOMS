"""AS 단계 마법사 저장에서 지킬 시트와 받을 시트를 가른다."""

from __future__ import annotations

import copy

#: 마법사 시트에 다는 차수 표시. 없으면 원래 시트다.
SHEET_ROUND_KEY = "as_round_id"


def restore_sheet_tags(saved: list[dict], incoming: list[dict]) -> list[dict]:
    """화면이 보낸 차수 표시를 저장돼 있던 값으로 되돌린다. 차수 표시는 서버만 붙인다."""
    saved_tags = {str(s.get("id")): s.get(SHEET_ROUND_KEY) for s in saved if s.get("id")}
    out = []
    for sheet in incoming:
        tag = saved_tags.get(str(sheet.get("id") or ""))
        if sheet.get(SHEET_ROUND_KEY) != tag:
            sheet = copy.deepcopy(sheet)
            if tag:
                sheet[SHEET_ROUND_KEY] = tag
            else:
                sheet.pop(SHEET_ROUND_KEY, None)
        out.append(sheet)
    return out


def keep_locked_sheets(saved: list[dict], incoming: list[dict], open_id: str | None,
                       report: dict) -> dict[str, dict]:
    """열린 차수의 것이 아닌 시트를 저장된 사본으로 돌려준다. 화면이 고쳤거나 뺀 것은 ``kept`` 에 적는다."""
    saved_by_id = {str(s.get("id")): s for s in saved if s.get("id")}
    incoming_by_id = {str(s.get("id")): s for s in incoming if s.get("id")}
    locked = {}
    for sid, sheet in saved_by_id.items():
        if open_id and sheet.get(SHEET_ROUND_KEY) == open_id:
            continue
        locked[sid] = copy.deepcopy(sheet)
        if incoming_by_id.get(sid) != sheet:
            report["kept"].append(sid)
    return locked


def accept_round_sheets(incoming: list[dict], locked: dict[str, dict], open_id: str | None,
                        report: dict) -> list[dict]:
    """열린 차수의 시트와 새 시트를 차수 표시를 붙여 받는다. 열린 차수가 없으면 새 시트를 버린다."""
    accepted = []
    for sheet in incoming:
        sid = str(sheet.get("id") or "")
        if sid in locked:
            continue
        if not open_id:
            report["dropped"].append(sid)
            continue
        copied = copy.deepcopy(sheet)
        if copied.get(SHEET_ROUND_KEY) != open_id:
            copied[SHEET_ROUND_KEY] = open_id
            report["tagged"].append(sid)
        accepted.append(copied)
    return accepted
