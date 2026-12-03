"""별도 시공 판정 — 주문 하나가 그날 출고 건수에 드는지, '별도 시공' 묶음에 서는지 한 곳에서 정한다.

설계서 ``docs/specs/2026-12-03-separate-install-count_SPEC.md`` §4(판정) · §2 · §2.1(사장님 답, 글자 그대로가 규칙의 전부).

별도 시공 = 우리 시공팀이 가지 않는 시공. 종류 셋(열쇠는 저장 · 코드용, 화면 글은 :data:`KIND_LABELS`):

- ``load`` 지방 상차 — 저절로. 생산 탭과 **같은 술어**(:func:`foms.services.production.ship_dates.on_loading`)로 상차일에 놓인
  지방 주문의 시공일 전부(:func:`~foms.services.production.ship_dates.loaded_build_days`). 상차일과 시공일이 같은 날도 별도다
  (답 "별도로 세고 둘 다 적기"). 우리 시공자 이름이 있어도 별도다(답 "그래도 별도" — 자동 판정이 이름보다 앞선다).
- ``partner`` 협력사 지방 시공 · ``outsource`` 외주 시공 — 출고 설정 '별도 시공' 상자의 이름(:func:`separate_map`).

그날 줄 하나의 규칙(§4.2):

1. 지방 상차 → 건수에서 빼고 별도 묶음, 남은 자수에서 빼는 자수 0.
2. 시공자 이름이 모두 별도 상자 이름(하나 이상) → 건수에서 빼고 별도 묶음(둘 이상이면 1건 · 종류 여럿, 답 "별도 1건 · 배지 둘").
   협력사가 하나라도 끼면 우리 공장에서 만든다(``made_by_us`` — 답 "협력사 것만 만듭니다").
3. 우리 이름 + 별도 이름(같이 든 주문) → 건수에 세고, 우리 자수 = 그날 품목 − ``structured_data.shipment.separate_items``
   (품목 uid 목록)로 표시한 품목(답 "세되 자수는 우리 것만"). 표시가 하나도 없으면 자수는 전부 우리 것으로 세고
   ``needs_item_marks`` 를 켠다(답 "'품목 표시 필요' 띄우기").
4. 그 밖 → 지금 그대로(건수에 세고 그날 품목 자수 전부).

협력사가 맡긴 주문이라고 저절로 빠지지 않는다(답 "시공자 칸에 별도 이름이 있을 때만"). AS 줄인지는 부르는 쪽이 정한다 — 이 함수는
이름 · 종류만 돌려준다(답 "지금처럼 'AS n'").

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 이미 읽은 주문 칸과 설정만 받는다. 이 단계(①)에서는 아직 어떤 화면 · 집계도 부르지 않는다.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from foms.services.erp_shipment_settings import (
    SEPARATE_KIND_OUTSOURCE,
    SEPARATE_KIND_PARTNER,
    normalize_separate_installers,
)
from foms.services.erp_template_filters import item_spec_w300_value
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.production.ship_dates import SHIP_LOAD, loaded_build_days, loading_day
from foms.services.shipment_dashboard_helpers import _normalize_worker_name, visible_items_for_dates

#: 지방 상차 종류 열쇠(상자에는 없다 — 저절로 판정).
SEPARATE_KIND_LOAD = 'load'
#: 종류 배지 글(목업 배지 글 그대로, 설계서 §4.1).
KIND_LABELS = {
    SEPARATE_KIND_LOAD: '지방 상차',
    SEPARATE_KIND_PARTNER: '협력사 시공',
    SEPARATE_KIND_OUTSOURCE: '외주 시공',
}
#: 상차 표 꼬리 '함'을 붙이는 단계 — 생산 탭 '제작 완료'(시공 단계)와 같은 칸. CS · COMPLETED 는 시공 단계 뒤라 이미 실은 주문이다
#: (설계서 §8.1 "시공 단계(제작 완료)면 '함'"을 시공 단계 뒤까지 넓혀 읽음 — 총괄 보고에 적음).
_LOADED_STAGES = ('CONSTRUCTION', '시공', 'CS', 'COMPLETED')


@dataclass(frozen=True)
class SeparateView:
    """주문 하나의 그날 별도 시공 판정(설계서 §4.1).

    Attributes:
        counted: 출고 건수에 드는가(같이 든 주문 · 별도 아님 = True).
        separate: '별도 시공' 묶음에 서는가(지방 상차 · 이름이 모두 별도).
        kinds: 배지 종류 열쇠(``load`` · ``partner`` · ``outsource``, 겹침 없이 차례대로).
        our_units: 남은 자수에서 빼는 자수(별도 줄은 0).
        separate_units: 별도 몫 자수(별도 줄 = 그날 품목 전부, 같이 든 주문 = 표시한 품목, 그 밖 0).
        our_names: 우리 시공자 이름(별도 상자에 없는 이름 — 글자 그대로).
        separate_names: 별도 상자 이름(글자 그대로).
        load_mark: 지방 상차 줄의 상차 표('상차 12/1' · '상차 12/1 함' · '상차 12/1 지남'), 그 밖 None.
        made_by_us: 우리 공장에서 만드는가 — 이름이 모두 '외주 시공'인 별도 줄만 False.
        needs_item_marks: 같이 든 주문인데 그날 보이는 품목에 별도 표시가 하나도 없다('품목 표시 필요').
    """

    counted: bool = True
    separate: bool = False
    kinds: tuple[str, ...] = ()
    our_units: float = 0.0
    separate_units: float = 0.0
    our_names: tuple[str, ...] = ()
    separate_names: tuple[str, ...] = ()
    load_mark: Optional[str] = None
    made_by_us: bool = True
    needs_item_marks: bool = False


def separate_map(settings: Any) -> dict[str, str]:
    """출고 설정 '별도 시공' 상자 → ``{정규화 이름: 종류}``.

    Args:
        settings: :func:`~foms.services.erp_shipment_settings.load_erp_shipment_settings` 결과(사전).
            ``separate_installers`` 칸이 없거나 꼴이 틀리면 빈 사전.

    Returns:
        이름(앞뒤 공백 빼고 소문자 — 출고 화면 시공자 견주기와 같은 규칙) → ``partner`` | ``outsource``.
    """
    raw = settings.get('separate_installers') if isinstance(settings, dict) else None
    return {_normalize_worker_name(e['name']): e['kind'] for e in normalize_separate_installers(raw)}


def _as_date(value: Any) -> Optional[datetime.date]:
    """date · 'YYYY-MM-DD…' 글 → date. 못 읽으면 None."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value or '').strip()[:10])
    except ValueError:
        return None


