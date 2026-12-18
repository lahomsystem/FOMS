"""알림 누를 곳 중 출고 탭 · 상차지 · 희망 시공일 주소 도우미 — link_target.py 에서 갈라 낸 것.

주소는 읽을 때 정하고 조회는 0번이다(link_target 머리말과 같다). 이 파일은 link_target 을 가져오지 않는다.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from foms.services.notifications.installer_notice_text import construction_home_link
from foms.services.notifications.shipment_change import shipment_change_deep_link
from foms.services.notifications.shipment_load_change import near_install_date

SHIPMENT_URL = "/erp/shipment"
CONSTRUCTION_TEAM = "CONSTRUCTION"  # 시공 기사님 팀 코드(muted_teams.NOTIFICATION_MUTED_TEAMS 와 같다)


def recipient_team(recipient: Any) -> str:
    team = str(getattr(recipient, "team", None) or "").strip().upper()
    return "SALES" if team == "MEASURE" else team


def fact_date(facts: dict) -> str:
    """사실 칸의 새 날짜(바뀐 뒤 날짜 먼저)."""
    return str(facts.get("date_to") or facts.get("date") or "")


def add_focus(url: str, oid: Optional[int]) -> str:
    """출고 탭 주소에 짚을 주문(``focus_order``)을 더한다 — 이미 ``?`` 가 있으면 ``&`` 로. 번호를 모르면 그대로."""
    if not oid:
        return url
    return f"{url}{'&' if '?' in url else '?'}focus_order={int(oid)}"


def remake_board_url(oid: Optional[int], order_sd: Any = None, *, phone: bool = False) -> Optional[str]:
    """재시공 알림(출고팀 · 관리자) — 번호를 모르면 출고 탭 그대로.

    PC: 출고 탭 맨 위 재시공 묶음에서 그 주문 줄을 고르게 한다(``remake=1``). 묶음은 아직 안 끝난 재시공만 담으므로
    재방문을 마친 뒤 옛 알림을 누르면 묶음에 그 주문이 없다 — 그래서 시공일(``date=``)도 함께 실어, 묶음에 없으면
    그날 출고표의 그 줄을 짚는다(시공일이 없으면 날짜 없이).
    날짜는 재방문 날(가장 나중 재시공 건의 ``visit.date``)이 있으면 그날 — 출고표에 재시공 품목 줄이 따로 서는 날이고, PC 묶음도
    그날을 보여 준다(12-18 판정: 처음 시공일을 열면 지난 날의 원래 품목 줄이 짚혔다). 재방문 날이 없으면 시공일.
    폰: 출고 화면에 재시공 묶음이 없다(dashboard.py ``ship_omit_pc_table``). 그 날짜 출고표에서 그 줄을 짚고,
    시공일이 아직 없으면 ``None`` — 부르는 쪽이 폰 주문 상세를 연다(12-18 사장님 "그 주문 날짜 출고표").
    """
    if not oid:
        return SHIPMENT_URL
    visit_day = remake_visit_day(order_sd)
    if visit_day:
        day_link = f"{SHIPMENT_URL}?date={visit_day}"
    else:
        day_link = shipment_change_deep_link(order_sd) if order_sd else SHIPMENT_URL
    has_day = "?date=" in day_link
    if not phone:
        return f"{add_focus(day_link if has_day else SHIPMENT_URL, oid)}&remake=1"
    return add_focus(day_link, oid) if has_day else None


def remake_visit_day(order_sd: Any) -> str:
    """가장 나중(번호가 큰) 재시공 건의 재방문 날 ``YYYY-MM-DD`` — 취소 건은 빼고, 날이 아직 없으면 빈 글."""
    remake = order_sd.get("remake") if isinstance(order_sd, dict) else None
    cycles = remake.get("cycles") if isinstance(remake, dict) else None
    live = [c for c in (cycles if isinstance(cycles, list) else [])
            if isinstance(c, dict) and c.get("status") != "CANCELLED"]
    if not live:
        return ""
    last = max(live, key=lambda c: int(c.get("no") or 0) if str(c.get("no") or "").isdigit() else 0)
    visit = last.get("visit") if isinstance(last.get("visit"), dict) else {}
    day = str(visit.get("date") or "").strip()[:10]
    return day if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else ""


def shipment_url(facts: dict, order_sd: Any, oid: Optional[int] = None) -> str:
    """출고 탭 그 날 그 주문 — 사실 칸 날짜, 없으면 주문의 지금 시공일, 그것도 없으면 오늘."""
    date = fact_date(facts)
    if date:
        return add_focus(f"{SHIPMENT_URL}?date={date}", oid)
    if order_sd:
        return add_focus(shipment_change_deep_link(order_sd), oid)
    return add_focus(SHIPMENT_URL, oid)


def wish_date(order_sd: Any) -> str:
    """협력사가 적은 희망 시공일(``YYYY-MM-DD``) — 우리 시공일이 이미 정해졌으면 빈 글(그때는 시공일이 이긴다)."""
    sd = order_sd if isinstance(order_sd, dict) else {}
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    if str(construction.get("date") or "").strip():
        return ""
    intake = sd.get("partner_intake") if isinstance(sd.get("partner_intake"), dict) else {}
    request = intake.get("requested_construction") if isinstance(intake.get("requested_construction"), dict) else {}
    day = str(request.get("date") or "").strip()[:10]
    return day if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else ""


def wish_url(facts: dict, order_sd: Any, oid: Optional[int]) -> str:
    """협력사 희망 시공일 알림 — 사실 칸 날짜, 없으면 그 주문의 희망 시공일, 그다음 주문의 시공일(출고 화면이 세는 날)."""
    date = fact_date(facts) or wish_date(order_sd)
    if date:
        return add_focus(f"{SHIPMENT_URL}?date={date}", oid)
    return shipment_url(facts, order_sd, oid)


def load_change_date(facts: dict, order_sd: Any) -> Optional[str]:
    """상차지 변경 알림이 가리키는 시공일 — 사실 칸(바뀐 제품의 시공일), 옛 알림은 오늘 · 내일 시공일. 없으면 None."""
    return fact_date(facts) or near_install_date(order_sd)


def load_change_url(facts: dict, order_sd: Any, oid: int, recipient: Any) -> str:
    """상차지 변경 — 시공 기사님은 시공 탭 그 집 상세, 그 밖은 그 날 출고판(그 주문을 짚는다)."""
    date = load_change_date(facts, order_sd)
    if recipient_team(recipient) == CONSTRUCTION_TEAM:
        return construction_home_link(date or "", oid)
    return shipment_url({"date": date} if date else {}, order_sd, oid)
