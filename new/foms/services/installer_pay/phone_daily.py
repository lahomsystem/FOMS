"""기사님 폰 — 일 마감한 날만 보이기(사장님 12-27 "일 마감 후 시공자들에게 당일 마감 정산 보이게").

회계팀이 일 마감할 때 굳힌 내역만 읽는다(:func:`day_close_rows.frozen_days`). 마감하지 않은 날 · 달 마감 명세서 · 세금 · 가불은
넣지 않는다. 마감 뒤에 주문이 바뀌어도 사무실이 확인한 그때 금액이 그대로 보인다.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from foms.services.installer_pay.classify import match_key
from foms.services.installer_pay.day_close_rows import frozen_days
from foms.services.installer_pay.phone_view_lines import digits, hold_text, to_int, units_text

BADGE = "closed"
MSG_NO_DAY = "아직 일 마감한 날이 없습니다. 사무실이 그날 시공비 확인을 끝내면 여기에 보입니다."


def daily_person(db: Any, month: str, keys: Optional[frozenset[str]]) -> Optional[dict[str, Any]]:
    """그 달에 일 마감한 내 날들만 담은 사람 사전. 하루도 없으면 None."""
    days = [one["day"] for people in (frozen_days(db, month) if keys else {}).values() for key, one in people.items()
            if match_key(key) in keys or match_key(one.get("worker")) in keys]
    return {"days": days} if days else None


def _won_of(day: Mapping[str, Any]) -> int:
    return sum(to_int(ln["ref"]["amount"]) for ln in day["lines"] if not ln["hold"])


def daily_cells(month: str, days: list[dict[str, Any]], tally: Mapping[str, Any]) -> dict[str, Any]:
    """맨 위 큰 숫자와 확인 중 안내 — 일 마감한 날만 더한 금액이라 세금 · 가불 줄이 없다."""
    units = sum((float(d["units"][:-1]) for d in days if d["units"]), 0.0)
    return {
        "hero": {"label": f"{int(month[5:7])}월 일 마감한 시공비", "badge": {"kind": BADGE, "text": f"일 마감 {len(days)}일"},
                 "net": digits(sum(_won_of(d) for d in days)), "warn": "",
                 "sub": "사무실이 확인을 끝낸 날만 더했습니다. 세금과 가불은 빼기 전입니다."},
        "stats": {"days": len(days), "units": units_text(units), "as_count": tally["as_count"]},
        "hold": {"count": len(tally["hold"]), "text": hold_text(tally["hold"])},
    }