def _worker_names(sd: dict[str, Any]) -> list[str]:
    """주문 시공자 칸의 이름(앞뒤 공백 빼고 · 빈 값 버림 · 정규화 이름 중복 버림, 순서 유지). ``{name}`` 사전도 받는다."""
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    raw = shipment.get('construction_workers')
    names: list[str] = []
    seen: set[str] = set()
    for entry in raw if isinstance(raw, list) else []:
        text = str((entry.get('name') if isinstance(entry, dict) else entry) or '').strip()
        norm = _normalize_worker_name(text)
        if norm and norm not in seen:
            seen.add(norm)
            names.append(text)
    return names


def _marked_uids(sd: dict[str, Any]) -> set[str]:
    """``structured_data.shipment.separate_items``(품목 uid 목록) — 읽기만(저장 길은 ③ 단계)."""
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    raw = shipment.get('separate_items')
    return {str(uid) for uid in raw if uid} if isinstance(raw, list) else set()


def _units(items: Iterable[Any]) -> float:
    """품목 자수 합(``item_spec_w300_value`` — 출고 화면 자수와 같은 값)."""
    return float(sum(item_spec_w300_value(it) for it in items if isinstance(it, dict)))


def _kinds_of(names: Iterable[str], sep_map: dict[str, str]) -> tuple[str, ...]:
    """별도 이름들의 종류(겹침 없이 이름 차례대로)."""
    out: list[str] = []
    for name in names:
        kind = sep_map.get(_normalize_worker_name(name))
        if kind and kind not in out:
            out.append(kind)
    return tuple(out)


def load_mark_text(loading: datetime.date, stage_code: Any, today: Optional[datetime.date]) -> str:
    """지방 상차 줄의 상차 표 — '상차 12/1'(오늘 · 앞날, 또는 오늘을 안 넘긴 때) · '상차 12/1 함'(지났고 시공 단계 뒤) ·
    '상차 12/1 지남'(지났는데 아직 그 앞 단계). 생산 탭 알림 줄과 같은 말(``production_home_days._notice_sub``).

    Args:
        loading: 상차 예정일.
        stage_code: ``Order.erp_stage_code`` — 출고 화면은 생산 행이 없어 단계로 가른다(설계서 §8.1).
        today: 오늘(KST). None 이면 꼬리 없이 날만.

    Returns:
        상차 표 글.
    """
    head = f"{SHIP_LOAD} {loading.month}/{loading.day}"
    if today is None or loading >= today:
        return head
    return f"{head} {'함' if str(stage_code or '') in _LOADED_STAGES else '지남'}"


