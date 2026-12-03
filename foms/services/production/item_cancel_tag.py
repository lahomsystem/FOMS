"""품목 하나만 취소된 주문의 빨간 표 '화장대 취소'(사장님 2026-12-02 답 204 "가. 빨간 표, 확인 뒤에도 남음" · 답 192 "생산 메인 탭
주문 건 뱃지 전체에 알아 차릴 수 있게").

도면 확정 뒤에 취소한 품목(``items[].cancel.source == 'after_confirm'`` — ``foms/api/drawing/erp_orders_item_cancel.py``)만 본다. 확정
창에서 뺀 품목은 생산이 본 적이 없어 표를 달지 않는다. 취소는 품목을 지우지 않고 표시만 붙이므로(``drawing_confirm_partial``) 모두 이미
읽은 주문 JSON · 이미 읽는 사건 줄에서 셈한다(쿼리 0).

- 표 글(:func:`cancel_tag`) — 하나면 "화장대 취소", 둘 이상이면 "화장대 외 1 취소". [확인했어요]와 상관없이 주문이 생산 화면에 있는
  동안 늘 선다. [확인했어요]는 사람마다 '바뀐 것' 줄 · 빨간 테두리 · '바뀜'만 끈다(지금 규칙 그대로).
- 작은 칸 표 글(:func:`cancel_short`) — "취소 1"(취소한 품목 수). 태블릿 날짜 탭 · 도면 카드 판의 '제작 완료' · '도면 · 컨펌 기다림' 작은
  칸에서만 쓴다 — 긴 표가 좁은 칸의 '#번호 · 품목'을 가렸다(사장님 2026-12-02 답 230 ② "작은 칸은 표 글을 짧게"). 큰 줄 · 카드 · PC ·
  인쇄 시트는 :func:`cancel_tag` 그대로.
- 취소된 도면 key(:func:`cancelled_drawing_keys`) — 바뀐 기록에서 품목 취소로 빠진 장의 머리를 "재단 취소된 도면"으로(답 235 (다)).
- '바뀐 것' 줄(:func:`cancel_line`) — 사건 ``ITEM_CANCELLED_AFTER_CONFIRM`` 한 건이 "품목 취소" 한 줄(품목 이름 · 사유). 이벤트 줄이라
  생산 진입 뒤 것만 보인다(D22 그대로).
- 줄 글(:func:`line_alerts` · :func:`drop_cancel_lines`) — 표가 서는 줄(태블릿 · 폰 날짜 줄 · 남은 공정 · 찾기 줄 · 도면 카드)은 바뀐 글에서
  품목 취소 줄을 뺀다(같은 말을 한 화면에 두 번 하지 않는다). PC 줄(``attach_pc_rows`` 가 단 ``pc_due`` 가 있는 행)은 표가 서는 날짜 탭 줄
  (``pc_tag_slot`` — 사장님 2026-12-02 답 218 "PC 날짜 줄")만 빼고, 표가 없는 PC 찾기 · 내 공정 줄은 그대로 "품목 취소 화장대"를 적는다.
"""

from __future__ import annotations

from typing import Any, Iterable

from foms.services.orders.drawing_confirm_partial import (
    CANCEL_SOURCE_AFTER_CONFIRM,
    EXCLUDE_REASON_ITEM_CANCELLED,
    EXCLUDE_REASON_ITEM_CANCELLED_AFTER,
    is_item_cancelled,
)
from foms.services.orders.drawing_confirm_partial_view import _REASON_LABELS
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.production.lang import KO, t

__all__ = [
    "ITEM_CANCEL_EVENT", "ITEM_CANCEL_KIND", "ITEM_CANCEL_LABEL", "cancel_line", "cancel_names", "cancel_short", "cancel_tag",
    "cancelled_after_confirm", "cancelled_drawing_keys", "drop_cancel_lines", "line_alerts",
]

#: 품목 취소로 확정 도면에서 빠진 장의 까닭(확정 창 · 확정 뒤) — '최종 도면에서 뺌'(``not_selected``)은 취소가 아니라 넣지 않는다.
_CANCEL_EXCLUDE_REASONS = (EXCLUDE_REASON_ITEM_CANCELLED, EXCLUDE_REASON_ITEM_CANCELLED_AFTER)

#: 확정 뒤 품목 취소 사건(``erp_orders_item_cancel`` 이 남긴다) — '바뀐 것'이 읽는 사건 종류에 더한다.
ITEM_CANCEL_EVENT = "ITEM_CANCELLED_AFTER_CONFIRM"
#: '바뀐 것' 줄 종류 · 큰 글(종 알림 제목 '[생산] 품목 취소'와 같은 말).
ITEM_CANCEL_KIND = "item_cancel"
ITEM_CANCEL_LABEL = "품목 취소"


def _name(item: dict[str, Any]) -> str:
    return str(item.get("product_name") or item.get("name") or "").strip() or "품목"


def _items(sd: Any) -> list[dict[str, Any]]:
    raw = sd.get("items") if isinstance(sd, dict) else None
    return [it for it in raw if isinstance(it, dict)] if isinstance(raw, list) else []


