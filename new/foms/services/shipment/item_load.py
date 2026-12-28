"""제품별 상차지 — 제품마다 어느 공장에서 싣는지 읽고 · 바꾸고 · 하루치로 묶는다.

설계서: 출고 탭 상차지 정하기(2026-12-07, 사장님 핫픽스). 출고 탭에서 "만든 공장"은 중요하지 않다 — 싣는 곳(상차지)이 중요하다.

저장 모양 — ``structured_data.shipment.item_load = {"<품목 참조>": 1|2|12}``. **만든 공장과 다를 때만** 적고, 같아지면 열쇠를 지운다.
12 = 그 제품을 1공장 · 2공장 두 곳에서 나눠 싣는다(``LOAD_BOTH`` — 만든 공장과 늘 다르니 늘 적는다). 풀이는 :func:`places_of_load`.
기본 상차지(만든 공장)는 그 제품에 묶인 도면의 공장이다(``drawing_factory_items.factory_by_item``) — 한 제품 도면이 두 공장에
나뉘면 장 수가 많은 쪽, 같으면 1, 묶인 도면이 없으면 1. 품목 참조는 제품별 시공자(``item_workers``)와 같은 규칙이다
(uid, 없으면 ``idx:<자리>`` — 쓸 때 uid 를 새로 단다).

도장 — ``shipment.load_changed = {"at": 시각, "by_name": 이름, "items": {"<참조>": [앞, 뒤]}}``. 같은 도장 안에서 품목이 또 바뀌면
처음 값(앞)은 그대로 두고 뒤만 고친다. 앞 = 뒤로 돌아오면 그 품목을 지우고, 품목이 하나도 없으면 칸을 지운다.

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음 — 이미 읽은 주문의 ``structured_data`` 만 본다). 쓰는 :func:`apply_item_load` 는 커밋을
하지 않는다(부르는 쪽이 한다).
"""
from __future__ import annotations

import copy
import datetime as _dt
from typing import Any, Iterable, Optional

from foms.services.datetime_kst import now_kst
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.orders.drawing_factory_items import factory_by_item
from foms.services.orders.schedule_row_kind import row_is_as
from foms.services.production.factory_constants import FACTORIES, FACTORY_1, normalize_factory
from foms.services.shipment.item_workers import _uid_or_mint, outsource_refs, ref_aliases

#: ``structured_data.shipment`` 안 상차지 칸 이름.
ITEM_LOAD_KEY = 'item_load'
#: 상차지를 바꾼 도장 칸 이름.
LOAD_CHANGED_KEY = 'load_changed'
#: 알림 합치기용 사슬 칸 이름 — ``{"at": 사슬 시작 시각, "from": {uid: 사슬 처음의 상차지}}``. 도장과 달리 몇 초 뒤면 새로 시작한다.
LOAD_CHAIN_KEY = 'load_chain'
#: 두 곳(1공장 · 2공장에서 나눠 싣기) 값 — 저장 · 화면 · 알림이 같이 쓰는 한 글자. 읽을 때는 :func:`places_of_load` 로 푼다.
LOAD_BOTH = 12
#: 받을 수 있는 상차지 값(1 · 2 · 12).
LOAD_VALUES: tuple[int, ...] = (*FACTORIES, LOAD_BOTH)
#: 연속 변경을 한 알림으로 합치는 창(초) — ``shipment_load_change.DEBOUNCE_SECONDS`` 가 같은 값을 쓴다.
CHAIN_SECONDS = 60


def _place_of(value: Any) -> Optional[int]:
    """받은 값 하나를 상차지 값(1 · 2 · 12)으로 — 비면 None, 그 밖은 ``ValueError``(``normalize_factory`` 는 12 를 모른다)."""
    if isinstance(value, str):
        text = value.strip()
        if text == str(LOAD_BOTH):
            return LOAD_BOTH
    elif isinstance(value, int) and not isinstance(value, bool) and value == LOAD_BOTH:
        return LOAD_BOTH
    return normalize_factory(value)