def _load_view(names: list[str], sep_map: dict[str, str], items: list[Any], mark: str) -> SeparateView:
    """① 지방 상차 줄 — 건수 밖 · 별도 묶음 · 남은 자수에서 빼는 자수 0. 같이 적힌 별도 이름의 종류도 배지로 붙인다."""
    seps = tuple(n for n in names if _normalize_worker_name(n) in sep_map)
    return SeparateView(
        counted=False, separate=True, kinds=(SEPARATE_KIND_LOAD, *_kinds_of(seps, sep_map)),
        our_units=0.0, separate_units=_units(items),
        our_names=tuple(n for n in names if n not in seps), separate_names=seps, load_mark=mark,
    )


def _named_view(names: list[str], sep_map: dict[str, str], items: list[Any], sd: dict[str, Any]) -> SeparateView:
    """② · ③ · ④ — 이름으로 가르는 줄(지방 상차가 아닌 날)."""
    seps = tuple(n for n in names if _normalize_worker_name(n) in sep_map)
    ours = tuple(n for n in names if n not in seps)
    total = _units(items)
    if not seps:  # ④ 별도 이름 없음 — 지금 그대로.
        return SeparateView(our_units=total, our_names=ours)
    kinds = _kinds_of(seps, sep_map)
    if not ours:  # ② 이름이 모두 별도 상자 이름 — 건수 밖. 협력사가 끼면 공장에서 만든다.
        return SeparateView(counted=False, separate=True, kinds=kinds, separate_units=total,
                            separate_names=seps, made_by_us=SEPARATE_KIND_PARTNER in kinds)
    # ③ 같이 든 주문 — 세되 자수는 우리 것만. 그날 보이는 품목을 전부 표시했으면 건수 1 · 우리 자수 0(§12-4 답 대기 — 권함 안 1).
    marked = _marked_uids(sd)
    marked_items = [it for it in items if item_uid_of(it) in marked]
    separate_units = _units(marked_items)
    return SeparateView(
        kinds=kinds, our_units=total - separate_units, separate_units=separate_units,
        our_names=ours, separate_names=seps, needs_item_marks=not marked_items,
    )


def judge(sd: Any, *, regional: bool, loading_date: Any, stage_code: Any, day: Any, items: list[Any],
          sep_map: dict[str, str], today: Optional[datetime.date] = None) -> SeparateView:
    """주문 하나의 그날 별도 시공 판정(설계서 §4.2 · §2.1).

    설정 어디에도 없는 직접 쓴 이름은 우리 이름으로 본다(§12-6 답 대기 — 권함 안 1, 지금과 같다).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        regional: ``Order.is_regional``.
        loading_date: ``Order.shipping_scheduled_date``(상차 예정일 글).
        stage_code: ``Order.erp_stage_code`` — 상차 표 꼬리('함' · '지남')만 가른다.
        day: 그날(date 또는 'YYYY-MM-DD').
        items: 그날 보이는 품목(``visible_items_for_dates`` 결과 — 품목마다 시공일이 다를 수 있다, 취소 품목은 이미 빠짐).
        sep_map: :func:`separate_map` 결과.
        today: 오늘(KST) — 상차 표 꼬리용. 안 넘기면 날만 적는다.

    Returns:
        :class:`SeparateView`.
    """
    data = sd if isinstance(sd, dict) else {}
    names = _worker_names(data)
    the_day = _as_date(day)
    loading = loading_day(loading_date) if regional else None
    if the_day is not None and loading is not None and the_day in loaded_build_days(
            data, regional=regional, loading_date=loading_date):
        return _load_view(names, sep_map, items, load_mark_text(loading, stage_code, today))
    return _named_view(names, sep_map, items, data)


def judge_order(order: Any, day: Any, sep_map: dict[str, str], today: Optional[datetime.date] = None) -> SeparateView:
    """``Order`` 한 건의 :func:`judge`(이미 읽은 칸만 — 쿼리 0). 그날 품목은 출고 화면과 같은 ``visible_items_for_dates``.

    Args:
        order: Order ORM 객체(``structured_data`` · ``is_regional`` · ``shipping_scheduled_date`` · ``erp_stage_code`` 를 읽어 둔 것).
        day: 그날(date 또는 'YYYY-MM-DD').
        sep_map: :func:`separate_map` 결과.
        today: 오늘(KST) — 상차 표 꼬리용.

    Returns:
        :class:`SeparateView`.
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    the_day = _as_date(day)
    items = visible_items_for_dates(order, the_day.isoformat() if the_day else None)
    return judge(sd, regional=bool(getattr(order, 'is_regional', False)),
                 loading_date=getattr(order, 'shipping_scheduled_date', None),
                 stage_code=getattr(order, 'erp_stage_code', None), day=the_day, items=items,
                 sep_map=sep_map, today=today)


__all__ = [
    'KIND_LABELS', 'SEPARATE_KIND_LOAD', 'SeparateView', 'judge', 'judge_order', 'load_mark_text', 'separate_map',
]
