"""시공일 변경 알림의 날짜 칸 — 날을 옮겼는지, 늘렸는지, 줄였는지 가려 적는다.

출고 일정 변경(``shipment_change``)과 생산 변경(``production_change``) 알림이 함께 쓴다.
옛 날짜 묶음과 새 날짜 묶음의 첫 날끼리 짝지으면 하루 시공을 이틀로 늘릴 때 "12/19 → 12/19"처럼
같은 날 두 번이나 옮긴 것처럼 뜨므로, 빠진 날과 생긴 날을 따로 모은다.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.datetime_kst import get_today_kst
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.shipment_change_alerts import _split_date_tokens


def iso_dates(value: Any) -> list[str]:
    """시공일 칸의 날짜들을 ``YYYY-MM-DD`` 로(못 읽는 조각은 뺀다, 적힌 순서 그대로)."""
    out: list[str] = []
    for token in _split_date_tokens(value):
        normalized = _normalize_date_to_yyyymmdd(token) or _normalize_date_to_yyyymmdd(
            token.replace("/", "-").replace(".", "-")
        )
        if normalized and str(normalized) not in out:
            out.append(str(normalized))
    return out


def pick_day(days: Iterable[Optional[str]]) -> Optional[str]:
    """오늘 이후 가장 이른 날(모두 지났으면 가장 이른 날). 없으면 ``None``."""
    found = sorted(d for d in days if d)
    today = get_today_kst().isoformat()
    return next((d for d in found if d >= today), found[0] if found else None)


def date_change_fields(
    from_dates: Any, to_dates: Any, item_move: Optional[tuple[Optional[str], Optional[str]]] = None
) -> dict[str, str]:
    """사실 칸에 넣을 날짜 칸.

    - 옮김(빠진 날과 생긴 날이 다 있음): ``date_from`` → ``date_to`` — 잠금 화면 "12/19 → 12/22".
    - 늘림(``12/19 → 12/19, 12/20``): ``date`` 에 생긴 날만 — "12/20 시공일이 추가됐습니다".
    - 줄임(``12/19, 12/20 → 12/19``): ``date_from`` 에 빠진 날, ``date`` 에 남은 날(누르면 열 판).

    ``item_move`` 는 제품 단위로 본 ``(빠진 날, 생긴 날)`` — 있으면 그것을 먼저 쓴다.
    """
    before, after = set(iso_dates(from_dates)), set(iso_dates(to_dates))
    gone, new = item_move if item_move and any(item_move) else (pick_day(before - after), pick_day(after - before))
    if gone and new:
        return {"date_from": gone, "date_to": new}
    if new:
        return {"date": new}
    if gone:
        rest = pick_day(after)
        return {"date_from": gone, **({"date": rest} if rest else {})}
    return {}
