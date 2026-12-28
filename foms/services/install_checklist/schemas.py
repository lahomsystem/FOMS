"""체크리스트 한 줄의 모양과 한도, 화면에 내보내는 글."""

from __future__ import annotations

import re
from typing import Any, Optional

#: 주문 문서에서 기사님께 보이는 체크리스트가 있는 칸. 이 구역만 쓴다.
DOC_KEY = "install_checklist"
#: 마법사 시트 안에서 도면팀이 적는 중인 줄이 있는 칸.
SHEET_KEY = "checklist"
MAX_ROWS = 30
MAX_TEXT = 200
#: 번호의 자리를 재는 도면 종이의 크기.
PAPER_W, PAPER_H = 1478, 1040

NOTICE_TYPE = "INSTALL_CHECKLIST_CHANGED"
CHECKED_POLICY = "INSTALL_CHECKLIST_CHECK"
CHECKED_EVENT = "INSTALL_CHECKLIST_CHECKED"

GONE = "도면팀이 그사이 이 내용을 지웠습니다. 화면을 새로 고쳐 주세요."
FINISHED = "시공을 마친 집이라 확인을 바꿀 수 없습니다."

_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

Row = dict[str, Any]


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _row_error(row: Any) -> Optional[str]:
    if not isinstance(row, dict) or not _ID.match(str(row.get("id") or "")):
        return "체크리스트 형식이 올바르지 않습니다."
    text = row.get("text")
    if not isinstance(text, str):
        return "체크리스트 글 형식이 올바르지 않습니다."
    if len(text) > MAX_TEXT:
        return f"체크리스트 한 줄은 {MAX_TEXT}자를 넘을 수 없습니다."
    for key, most in (("x", PAPER_W), ("y", PAPER_H)):
        value = row.get(key)
        if value is not None and not (_is_number(value) and 0 <= value <= most):
            return "체크리스트 위치 값이 올바르지 않습니다."
    return None


def rows_error(sheet: Any) -> Optional[str]:
    """시트에 적힌 체크리스트를 검사한다. 칸이 없거나 맞으면 None 이다."""
    if not isinstance(sheet, dict) or SHEET_KEY not in sheet:
        return None
    rows = sheet[SHEET_KEY]
    if not isinstance(rows, list):
        return "체크리스트 형식이 올바르지 않습니다."
    if len(rows) > MAX_ROWS:
        return f"체크리스트는 한 시트에 {MAX_ROWS}줄까지 적을 수 있습니다."
    return next((error for error in map(_row_error, rows) if error), None)


def shown_rows(rows: Any) -> list[Row]:
    """기사님께 보일 줄만 고른다. 글이 빈 줄과 id 가 겹친 줄은 뺀다."""
    out: dict[str, Row] = {}
    for row in rows if isinstance(rows, list) else []:
        text = str(row.get("text") or "").strip()
        if not text or row["id"] in out:
            continue
        clean = {"id": row["id"], "text": text}
        if _is_number(row.get("x")) and _is_number(row.get("y")):
            clean.update(x=round(row["x"]), y=round(row["y"]))
        out[row["id"]] = clean
    return list(out.values())


def check_key(sheet_id: str, item_id: str) -> str:
    """확인을 적어 두는 이름. 시트를 복제하면 줄의 id 가 같으므로 시트까지 넣는다."""
    return f"{sheet_id}:{item_id}"