def places_of_load(value: Any) -> list[int]:
    """상차지 값을 들르는 공장 목록으로 푼다 — 1 → ``[1]``, 2 → ``[2]``, 12 → ``[1, 2]``. 그 밖(빈 값 · 모르는 값)은 ``[]``."""
    try:
        place = _place_of(value)
    except ValueError:
        return []
    if place is None:
        return []
    return list(FACTORIES) if place == LOAD_BOTH else [place]


#: 두 곳에서 나눠 싣는 값의 글(알림 · 폰 안내 · 감사 글이 같이 쓴다 — "12공장" 으로 읽지 않게 여기서만 푼다).
BOTH_TEXT = "1 · 2공장 나눠 싣기"


def load_label(value: Any) -> str:
    """``1`` → ``1공장``, ``2`` → ``2공장``, ``12`` → ``1 · 2공장 나눠 싣기``. 모르는 값은 받은 글 그대로."""
    places = places_of_load(value)
    if len(places) == 2:
        return BOTH_TEXT
    return f"{places[0]}공장" if places else str(value)


def is_both(value: Any) -> bool:
    """두 곳에서 나눠 싣는 값인가."""
    return len(places_of_load(value)) == 2

def _sd_of(order: Any) -> dict[str, Any]:
    sd = getattr(order, 'structured_data', None)
    return sd if isinstance(sd, dict) else {}


def _shipment(sd: dict[str, Any]) -> dict[str, Any]:
    shipment = sd.get('shipment')
    return shipment if isinstance(shipment, dict) else {}


def _made_of(counts: Any) -> int:
    """만든 공장 — 도면 장 수가 많은 쪽, 같거나 없으면 1."""
    if not isinstance(counts, dict) or not counts:
        return FACTORY_1
    best = max(counts.values())
    top = sorted(f for f, n in counts.items() if n == best and f in FACTORIES)
    return top[0] if len(top) == 1 else FACTORY_1


def _stored_of(sd: dict[str, Any]) -> dict[str, int]:
    """저장된 상차지(읽기 — 1 · 2 · 12 가 아닌 값은 없는 것으로 본다)."""
    raw = _shipment(sd).get(ITEM_LOAD_KEY)
    out: dict[str, int] = {}
    for ref, value in (raw.items() if isinstance(raw, dict) else []):
        try:
            place = _place_of(value)
        except ValueError:
            continue
        if place is not None and isinstance(ref, str):
            out[ref] = place
    return out


