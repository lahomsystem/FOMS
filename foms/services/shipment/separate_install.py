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
   ``needs_item_marks`` 를 켠다(답 "'품목 표시 필요' 띄우기"). 그날 보이는 품목을 **전부** 표시했으면 그날 줄은 별도로 옮긴다
   (답 "그날은 별도로 옮기기" — 건수에서 빠지고 별도 묶음, 우리 자수 0).
4. 그 밖 → 지금 그대로(건수에 세고 그날 품목 자수 전부).

시공자 목록 · AS 기사 · 별도 상자 어디에도 없는 이름(직접 쓴 이름)은 지금처럼 우리 이름으로 세고 ``unknown_names`` 에 싣는다
(답 "'설정에 없는 이름' 표시 붙이기"). 아는 이름 집합은 :func:`known_names` 가 설정에서 만든다.

협력사가 맡긴 주문이라고 저절로 빠지지 않는다(답 "시공자 칸에 별도 이름이 있을 때만"). AS 줄인지는 부르는 쪽이 정한다 — 이 함수는
이름 · 종류만 돌려준다(답 "지금처럼 'AS n'"). AS 줄은 :func:`as_row_view` 로 배지만 남긴다.

여러 날 표(기간 보기)는 :func:`judge_span` — 이름 판정은 같고, 지방 상차는 보이는 날 가운데 상차일에 놓인 시공일이 하나라도 있으면
별도다(설계서 §4.2 끝 제안).

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 이미 읽은 주문 칸과 설정만 받는다. 출고 화면(② 단계)이 줄 · 날짜 숫자에 쓴다.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass, replace
from typing import Any, Iterable, Optional

from foms.services.erp_shipment_settings import (
    SEPARATE_KIND_OUTSOURCE,
    SEPARATE_KIND_PARTNER,
    normalize_as_technicians,
    normalize_separate_installers,
)
from foms.services.erp_template_filters import item_spec_w300_value
from foms.services.orders.drawing_confirm_partial import item_ref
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
        unknown_names: 시공자 목록 · AS 기사 · 별도 상자 어디에도 없는 이름(글자 그대로). 아는 이름을 안 넘기면 빈 튜플.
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
    unknown_names: tuple[str, ...] = ()

    @property
    def badges(self) -> tuple[tuple[str, str], ...]:
        """화면 배지 ``((종류 열쇠, 배지 글), …)`` — 템플릿이 열쇠는 ``data-*`` 로만, 글은 화면에 쓴다."""
        return tuple((kind, KIND_LABELS[kind]) for kind in self.kinds if kind in KIND_LABELS)

    @property
    def split_units(self) -> bool:
        """건수에 드는 줄인데 별도 몫 자수가 있다 — 자수 글에 "(우리 9.0 · 별도 7.0)"을 붙인다."""
        return self.counted and self.separate_units > 0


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


def known_names(settings: Any) -> frozenset[str]:
    """설정이 아는 이름(정규화) — 시공자 목록 · AS 기사 · 별도 시공 상자. '설정에 없는 이름' 판정용(쿼리 0).

    Args:
        settings: :func:`~foms.services.erp_shipment_settings.load_erp_shipment_settings` 결과(사전).

    Returns:
        정규화 이름 집합. 설정이 사전이 아니면 빈 집합.
    """
    if not isinstance(settings, dict):
        return frozenset()
    names: set[str] = set()
    workers = settings.get('construction_workers')
    for worker in workers if isinstance(workers, list) else []:
        norm = _normalize_worker_name(worker.get('name') if isinstance(worker, dict) else worker)
        if norm:
            names.add(norm)
    names.update(_normalize_worker_name(n) for n in normalize_as_technicians(settings.get('as_technicians')))
    names.update(separate_map(settings))
    return frozenset(n for n in names if n)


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