def cancelled_after_confirm(sd: Any) -> list[dict[str, Any]]:
    """도면 확정 뒤에 취소한 품목(배열 순서 그대로). 확정 창에서 뺀 품목(``drawing_confirm``)은 뺀다."""
    return [it for it in _items(sd) if is_item_cancelled(it) and it["cancel"].get("source") == CANCEL_SOURCE_AFTER_CONFIRM]


def cancel_names(sd: Any) -> list[str]:
    """확정 뒤 취소한 품목 이름(이름이 없으면 '품목') — 표 글 · 찾기 글이 쓴다."""
    return [_name(it) for it in cancelled_after_confirm(sd)]


def cancelled_drawing_keys(sd: Any) -> list[str]:
    """품목 취소로 확정 도면에서 빠진 장 key(``drawing_excluded_files`` 차례, 쿼리 0) — 바뀐 기록 머리 "재단 취소된 도면"(사장님 2026-12-02
    답 235 (다) "\"취소된 도면\"으로", 옛 "재단 옛 도면"). 도면이 바뀌어 옛 도면이 된 장은 빠진 목록에 없어 "옛 도면" 그대로.

    작업 시트 자료(``sheet_parts.sheet_part_extras``)와 PC 도면 목록 창 자료(``pc_sheet.build_part_sheet``)가 ``cancel_keys`` 로 싣는다.
    """
    raw = sd.get("drawing_excluded_files") if isinstance(sd, dict) else None
    files = [f for f in raw if isinstance(f, dict)] if isinstance(raw, list) else []
    keys = (str(f.get("key") or "").strip() for f in files if f.get("excluded_reason") in _CANCEL_EXCLUDE_REASONS)
    return list(dict.fromkeys(k for k in keys if k))


def cancel_tag(names: Iterable[str], lang: str = KO) -> str:
    """표 글 — 없으면 '', 하나면 "화장대 취소", 둘 이상이면 "화장대 외 1 취소"(시안 '같이 정할 것'). 품목 이름은 적힌 그대로, 나머지
    낱말만 ``lang``("화장대 cancelled" — 설계서 2026-12-03 §2-2)."""
    found = [n for n in names if n]
    if not found:
        return ""
    if len(found) == 1:
        return t("{name} 취소", lang, name=found[0])
    return t("{name} 외 {n} 취소", lang, name=found[0], n=len(found) - 1)


def cancel_short(names: Iterable[str], lang: str = KO) -> str:
    """작은 칸 표 글 — 없으면 '', 있으면 "취소 1" · "취소 2"(취소한 품목 수 — 사장님 2026-12-02 답 230 ② "작은 칸은 표 글을 짧게")."""
    found = [n for n in names if n]
    return t("취소 {n}", lang, n=len(found)) if found else ""


def _reason(cancel: dict[str, Any]) -> str:
    """사유 글 — '고객 변심' · '기타(메모)'(도면 작업실 확정 뒤 화면과 같은 낱말). 모르는 사유는 메모만."""
    label = _REASON_LABELS.get(str(cancel.get("reason") or ""), "")
    note = str(cancel.get("note") or "").strip()
    if label and note:
        return f"{label}({note})"
    return label or note


def cancel_line(payload: Any, sd: Any, by_id: Any) -> dict[str, Any] | None:
    """사건 한 건(payload ``cancels`` = ``[{uid, reason, note}]``) → '바뀐 것' 줄 ``{kind, label, names, detail, by_id, by_name}``.

    품목 이름은 지금 주문 품목에서 uid 로 찾는다(없으면 '품목'). ``detail`` = 사유 — '바뀐 것' 탭 작은 글 · 작업 시트 '바뀐 것' 칸.
    취소 목록이 없으면 None.
    """
    cancels = [c for c in (payload.get("cancels") or []) if isinstance(c, dict)] if isinstance(payload, dict) else []
    if not cancels:
        return None
    by_uid = {item_uid_of(it): it for it in _items(sd) if item_uid_of(it)}
    names = [_name(by_uid[c.get("uid")]) if c.get("uid") in by_uid else "품목" for c in cancels]
    reasons = dict.fromkeys(r for r in (_reason(c) for c in cancels) if r)
    return {
        "kind": ITEM_CANCEL_KIND, "label": ITEM_CANCEL_LABEL, "names": ", ".join(names), "detail": " · ".join(reasons),
        "by_id": by_id if isinstance(by_id, int) and not isinstance(by_id, bool) else None, "by_name": "",
    }


def drop_cancel_lines(alerts: Iterable[Any], row: dict[str, Any]) -> list[Any]:
    """표가 선 행(``item_cancel_tag``)이면 바뀐 줄에서 품목 취소 줄을 뺀다 — 표가 이미 말한다. 표가 없으면 그대로."""
    items = list(alerts or [])
    if not row.get("item_cancel_tag"):
        return items
    return [a for a in items if not (isinstance(a, dict) and a.get("kind") == ITEM_CANCEL_KIND)]


def line_alerts(row: dict[str, Any], alerts: Iterable[Any]) -> list[Any]:
    """줄 바뀐 글 재료 — 태블릿 · 폰 줄 · PC 날짜 탭 줄(``pc_tag_slot``)은 :func:`drop_cancel_lines`, 표가 없는 그 밖 PC 줄은 그대로."""
    return list(alerts or []) if "pc_due" in row and not row.get("pc_tag_slot") else drop_cancel_lines(alerts, row)