def _live_rows(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """살아 있는(취소 안 된) 사전 품목마다 ``{pos, item, ref, made, load}`` — 품목 차례."""
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    made_map = factory_by_item(sd)
    stored = _stored_of(sd)
    rows: list[dict[str, Any]] = []
    for pos, item in enumerate(items):
        if not isinstance(item, dict) or is_item_cancelled(item):
            continue
        ref = item_ref(items, pos)
        made = _made_of(made_map.get(ref))
        rows.append({'pos': pos, 'item': item, 'ref': ref, 'made': made, 'load': stored.get(ref, made)})
    return rows


def item_load_map(sd: Any) -> dict[str, tuple[int, int]]:
    """``{참조: (상차지, 만든 공장)}`` — 살아 있는 품목 전부(``structured_data`` 로 바로 읽는 길. 품목 줄 자료가 쓴다)."""
    return {r['ref']: (r['load'], r['made']) for r in _live_rows(sd if isinstance(sd, dict) else {})}


def loads_by_position(sd: Any) -> dict[int, int]:
    """``{품목 자리: 풀어낸 상차지}`` — 살아 있는 품목 전부(감사 diff 가 uid 를 새로 단 앞뒤를 자리로 맞춘다)."""
    return {r['pos']: r['load'] for r in _live_rows(sd if isinstance(sd, dict) else {})}


def resolve_item_load(order: Any) -> dict[str, int]:
    """살아 있는(취소 아닌) 제품 전부 — ``{참조: 풀어낸 상차지(1|2|12)}``."""
    return {ref: load for ref, (load, _made) in item_load_map(_sd_of(order)).items()}


def outsource_of(order: Any) -> frozenset[str]:
    """그 주문에서 '외주 시공' 이름뿐인 품목 참조 — 우리 공장에서 만들지 않아 상차에서 뺀다(사장님 2026-12-11 '따로 표시').

    이 요청의 별도 시공 상자(``erp_shipment_settings.current_separate_map`` — 요청 밖이면 빈 지도라 아무것도 안 뺀다)로 가른다.
    """
    sep_map = current_separate_map()
    return outsource_refs(_sd_of(order), sep_map) if sep_map else frozenset()


def _our_loads(order: Any) -> dict[str, int]:
    """:func:`resolve_item_load` 에서 외주 품목을 뺀 것 — 상차 순서 · 들르는 곳 · 하루치 셈이 읽는다."""
    skip = outsource_of(order)
    return {ref: load for ref, load in resolve_item_load(order).items() if ref not in skip}


def load_places(order: Any) -> list[int]:
    """그 주문이 들르는 상차지 — 정렬된 ``[1]`` · ``[2]`` · ``[1, 2]``. AS 주문 · 제품 없음 · 외주 품목뿐이면 ``[]``."""
    if row_is_as(order):
        return []
    return sorted({place for load in _our_loads(order).values() for place in places_of_load(load)})


def item_load_lines(order: Any) -> list[dict[str, Any]]:
    """제품마다 ``{"ref", "name", "spec", "load", "places", "made", "outsource"}`` — 살아 있는 제품 차례. ``load`` 는 1|2|12, ``places`` 는 풀어낸 ``[1]`` · ``[2]`` · ``[1, 2]``.

    ``outsource`` = '외주 시공' 이름뿐인 제품(:func:`outsource_of`) — 화면은 공장 대신 '외주'로 적고 상차 단추 · 셈에서 뺀다.
    """
    # 이름 · 규격 글 도우미는 무거운 화면 모듈(``erp_template_filters`` → 로그인 · 앱)을 끌어와 새 프로세스에서 순환 import 가
    # 난다 — 이 모듈은 저장 길(``writer`` · 감사 diff)이 일찍 부르므로 쓸 때만 늦게 부른다.
    from foms.services.erp_template_filters import item_spec_w300_display, strip_product_w_filter

    out: list[dict[str, Any]] = []
    skip = outsource_of(order)
    for row in _live_rows(_sd_of(order)):
        item = row['item']
        out.append({
            'ref': row['ref'],
            'name': strip_product_w_filter(str(item.get('product_name') or '').strip()) or '-',
            'spec': str(item_spec_w300_display(item) or ''),
            'load': row['load'],
            'places': places_of_load(row['load']),
            'made': row['made'],
            'outsource': row['ref'] in skip,
        })
    return out


class UnknownItemError(ValueError):
    """받은 참조가 살아 있는 제품이 아니다(없거나 취소됨) — 저장 API 가 "없는 제품" 글을 따로 쓰려고 나눈다."""


def _requested(changes: Any, by_ref: dict[str, dict[str, Any]], aliases: dict[str, str]) -> dict[str, int]:
    """받은 바꿈 검사 — 사전이어야 하고, 참조는 살아 있는 제품이어야 하고, 값은 1 · 2 · 12 여야 한다(아니면 ``ValueError``).

    이미 uid 가 붙은 제품을 가리키는 옛 ``idx:<자리>`` 참조는 그 uid 로 풀어 받는다(:func:`ref_aliases`) — 시공자 저장이 먼저 uid 를 달았어도
    화면의 단추가 옛 참조를 들고 있을 수 있다.
    """
    if not isinstance(changes, dict):
        raise ValueError('상차지는 제품마다 1 · 2 · 12 중 하나로 보내 주세요.')
    out: dict[str, int] = {}
    explicit: set[str] = set()  # 같은 품목을 uid 와 옛 참조로 같이 보내면 uid 쪽 값이 이긴다(JSON 열쇠 차례에 기대지 않는다).
    for ref, value in changes.items():
        raw = str(ref).strip() if isinstance(ref, str) else ''
        key = aliases.get(raw, raw)
        if key not in by_ref:
            raise UnknownItemError('알 수 없는 제품이에요.')
        try:
            place = _place_of(value)
        except ValueError:
            place = None
        if place is None:
            raise ValueError('상차지는 1공장 · 2공장 · 두 곳 중 하나예요.')
        if key == raw:
            explicit.add(key)
        elif key in explicit:
            continue
        out[key] = place
    return out


def apply_item_load_to_sd(sd: dict[str, Any], changes: Any, by_name: str = '',
                          now_iso: Optional[str] = None) -> dict[str, tuple[int, int]]:
    """:func:`apply_item_load` 의 사전 단계 — deepcopy 한 ``structured_data`` 를 제자리에서 고친다.

    Returns:
        풀어낸 상차지가 실제로 바뀐 제품만 ``{제품 uid: (앞, 뒤)}``(받은 ``idx:<자리>`` 참조도 달고 난 uid 로 돌려준다). 바뀐 것이 없으면 ``{}`` 이고 ``sd`` 는 그대로다.

    Raises:
        ValueError: 사전이 아니거나 모르는 참조 · 1 · 2 · 12 가 아닌 값(아무것도 안 바꾼다).
    """
    rows = _live_rows(sd)
    by_ref = {r['ref']: r for r in rows}
    wanted = _requested(changes, by_ref, ref_aliases(sd.get('items')))
    changed = {ref: (by_ref[ref]['load'], place) for ref, place in wanted.items() if place != by_ref[ref]['load']}
    if not changed:
        return {}
    # 만든 공장과 풀어낸 값은 uid 를 달기 전 참조로 읽었다 — 달고 나서는 참조가 uid 로 바뀐다.
    loads_by_pos = {r['pos']: wanted.get(r['ref'], r['load']) for r in rows}
    items = sd['items']
    uid_of_ref: dict[str, str] = {}
    for r in rows:
        uid_of_ref[r['ref']] = _uid_or_mint(items[r['pos']])
    stored: dict[str, int] = {}
    for r in rows:
        place = loads_by_pos[r['pos']]
        if place != r['made']:
            stored[uid_of_ref[r['ref']]] = place
    # 돌려주는 열쇠 = 달고 난 뒤 참조(uid) — 알림이 ``item_load_lines`` 의 참조와 맞춰 제품 이름을 찾는다.
    result = {uid_of_ref[ref]: pair for ref, pair in changed.items()}
    shipment = sd.setdefault('shipment', {})
    if not isinstance(shipment, dict):
        shipment = {}
        sd['shipment'] = shipment
    if stored:
        shipment[ITEM_LOAD_KEY] = stored
    else:
        shipment.pop(ITEM_LOAD_KEY, None)
    live_uids = set(uid_of_ref.values())
    _stamp(shipment, result, live_uids, by_name, now_iso)
    _chain(shipment, result, live_uids, now_iso)
    return result


def _stamp(shipment: dict[str, Any], changed: dict[str, tuple[int, int]], live_uids: set[str],
           by_name: str, now_iso: Optional[str]) -> None:
    """도장 합치기 — 처음 '앞'은 지키고 '뒤'만 고친다. 앞 = 뒤면 그 품목을 지우고, 비면 칸을 지운다."""
    old = shipment.get(LOAD_CHANGED_KEY)
    merged: dict[str, list[int]] = {}
    raw_items = old.get('items') if isinstance(old, dict) and isinstance(old.get('items'), dict) else {}
    for ref, pair in raw_items.items():
        if ref in live_uids and isinstance(pair, list) and len(pair) == 2:
            merged[ref] = [pair[0], pair[1]]
    for ref, (before, after) in changed.items():
        first = merged[ref][0] if ref in merged else before
        merged[ref] = [first, after]
    merged = {ref: pair for ref, pair in merged.items() if pair[0] != pair[1]}
    if not merged:
        shipment.pop(LOAD_CHANGED_KEY, None)
        return
    shipment[LOAD_CHANGED_KEY] = {
        'at': now_iso or now_kst().isoformat(),
        'by_name': str(by_name or '').strip(),
        'items': merged,
    }


def _parse_time(value: Any) -> Optional[_dt.datetime]:
    try:
        return _dt.datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _chain(shipment: dict[str, Any], changed: dict[str, tuple[int, int]], live_uids: set[str],
           now_iso: Optional[str]) -> None:
    """알림 사슬 — 60초 안 연속 변경이면 처음 값(``from``)을 지키고, 지났으면 이번 변경으로 새로 시작한다.

    알림 글이 "처음 → 지금" 을 품목 참조(uid) 단위로 다시 만들 수 있게 한다(글을 되읽어 합치지 않는다 — 이름이 같은 제품도 안 섞인다).
    도장(``load_changed``)은 원래대로 돌아오면 지워지지만 사슬은 창이 끝날 때까지 남아, 돌아온 것을 알림에서도 뺄 수 있다.
    """
    if not changed:
        return
    now_text = now_iso or now_kst().isoformat()
    old = shipment.get(LOAD_CHAIN_KEY) if isinstance(shipment.get(LOAD_CHAIN_KEY), dict) else {}
    started, now = _parse_time(old.get('at')), _parse_time(now_text)
    fresh = False
    try:
        fresh = started is not None and now is not None and 0 <= (now - started).total_seconds() <= CHAIN_SECONDS
    except TypeError:  # 시각대가 있는 값과 없는 값을 견줄 수 없다 — 새로 시작한다.
        fresh = False
    raw = old.get('from') if fresh and isinstance(old.get('from'), dict) else {}
    base = {uid: place for uid, place in raw.items() if uid in live_uids and place in LOAD_VALUES}
    for uid, (before, _after) in changed.items():
        base.setdefault(uid, before)
    shipment[LOAD_CHAIN_KEY] = {'at': old.get('at') if fresh else now_text, 'from': base}


def load_chain_moves(order: Any) -> dict[str, tuple[int, int]]:
    """알림 사슬의 품목마다 ``{uid: (사슬 처음, 지금)}`` — 처음과 지금이 같아진(되돌린) 품목과 죽은 품목은 뺀다."""
    raw = _shipment(_sd_of(order)).get(LOAD_CHAIN_KEY)
    first = raw.get('from') if isinstance(raw, dict) and isinstance(raw.get('from'), dict) else {}
    now = resolve_item_load(order)
    return {uid: (int(place), now[uid]) for uid, place in first.items() if uid in now and int(place) != now[uid]}


def load_chain_age_seconds(order: Any) -> Optional[float]:
    """알림 사슬이 시작된 뒤 흐른 초(사슬이 없거나 시각을 못 읽으면 None) — 알림이 같은 사슬 것인지 가르는 데 쓴다."""
    raw = _shipment(_sd_of(order)).get(LOAD_CHAIN_KEY)
    started = _parse_time(raw.get('at')) if isinstance(raw, dict) else None
    if started is None:
        return None
    if started.tzinfo is None:  # 시각대 없는 값은 KST 로 본다.
        started = started.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=9)))
    return (now_kst() - started).total_seconds()