def names_hit(sd: Any, sep_map: dict[str, str]) -> bool:
    """시공자 칸에 별도 상자 이름이 하나라도 있나 — 판정 전 빠른 거르기(없고 지방 상차도 아니면 :func:`judge` 는 '지금 그대로').

    생산 탭(``foms/services/production/separate_rows.py``)이 행 수백 개를 다 판정하지 않으려고 쓴다(쿼리 0).
    """
    data = sd if isinstance(sd, dict) else {}
    return bool(sep_map) and any(_normalize_worker_name(n) in sep_map for n in _worker_names(data))


def _marked_uids(sd: dict[str, Any]) -> set[str]:
    """``structured_data.shipment.separate_items``(품목 uid 목록) — 읽기만(저장 길 = ``shipment.writer.normalize_separate_items``)."""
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
    # ③ 같이 든 주문 — 세되 자수는 우리 것만.
    marked = _marked_uids(sd)
    day_items = [it for it in items if isinstance(it, dict)]
    marked_items = [it for it in day_items if item_uid_of(it) in marked]
    if day_items and len(marked_items) == len(day_items):
        # 그날 보이는 품목을 전부 별도로 표시 — 답 "그날은 별도로 옮기기"(건수에서 빼고 별도 묶음, 우리 자수 0).
        return SeparateView(counted=False, separate=True, kinds=kinds, separate_units=total,
                            our_names=ours, separate_names=seps, made_by_us=SEPARATE_KIND_PARTNER in kinds)
    separate_units = _units(marked_items)
    return SeparateView(
        kinds=kinds, our_units=total - separate_units, separate_units=separate_units,
        our_names=ours, separate_names=seps, needs_item_marks=not marked_items,
    )


def _with_unknown(view: SeparateView, names: list[str], sep_map: dict[str, str],
                  known: Optional[Iterable[str]]) -> SeparateView:
    """설정 어디에도 없는 이름을 싣는다(답 "'설정에 없는 이름' 표시 붙이기" — 셈은 그대로 우리 이름)."""
    if known is None:
        return view
    known_set = known if isinstance(known, (set, frozenset)) else set(known)
    unknown = tuple(n for n in names
                    if _normalize_worker_name(n) not in known_set and _normalize_worker_name(n) not in sep_map)
    return replace(view, unknown_names=unknown) if unknown else view


def _judge_days(sd: Any, *, regional: bool, loading_date: Any, stage_code: Any, days: set[datetime.date],
                items: list[Any], sep_map: dict[str, str], today: Optional[datetime.date],
                known: Optional[Iterable[str]]) -> SeparateView:
    """:func:`judge` · :func:`judge_span` 의 몸 — ``days`` 가운데 상차일에 놓인 시공일이 있으면 지방 상차, 아니면 이름 판정."""
    data = sd if isinstance(sd, dict) else {}
    names = _worker_names(data)
    loading = loading_day(loading_date) if regional else None
    if days and loading is not None and days & set(loaded_build_days(data, regional=regional, loading_date=loading_date)):
        view = _load_view(names, sep_map, items, load_mark_text(loading, stage_code, today))
    else:
        view = _named_view(names, sep_map, items, data)
    return _with_unknown(view, names, sep_map, known)


def judge(sd: Any, *, regional: bool, loading_date: Any, stage_code: Any, day: Any, items: list[Any],
          sep_map: dict[str, str], today: Optional[datetime.date] = None,
          known: Optional[Iterable[str]] = None) -> SeparateView:
    """주문 하나의 그날 별도 시공 판정(설계서 §4.2 · §2.1).

    설정 어디에도 없는 직접 쓴 이름은 지금처럼 우리 이름으로 세고, ``known`` 을 넘기면 ``unknown_names`` 에 싣는다.

    Args:
        sd: 주문 ``structured_data``(읽기만).
        regional: ``Order.is_regional``.
        loading_date: ``Order.shipping_scheduled_date``(상차 예정일 글).
        stage_code: ``Order.erp_stage_code`` — 상차 표 꼬리('함' · '지남')만 가른다.
        day: 그날(date 또는 'YYYY-MM-DD').
        items: 그날 보이는 품목(``visible_items_for_dates`` 결과 — 품목마다 시공일이 다를 수 있다, 취소 품목은 이미 빠짐).
        sep_map: :func:`separate_map` 결과.
        today: 오늘(KST) — 상차 표 꼬리용. 안 넘기면 날만 적는다.
        known: :func:`known_names` 결과. 안 넘기면 '설정에 없는 이름'을 가리지 않는다.

    Returns:
        :class:`SeparateView`.
    """
    the_day = _as_date(day)
    return _judge_days(sd, regional=regional, loading_date=loading_date, stage_code=stage_code,
                       days={the_day} if the_day is not None else set(), items=items, sep_map=sep_map,
                       today=today, known=known)


