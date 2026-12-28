"""마법사 시트에 적은 체크리스트를 기사님께 보이는 자리로 올린다."""

from __future__ import annotations

import copy
from collections.abc import Iterable
from typing import Any, Optional

from foms.services.install_checklist.schemas import DOC_KEY, SHEET_KEY, Row, check_key, rows_error, shown_rows
from foms.services.install_checklist.access import enabled
from foms.services.orders.drawing_transfer import clean_sheet_sig

__all__ = ["keep_unsent", "publish", "read_list", "rows_error", "without_rows"]


def read_list(sd: Any) -> dict[str, dict[str, Any]]:
    """주문 문서의 체크리스트. ``sheets`` 와 ``checks`` 가 늘 있다."""
    raw = sd.get(DOC_KEY) if isinstance(sd, dict) else None
    raw = raw if isinstance(raw, dict) else {}
    return {key: raw[key] if isinstance(raw.get(key), dict) else {} for key in ("sheets", "checks")}


def without_rows(state: dict[str, Any]) -> dict[str, Any]:
    """체크리스트를 뺀 도면. 도면의 크기 한도를 잴 때 쓴다. 체크리스트는 줄 수와 글자 수로 따로 막는다."""
    return {**state, "sheets": [{k: v for k, v in sheet.items() if k != SHEET_KEY} for sheet in state["sheets"]]}


def keep_unsent(saved: Iterable[Any], sheets: Iterable[Any]) -> None:
    """화면이 체크리스트 칸을 보내지 않은 시트에 저장돼 있던 줄을 넣는다.

    체크리스트를 모르는 옛 창이 저장해도 지워지지 않게 한다. 줄을 모두 지운 화면은 빈 목록을 보낸다.
    """
    rows = {sheet.get("id"): sheet[SHEET_KEY] for sheet in saved if isinstance(sheet, dict) and SHEET_KEY in sheet}
    for sheet in sheets:
        if isinstance(sheet, dict) and SHEET_KEY not in sheet and sheet.get("id") in rows:
            sheet[SHEET_KEY] = copy.deepcopy(rows[sheet["id"]])


def _merge(rows: list[Row], before: list[Row], sheet_id: str, checks: dict[str, Any]) -> bool:
    """앞서 올린 줄과 견주어 '바뀜'을 붙이고 글이 바뀐 줄의 확인을 푼다. 줄이 늘었거나 글이 바뀌었으면 참이다."""
    old = {row["id"]: row for row in before}
    has_news = False
    for row in rows:
        was, key = old.get(row["id"]), check_key(sheet_id, row["id"])
        rewritten = was is not None and was["text"] != row["text"]
        if (rewritten and checks.pop(key, None)) or (was or {}).get("changed"):
            row["changed"] = True
        has_news = has_news or was is None or rewritten
    return has_news


def publish(sd: dict[str, Any], sigs: Optional[dict[str, Any]]) -> list[str]:
    """저장한 모든 시트의 체크리스트를 기사님께 보이는 자리로 올린다. 주문을 잠근 채로 부르고 ``sd`` 를 고친다.

    Args:
        sd: 이제 저장할 주문 문서의 사본. ``drawing_wizard`` 는 이미 새 도면이다.
        sigs: 시트 id → 지금 그림의 지문. 없으면 전달한 도면과 같은 그림인지 알 수 없어 위치를 숨긴다.

    Returns:
        줄이 늘었거나 글이 바뀐 시트의 id.
    """
    if not enabled():
        return []
    current = read_list(sd)
    checks = dict(current["checks"])
    marks = sigs if isinstance(sigs, dict) else {}
    out: dict[str, Any] = {}
    news: list[str] = []
    for sheet in sd["drawing_wizard"].get("sheets") or []:
        rows = shown_rows(sheet.get(SHEET_KEY)) if isinstance(sheet, dict) else []
        if not rows:
            continue
        sheet_id = sheet["id"]
        if _merge(rows, (current["sheets"].get(sheet_id) or {}).get("items") or [], sheet_id, checks):
            news.append(sheet_id)
        out[sheet_id] = {"sig": clean_sheet_sig(marks.get(sheet_id)), "items": rows}
    alive = {check_key(sheet_id, row["id"]) for sheet_id, sheet in out.items() for row in sheet["items"]}
    if out:
        sd[DOC_KEY] = {"sheets": out, "checks": {key: value for key, value in checks.items() if key in alive}}
    else:
        sd.pop(DOC_KEY, None)
    return news
