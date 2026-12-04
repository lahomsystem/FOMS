"""생산 탭 별도 시공(설계서 ``docs/specs/2026-12-03-separate-install-count_SPEC.md`` §9 — ④ 단계) — 생산 행 · 알림 줄에 붙이기만 한다.

판정은 출고 화면과 같은 :mod:`foms.services.shipment.separate_install` 한 곳(``judge`` · ``judge_order``)을 그대로 부른다 — 같은 날 생산 탭
'출고' · '별도'가 출고 화면 숫자와 같아지는 까닭(§9.1). 쿼리 0: 이미 읽은 주문 칸만 쓰고, 설정은 요청 캐시(첫 화면이 행을 만들 때 이미 한 번
읽는다 — :func:`current_sep_map`). 요청 밖(워커)은 설정 읽기 1번.

사장님 답(글자 그대로, §2 · §2.1):

- "협력사 것만 만듭니다" — 협력사 지방 시공 줄은 '만들 것'에 지금처럼(이름 옆 '협력사 시공' 배지), 외주 시공은 생산 탭에서 알림 줄로만.
- §12-10 "시작 전에만 빼기" — 외주 시공 주문은 공정을 시작하기 전(지금 회차 없음 — 첫 화면 ``home_has_run``)이면 행에서 빼고,
  시작했으면 '만들 것'에 남기고 배지만 붙인다.
- §12-11 "보내지 않기" — 외주 시공 주문은 도면 마감 자동 알림을 안 보낸다(``notifications/drawing_deadline_plan.due_alerts``).
- §12-12 "'시공만' 묶음에 같이" — 외주 알림 줄은 지방 시공 알림 줄과 같은 묶음(``production_home_days``), 배지로 가른다.
- "별도로 합치기" · "별도로 세고 둘 다 적기" — 장 머리 '시공 1'이 '별도'로 합쳐지고, 상차일 = 시공일인 지방 주문은 '상차 1 · 별도 1'.

외주 시공 주문 = 출고 화면 판정이 '이름이 모두 외주 시공'(별도 · 공장에서 안 만듦 · 우리 이름 없음)인 주문. 상차일에 놓인 지방 주문은
아니다(자동 판정이 이름보다 앞선다 — 답 "그래도 별도", 공장에서 만들어 싣는다). 같이 든 주문을 그날 품목 전부 표시해 별도로 옮긴 날도
외주 주문이 아니다(이름에 우리 시공자가 있다 — 설계서 §9.2 "이름이 모두 '외주 시공' 종류").
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY, load_erp_shipment_settings
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.production.ship_dates import SHIP_LOAD, SHIP_WISH, order_ship_dates
from foms.services.production_read_model import fetch_production_current_run_ids
from foms.services.shipment.item_workers import has_empty_item
from foms.services.shipment.separate_install import SeparateView, judge, judge_order, names_hit, separate_map
from models import SystemSetting


def current_sep_map() -> dict[str, str]:
    """출고 설정 '별도 시공' 상자 지도(``separate_install.separate_map``) — 생산 첫 화면 요청용(설정은 요청 캐시 — 첫 화면이 행을 만들 때
    이미 한 번 읽어 쿼리 0).

    Returns:
        ``{정규화 이름: 'partner' | 'outsource'}``.
    """
    return separate_map(load_erp_shipment_settings())


def stored_sep_map(db: Any) -> dict[str, str]:
    """요청 밖(워커 · 알림 마무리 · 읽기 전용 도구)용 — 저장된 출고 설정만 읽는다(쿼리 1 · 쓰기 없음). ``load_erp_shipment_settings`` 는
    저장값이 없으면 옛 JSON 을 DB 로 옮겨 쓰므로(읽기 전용 미리 보기가 쓰기를 하게 된다) 여기서는 안 부른다. 저장값이 없으면 빈 지도.

    '별도 시공' 칸은 옛 꼴 투영(``shipment_reference.project_to_legacy_shape``)이 그대로 넘기는 칸이라 저장값을 바로 읽어도 같다.
    """
    raw = db.query(SystemSetting.setting_value).filter(SystemSetting.setting_key == ERP_SHIPMENT_SETTINGS_KEY).scalar()
    return separate_map(raw)


def has_workers(sd: Any) -> bool:
    """시공자 칸에 이름이 하나라도 있나 — 없으면 이름 판정은 늘 '지금 그대로'라 설정을 안 읽는다(쿼리를 아끼는 빠른 거르기)."""
    shipment = sd.get('shipment') if isinstance(sd, dict) and isinstance(sd.get('shipment'), dict) else {}
    workers = shipment.get('construction_workers')
    return isinstance(workers, list) and any(workers)


def _sd(order: Any) -> dict[str, Any]:
    """주문(ORM 또는 칸만 읽은 행)의 ``structured_data`` — 사전이 아니면 빈 사전."""
    sd = getattr(order, 'structured_data', None)
    return sd if isinstance(sd, dict) else {}


def _outsource_view(view: SeparateView) -> bool:
    """이름이 모두 외주 시공인 별도 줄 — 별도 · 공장에서 안 만듦 · 우리 이름 없음."""
    return view.separate and not view.made_by_us and not view.our_names


def is_outsource_sd(sd: Any, ship_kind: Any, sep_map: dict[str, str]) -> bool:
    """외주 시공 주문인가(쿼리 0) — 상차일에 놓인 지방 주문(``ship_kind`` '상차')이 아니고, 날 없는 이름 판정(:func:`judge`)이 '이름이 모두
    외주 시공'이다. 상차일에 놓이지 않은 주문은 판정이 그날과 무관하다(지방 상차 갈래를 안 탄다 — 이름만 본다).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        ship_kind: 그 주문의 출고일 종류(``ship_dates`` 첫 갈래 — '상차' · '시공' · '희망일' · '').
        sep_map: 별도 시공 상자 지도. 비었으면 늘 False.
    """
    if ship_kind == SHIP_LOAD or not names_hit(sd, sep_map):
        return False
    # 제품별 시공자(설계서 2026-12-04-per-item-installer §6.4) — 품목마다 나눈 주문에 시공자가 빈 품목이 있으면 외주 아님
    # (합친 목록만 보면 빈 품목을 놓치고 외주로 뺄 수 있다).
    if has_empty_item(sd):
        return False
    view = judge(sd, regional=False, loading_date=None, stage_code=None, day=None, items=[], sep_map=sep_map)
    return _outsource_view(view)


def is_outsource_order(order: Any, sep_map: dict[str, str]) -> bool:
    """:func:`is_outsource_sd` 의 주문판(쿼리 0) — 출고일 종류는 ``ship_dates.order_ship_dates`` 로 센다.

    Args:
        order: ``structured_data`` · ``is_regional`` · ``shipping_scheduled_date`` · ``partner_org_id`` · ``erp_stage_code`` 를 가진
            주문(ORM 또는 칸만 읽은 행).
        sep_map: 별도 시공 상자 지도.
    """
    if not names_hit(_sd(order), sep_map):
        return False
    ship = order_ship_dates(order)
    return is_outsource_sd(_sd(order), ship[0][1] if ship else '', sep_map)


def day_views(order: Any, ship_kind: Any, ship_days: list[datetime.date],
              sep_map: dict[str, str]) -> dict[datetime.date, SeparateView]:
    """출고 화면이 그 주문을 세는 날마다 그날 판정 — 시공일 전부(상차일에 놓인 지방 주문도 시공일마다) · 시공일 없는 협력사 주문의 희망일
    (확정 대기 희망일, 출고 화면 ``dashboard._partner_pending_orders`` 와 같은 날 — ``ship_dates`` ③ 갈래).

    별도 이름이 없고 상차일에 놓인 지방 주문도 아니면 판정은 '지금 그대로'라 빈 사전(행 수백 개를 다 판정하지 않는다).

    Args:
        order: 주문(ORM — 이미 읽은 칸만).
        ship_kind: 행의 ``ship_kind``('시공' · '상차' · '희망일' · '').
        ship_days: 행의 ``ship_days``.
        sep_map: :func:`current_sep_map` 결과.

    Returns:
        ``{그날: SeparateView}``.
    """
    if ship_kind != SHIP_LOAD and not names_hit(_sd(order), sep_map):
        return {}
    days = [datetime.date.fromisoformat(day) for day in all_construction_dates(_sd(order))]
    if not days and ship_kind == SHIP_WISH:
        days = list(ship_days[:1])
    return {day: judge_order(order, day, sep_map) for day in days}


def sep_on(row: dict[str, Any], day: Optional[datetime.date]) -> Optional[dict[str, Any]]:
    """그 장의 날에 그 행이 '별도'인가 — 별도면 ``{'badges': [{'k': 종류 열쇠, 'w': 배지 글}], 'who': 별도 이름}``, 아니면 None.

    배지 글은 ``separate_install.KIND_LABELS``('지방 상차' · '협력사 시공' · '외주 시공') 그대로 — 화면 틀이 ``T()`` 로 그린다.
    """
    view = (row.get('sep_days') or {}).get(day) if day is not None else None
    if view is None or not view.separate:
        return None
    return {'badges': [{'k': kind, 'w': label} for kind, label in view.badges], 'who': ' · '.join(view.separate_names)}


def attach_separate(rows: Iterable[dict[str, Any]], by_id: dict[Any, Any], sep_map: dict[str, str]) -> None:
    """행마다 별도 칸을 단다(제자리, 쿼리 0) — ``sep_days``(날마다 판정) · ``sep_out``(외주 시공 주문) · ``sep``(판정 기준 날의 별도 표).

    여러 날 장 · 둘째 시공일 장의 사본은 ``production_home_days._pane_row`` 가 그 장의 날로 ``sep`` 을 다시 단다.
    """
    for row in rows:
        order = by_id.get(row.get('id'))
        if order is None:
            continue
        kind = row.get('ship_kind')
        row['sep_days'] = day_views(order, kind, list(row.get('ship_days') or []), sep_map)
        row['sep_out'] = is_outsource_sd(_sd(order), kind, sep_map)
        row['sep'] = sep_on(row, row.get('ship_due'))


def split_separate(rows: list[dict[str, Any]], by_id: dict[Any, Any],
                   out: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """첫 화면 행에 별도 칸을 달고, 공정을 시작하기 전인 외주 시공 주문은 행에서 뺀다(§12-10 "시작 전에만 빼기").

    뺀 행은 ``out`` 에 담는다 — 라우트가 ``production_home_days`` 에 넘겨 그 시공일 장(그날 장만)에 알림 줄로 세운다. 시작한 외주
    주문(``home_has_run``)은 남기고 배지만(``sep``). 행이 없으면 설정도 안 읽는다.

    Args:
        rows: ``build_production_home`` 행(``ship_*`` · ``home_has_run`` 을 단 뒤).
        by_id: 주문 id → 주문(ORM).
        out: 뺀 행을 담을 목록(없으면 버린다).

    Returns:
        남길 행(들어온 순서 그대로).
    """
    if not rows:
        return rows
    attach_separate(rows, by_id, current_sep_map())
    keep: list[dict[str, Any]] = []
    for row in rows:
        if row.get('sep_out') and not row.get('home_has_run'):
            if out is not None:
                out.append(row)
            continue
        keep.append(row)
    return keep


def drop_unmade_outsource(db: Any, orders: list[Any]) -> list[Any]:
    """취소된 주문(묘비 후보) 가운데 공정을 시작하기 전인 외주 시공 주문을 뺀다 — 날짜 장 '취소' 묶음 · '바뀐 것' 묘비가 같은 목록을 쓴다
    (설계서 §9.3 "안 만든 주문에 '만들던 것은 멈춰 주세요'가 뜬다" · 답 "시작 전에만 빼기" — 시작했던 주문은 멈춰야 하니 남긴다).

    쿼리: 외주 시공 주문이 하나라도 있을 때만 지금 회차 읽기 1(없으면 0 — 설정은 요청 캐시, 시공자 칸이 빈 주문뿐이면 설정도 안 본다).

    Args:
        db: 세션.
        orders: 취소된 주문(ORM).

    Returns:
        남길 주문(들어온 순서 그대로).
    """
    named = [order for order in orders if has_workers(_sd(order))]
    if not named:
        return orders
    sep_map = current_sep_map()
    outs = [order for order in named if is_outsource_order(order, sep_map)]
    if not outs:
        return orders
    started = fetch_production_current_run_ids(db, outs)
    gone = {order.id for order in outs if order.id not in started}
    return [order for order in orders if order.id not in gone]


def unmade_outsource(db: Any, order: Any) -> bool:
    """요청 밖(현장 알람 '시공일 바뀜' — 알림 마무리)용: 공정을 시작하기 전인 외주 시공 주문인가. 시공자 칸이 비면 쿼리 0, 아니면 저장된
    출고 설정 읽기 1(:func:`stored_sep_map`), 외주 시공 주문일 때만 지금 회차 읽기 1 더."""
    if not has_workers(_sd(order)) or not is_outsource_order(order, stored_sep_map(db)):
        return False
    return int(order.id) not in fetch_production_current_run_ids(db, [order])


__all__ = ['attach_separate', 'current_sep_map', 'day_views', 'drop_unmade_outsource', 'has_workers', 'is_outsource_order',
           'is_outsource_sd', 'sep_on', 'split_separate', 'stored_sep_map', 'unmade_outsource']