def apply_item_load(order: Any, changes: Any, by_name: str) -> dict[str, tuple[int, int]]:
    """상차지를 바꿔 주문 ``structured_data`` 에 반영한다 — 커밋은 안 한다(부르는 쪽이 한다).

    검사(1 · 2 · 12 · 알려진 참조 — 아니면 ``ValueError``) 뒤 deepcopy → 수정 → 재대입 → ``flag_modified`` 순서로 쓰고
    ``shipment.load_changed`` 도장도 같이 남긴다. 만든 공장과 같아진 제품은 ``item_load`` 에서 열쇠를 지운다.

    Args:
        order: 주문(``structured_data`` 를 가진 것).
        changes: ``{참조: 1|2|12}``(고치는 제품만).
        by_name: 바꾼 사람 이름(도장).

    Returns:
        풀어낸 상차지가 실제로 바뀐 제품만 ``{제품 uid: (앞, 뒤)}``(바뀐 것이 없으면 ``{}``).
    """
    sd = copy.deepcopy(_sd_of(order))
    result = apply_item_load_to_sd(sd, changes, by_name)
    if not result:
        return {}
    order.structured_data = sd  # 재대입만 — flag_modified · 버전 올리기는 주문 쓰기 길(execute_order_mutation)이 한다.
    return result