def judge_span(sd: Any, *, regional: bool, loading_date: Any, stage_code: Any, date_from: Any, date_to: Any,
               items: list[Any], sep_map: dict[str, str], today: Optional[datetime.date] = None,
               known: Optional[Iterable[str]] = None) -> SeparateView:
    """하루가 아닌 표(기간 보기)의 판정 — 이름 판정은 :func:`judge` 와 같고, 지방 상차는 보이는 날(``date_from`` ~ ``date_to``)
    가운데 상차일에 놓인 시공일이 하나라도 있으면 별도다(설계서 §4.2 끝 제안).

    Args:
        sd · regional · loading_date · stage_code · sep_map · today · known: :func:`judge` 와 같다.
        date_from: 보이는 첫날(date 또는 'YYYY-MM-DD').
        date_to: 보이는 끝날.
        items: 그 기간에 보이는 품목(``visible_items_for_dates(date_from=, date_to=)``).

    Returns:
        :class:`SeparateView`. 날을 못 읽으면 지방 상차 판정 없이 이름만 본다.
    """
    start, end = _as_date(date_from), _as_date(date_to)
    days: set[datetime.date] = set()
    if start is not None and end is not None and start <= end:
        days = {start + datetime.timedelta(days=i) for i in range((end - start).days + 1)}
    return _judge_days(sd, regional=regional, loading_date=loading_date, stage_code=stage_code, days=days,
                       items=items, sep_map=sep_map, today=today, known=known)


def _order_fields(order: Any) -> dict[str, Any]:
    """판정에 쓰는 주문 칸(이미 읽은 칸만 — 쿼리 0)."""
    return {'regional': bool(getattr(order, 'is_regional', False)),
            'loading_date': getattr(order, 'shipping_scheduled_date', None),
            'stage_code': getattr(order, 'erp_stage_code', None)}


