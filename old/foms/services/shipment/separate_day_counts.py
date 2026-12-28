"""SQL 로 세는 달력 건수에서 별도 시공을 뺀다 — 프리랜서 달력 '회사 전체 시공 건수' · 협력사 달력 건수.

사장님 2026-12-03 답(설계서 ``docs/specs/2026-12-03-separate-install-count_SPEC.md`` §12-14, 글자 그대로): "달력 둘만 빼기" —
프리랜서 달력 · 협력사 달력은 별도를 빼고, 모바일 홈 · 시공 탭은 지금처럼 다 센다. 그래서 이 함수는 그 두 달력만 부른다
(모바일 홈 · 시공일 고르기 달력은 ``dashboard_control_tower._day_counts`` 그대로).

셈 모집단은 ``_day_counts`` 의 시공 수와 같다(일정 표 시공 줄 + 확정 대기 협력사 희망일). 판정은 출고 화면과 같은
:func:`~foms.services.shipment.separate_install.judge_order` 이고 새 규칙은 없다. 읽는 양을 줄이려고 갈래마다 따로 센다:

* 지방 상차 — 상차일에 놓인 지방 주문은 시공일 전부가 별도다(판정 첫 갈래와 같은 술어
  :func:`~foms.services.production.ship_dates.on_loading_condition`). 시공 수를 세는 **같은 SQL 문** 안에서 뺀다
  (쿼리 수 그대로 · 주문 자료를 안 읽는다).
* 별도 상자 이름 — 상자가 비면 여기서 끝(추가 읽기 0). 아니면 그 날들 시공 줄의 시공자 칸(JSON 칸 하나)만 읽어 별도 이름이
  든 주문을 추리고(쿼리 1), 추린 주문과 확정 대기 희망일 주문만 통째로 읽어(쿼리 1) 판정한다(같이 든 주문 · 그날 품목을
  전부 별도로 표시한 주문은 판정이 가른다).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import distinct, func, not_

from foms.services.partners.schedule_request import pending_request_ids_by_date
from foms.services.production.ship_dates import on_loading_condition
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY
from foms.services.shipment.separate_install import judge_order, names_hit
from models import Order, OrderScheduleDate

#: 시공자 칸(JSON 칸 하나) — 주문 자료를 통째로 싣지 않고 이것만 읽어 별도 이름이 든 주문을 추린다.
_WORKERS = Order.structured_data["shipment"]["construction_workers"]
#: 본 시공자 칸 — AS 접수가 시공자 칸을 비운 주문의 시공 줄은 이 이름으로 가른다(설계서 2026-12-15-as-main-installer-and-as-pay §2.3).
_MAIN_WORKERS = Order.structured_data["shipment"][MAIN_INSTALLERS_KEY]


def _construction_rows(base: Any, date_strs: list[str]) -> Any:
    """그 날들의 시공 일정 줄(지방 상차 주문은 뺀다 — 그 주문은 시공일 전부가 별도)."""
    return (base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
            .filter(OrderScheduleDate.kind == "construction", OrderScheduleDate.date.in_(date_strs),
                    not_(on_loading_condition())))


def _named_separate_by_day(base: Any, date_strs: list[str], sep_map: dict[str, str],
                           pending: dict[int, str]) -> dict[str, int]:
    """별도 상자 이름으로 건수에서 빠지는 (주문, 날) 수 — 날짜별.

    Args:
        base: 달력 모집단 쿼리(``db.query(Order).filter(...)``).
        date_strs: 'YYYY-MM-DD' 목록.
        sep_map: 별도 상자 지도(비어 있지 않다).
        pending: 확정 대기 희망일 주문 ``{주문 번호: 희망일}``(몇 건뿐 — 이름은 통째로 읽어 판정한다).

    Returns:
        ``{날짜: 빠지는 수}``.
    """
    rows = (_construction_rows(base, date_strs)
            .with_entities(Order.id, OrderScheduleDate.date, _WORKERS, _MAIN_WORKERS).all())
    # 시공 일정 줄은 시공 줄이다 — 본 시공자 칸이 있으면 그 이름으로 읽되, 칸을 적은 AS 접수 날 뒤 시공일(다시 시공)은
    # 지금 시공자 칸으로 읽으므로 두 칸 어느 쪽이든 별도 이름이 있으면 고르고, 그날 이름은 아래 판정(``as_row=False``)이 가른다.
    pairs = {(int(oid), str(day)) for oid, day, workers, main in rows
             if any(names_hit({"shipment": {"construction_workers": names}}, sep_map) for names in (main, workers) if names)}
    pairs.update((int(oid), str(day)) for oid, day in pending.items())
    if not pairs:
        return {}
    orders = {o.id: o for o in base.filter(Order.id.in_(sorted({oid for oid, _day in pairs}))).all()}
    out: dict[str, int] = {}
    for oid, day in pairs:
        order = orders.get(oid)
        if order is not None and not judge_order(order, day, sep_map, as_row=False).counted:
            out[day] = out.get(day, 0) + 1
    return out


def construction_counts_ours(base: Any, date_strs: list[str], sep_map: dict[str, str]) -> dict[str, int]:
    """날짜별 시공 건수에서 별도 시공을 뺀 값(출고 화면 '출고' 숫자와 같은 판정).

    Args:
        base: 달력 모집단 쿼리 — 프리랜서 달력은 사람 거르기 없는 타워 base, 협력사 달력은 같은 꼴.
        date_strs: 'YYYY-MM-DD' 목록.
        sep_map: :func:`~foms.services.shipment.separate_install.separate_map` 결과. 비면 지방 상차만 뺀다.

    Returns:
        ``{날짜: 건수}`` — 0 아래로 안 내려간다. 일정이 없는 날은 열쇠가 없을 수 있다.
    """
    if not date_strs:
        return {}
    counts = {str(day): int(n or 0) for day, n in _construction_rows(base, date_strs)
              .with_entities(OrderScheduleDate.date, func.count(distinct(Order.id)))
              .group_by(OrderScheduleDate.date).all()}
    pending = pending_request_ids_by_date(base, date_strs)
    for day in pending.values():
        counts[day] = counts.get(day, 0) + 1
    if sep_map:
        for day, n in _named_separate_by_day(base, date_strs, sep_map, pending).items():
            counts[day] = max(counts.get(day, 0) - n, 0)
    return counts


__all__ = ["construction_counts_ours"]
