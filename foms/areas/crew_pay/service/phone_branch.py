"""설치 시공비 — 기사님 폰의 실측 내역 칸(수당-002). 지사로 정산하는 분에게만 보인다.

금액을 아직 못 정한 집은 까닭을 기사님이 알아들을 말로 적는다. 셈은 하지 않는다(:mod:`branch_pay` 가 준 값 그대로).
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from foms.areas.crew_pay.service.phone_view_lines import order_no, won

__all__ = ["measure_rows"]

_WAIT = {"before": ("실측 전", ""), "no_origin": ("금액 정하는 중", "거점 주소가 정해지면 나옵니다"),
         "no_distance": ("금액 정하는 중", "사무실이 거리를 확인하고 있습니다"),
         "moved": ("금액 정하는 중", "실측일이 바뀌어 사무실이 확인하고 있습니다")}


def measure_rows(person: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    """``{count, won, rows: [{name, meta, won, hold}]}``. 지사가 아니거나 실측이 없으면 None."""
    branch = person.get("branch") if isinstance(person.get("branch"), Mapping) else {}
    rows = []
    for m in branch.get("measures") or []:
        day = str(m.get("day") or "")
        text, why = _WAIT.get(str(m.get("status")), ("", ""))
        km = f"{m['km']}km" if m.get("km") is not None and not text and m.get("mode") not in ("amt", "off") else ""
        cancelled = "취소된 주문" if m.get("cancelled") else ""
        rows.append({"name": f"{int(day[5:7])}/{int(day[8:10])} {m.get('customer_name') or '고객 이름 없음'}",
                     "meta": " · ".join(x for x in (order_no(m.get("order_id")), km, cancelled, why) if x),
                     "won": text or won(m.get("amount")), "hold": bool(text)})
    if not rows:
        return None
    return {"count": len(rows), "won": won(branch.get("measure_total")), "rows": rows}