def judge_order(order: Any, day: Any, sep_map: dict[str, str], today: Optional[datetime.date] = None,
                known: Optional[Iterable[str]] = None, items: Optional[list[Any]] = None) -> SeparateView:
    """``Order`` 한 건의 :func:`judge`(이미 읽은 칸만 — 쿼리 0). 그날 품목은 출고 화면과 같은 ``visible_items_for_dates``.

    Args:
        order: Order ORM 객체(``structured_data`` · ``is_regional`` · ``shipping_scheduled_date`` · ``erp_stage_code`` 를 읽어 둔 것).
        day: 그날(date 또는 'YYYY-MM-DD').
        sep_map: :func:`separate_map` 결과.
        today: 오늘(KST) — 상차 표 꼬리용.
        known: :func:`known_names` 결과('설정에 없는 이름').
        items: 이미 고른 그날 품목(줄에 붙은 ``shipment_visible_items``). 안 넘기면 여기서 고른다.

    Returns:
        :class:`SeparateView`.
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    the_day = _as_date(day)
    if items is None:
        items = visible_items_for_dates(order, the_day.isoformat() if the_day else None)
    return judge(sd, day=the_day, items=items, sep_map=sep_map, today=today, known=known, **_order_fields(order))


def judge_order_span(order: Any, date_from: Any, date_to: Any, sep_map: dict[str, str],
                     today: Optional[datetime.date] = None, known: Optional[Iterable[str]] = None,
                     items: Optional[list[Any]] = None) -> SeparateView:
    """``Order`` 한 건의 :func:`judge_span`(기간 보기 — 쿼리 0). 인자는 :func:`judge_order` 와 같고 날만 둘이다."""
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    if items is None:
        items = visible_items_for_dates(order, date_from=str(date_from or ''), date_to=str(date_to or ''))
    return judge_span(sd, date_from=date_from, date_to=date_to, items=items, sep_map=sep_map, today=today,
                      known=known, **_order_fields(order))


def sheet_item_marks(sd: Any, items: list[Any], view: SeparateView, *, is_as: bool) -> Optional[dict[str, Any]]:
    """세부 창 품목마다 '별도 시공' 켜기 자료(설계서 §6 안 A · §8.1 '세부 창') — 같이 든 주문만, 그 밖 None.

    같이 든 주문 = 우리 이름 + 별도 이름이 함께 든 그날 줄(지방 상차 · AS 줄 제외 — 품목 표시가 셈에 안 쓰인다).
    그날 품목을 전부 표시해 별도 묶음으로 옮긴 줄도 이름은 같이 든 주문이라 켜기를 그대로 보인다(끄면 우리 묶음으로 돌아온다).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        items: 그날 보이는 품목(``visible_items_for_dates`` — 원본 품목 dict 그대로).
        view: 그날 판정(:func:`judge_order`).
        is_as: 그날 줄이 AS 줄인가.

    Returns:
        ``{'refs': 품목 참조(uid 또는 'idx:<자리>' — 저장 API 가 받는 값), 'marked': 켬 여부, 'units': 품목 자수,
        'separate_units': 켠 품목 자수 합, 'keep': 그날 안 보이는 품목의 표시 uid(저장 때 같이 보내 지우지 않게),
        'badges': 별도 이름의 종류 배지}``. 같이 든 주문이 아니면 None.
    """
    data = sd if isinstance(sd, dict) else {}
    if is_as or view.load_mark is not None or not (view.our_names and view.separate_names):
        return None
    raw = data.get('items') if isinstance(data.get('items'), list) else []
    position = {id(it): i for i, it in enumerate(raw)}
    marked = _marked_uids(data)
    refs = [item_ref(raw, position[id(it)]) if id(it) in position else '' for it in items]
    flags = [bool(ref) and ref in marked for ref in refs]
    units = [float(item_spec_w300_value(it)) if isinstance(it, dict) else 0.0 for it in items]
    shown = set(refs)
    stored = (data.get('shipment') or {}).get('separate_items') if isinstance(data.get('shipment'), dict) else None
    keep = [str(u) for u in stored if u and str(u) not in shown] if isinstance(stored, list) else []
    return {
        'refs': refs, 'marked': flags, 'units': units, 'keep': keep,
        'separate_units': float(sum(u for u, on in zip(units, flags) if on)),
        'badges': tuple(b for b in view.badges if b[0] != SEPARATE_KIND_LOAD),
    }


def as_row_view(view: SeparateView) -> SeparateView:
    """AS 줄의 판정 — 지금처럼 'AS n'으로 세고 별도 이름의 종류 배지만 남긴다(답 "지금처럼 'AS n'").

    별도 묶음 · 건수 제외 · 지방 상차 표 · '품목 표시 필요'는 AS 줄에 쓰지 않는다(AS 줄은 자수를 세지 않는다).
    '설정에 없는 이름'은 남긴다(AS 기사도 아는 이름이다).
    """
    return replace(view, counted=True, separate=False, load_mark=None, needs_item_marks=False,
                   kinds=tuple(k for k in view.kinds if k != SEPARATE_KIND_LOAD))


__all__ = [
    'KIND_LABELS', 'SEPARATE_KIND_LOAD', 'SeparateView', 'as_row_view', 'judge', 'judge_order', 'judge_order_span',
    'judge_span', 'known_names', 'load_mark_text', 'names_hit', 'separate_map', 'sheet_item_marks',
]