def day_load_summary(orders: Iterable[Any]) -> dict[str, int]:
    """하루치 — ``{"homes", "items", "one", "two", "both"}``(집 수 · 제품 수 · 1 을 들르는 집 · 2 를 들르는 집 · 두 곳 들르는 집).

    AS 주문 · 제품 없는 주문은 세지 않는다.
    """
    homes = items = one = two = both = 0
    for order in orders or []:
        places = load_places(order)
        if not places:
            continue
        homes += 1
        items += len(_our_loads(order))  # 두 곳 제품도 한 번만 센다.
        one += 1 if 1 in places else 0
        two += 1 if 2 in places else 0
        both += 1 if len(places) == 2 else 0
    return {'homes': homes, 'items': items, 'one': one, 'two': two, 'both': both}


def _visible_refs(order: Any) -> Optional[set[str]]:
    """그날 보이는 품목 참조(출고 줄이 ``shipment_visible_items`` 를 붙였을 때만) — 없으면 None(주문 전체)."""
    visible = getattr(order, 'shipment_visible_items', None)
    if not isinstance(visible, list):
        return None
    sd = _sd_of(order)
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    ids = {id(it) for it in visible}
    return {item_ref(items, i) for i, it in enumerate(items) if id(it) in ids}


def today_load_plan(orders: Iterable[Any]) -> list[dict[str, Any]]:
    """오늘 상차 순서 — ``[{"place": 1, "stops": [{"name": 고객 이름, "count": 제품 수}, …]}, {"place": 2, …}]``, 1 먼저.

    두 곳(12) 제품은 1 · 2 양쪽 들름에 한 개씩 들어간다. 그 곳에서 싣을 제품이 없는 곳은 뺀다. 줄이 그날 보이는 품목(``shipment_visible_items``)을 달고 있으면 그 품목만 센다.
    AS 주문 · 외주 품목은 세지 않는다. 고객 이름은 실제 이름 그대로(없으면 ``-``).
    """
    stops: dict[int, list[dict[str, Any]]] = {1: [], 2: []}
    for order in orders or []:
        if row_is_as(order):
            continue
        visible = _visible_refs(order)
        counts: dict[int, int] = {}
        for ref, load in _our_loads(order).items():
            if visible is None or ref in visible:
                for place in places_of_load(load):
                    counts[place] = counts.get(place, 0) + 1
        name = str(getattr(order, 'customer_name', None) or '').strip() or '-'
        for place, count in sorted(counts.items()):
            stops[place].append({'name': name, 'count': count})
    return [{'place': place, 'stops': stops[place]} for place in (1, 2) if stops[place]]


__all__ = [
    'CHAIN_SECONDS', 'ITEM_LOAD_KEY', 'LOAD_BOTH', 'LOAD_CHAIN_KEY', 'LOAD_CHANGED_KEY', 'UnknownItemError', 'apply_item_load', 'apply_item_load_to_sd', 'day_load_summary',
    'item_load_lines', 'item_load_map', 'load_chain_age_seconds', 'load_chain_moves', 'load_places', 'loads_by_position', 'outsource_of', 'places_of_load', 'resolve_item_load', 'today_load_plan',
]
