"""태블릿 출고 탭 "하루치 출고표" 묶음 · 사람별 집계 (설계서 §14.3, 결정 D25).

DB 를 건드리지 않는 순수 함수. 라우트가 이미 정렬 · 로드한 줄(Order) 과 시공자 설정만
받아 시공자 묶음 목록과 이름판용 사람별 `건수 · 자수` 를 만든다.

규칙
- 묶음 키 = 그 줄의 첫 유효 시공자(기존 `sort_shipment_rows` 와 같은 규칙).
- 묶음 순서 = 시공자 없음(시공 줄) → 설정에 적힌 시공자 순 → 설정에 없는 이름(이름 순) → 시공자 없는 AS 줄(맨 아래).
  AS 는 접수 때 시공자 칸을 비우므로(2026-11-23) 아직 안 정한 AS 가 늘 있다 — 급한 시공 줄 위에 섞이지 않게 아래로 모은다
  (사장님 2026-11-24 "배정 안 된 AS 건은 하단 배치").
- 묶음 안 = 일반 줄 먼저, AS 줄 뒤(그 안에서는 들어온 순서 유지).
- AS 줄인지는 줄에 붙은 그날 줄 종류(``schedule_row_kind``)로 정한다 — 본 흐름이 열린 AS 주문의 시공일 줄은 일반 줄.
- 자수(D25) = 줄 자수 ÷ 그 줄 시공자 수. AS 줄은 건수만 세고 자수는 0. 단 시공을 못 마치고 AS 로 다시
  나가는 줄(``row_as_keeps_units``)은 자수를 센다(사장님 2026-12-23 — 날짜 단추의 남은 자수와 같게).
- 사람 색 번호(1~10, 넘으면 돌려 씀) = 묶음 순서대로 묶음 주인 → 둘째 이후로만 나온
  사람(화면 순서) → 그날 줄이 없는 설정 시공자(설정 순서). 같은 사람은 어디서나 같은 번호.
- 별도 시공(설계서 2026-12-03-separate-install-count §4.2 · §8.1) — 출고 화면만 ``separate=True`` 로 켠다. 줄에 붙은
  판정(``order.shipment_separate``)으로 별도 줄은 맨 끝 '별도 시공' 묶음(시공자 없는 AS 묶음보다도 아래)에 모으고, 같이 든
  주문의 묶음 열쇠는 첫 **우리** 이름이다. 사람별 자수 = 우리 자수 ÷ 우리 이름 수, 별도 이름은 건수만 센다.
  끈 채 부르는 곳(시공 탭 · 협력사 출고 탭)은 지금과 같은 결과다.
- 이름판 '별도 시공' 묶음(§8.1 '이름판' · ③ 단계) — 출고 화면이 별도 상자 이름(``separate_installers``)을 넘기면 이름판
  자료(people) 맨 끝에 설정 차례대로 싣고 ``sep``(종류 열쇠)를 붙인다. 그날 줄이 없는 이름도 0건으로 나온다.
- 제품별 시공자(설계서 2026-12-04-per-item-installer §6.2 · §7 8 · 9번 줄) — 판정이 붙은 줄은 이름을 **그날 품목에서** 읽는다
  (``view.names``). 묶음 열쇠 = 그날 품목 첫 우리 이름(우리 이름이 없으면 '시공자 없음'), 사람별 자수 = 품목 몫의 합
  (``view.shares`` — 답 2 "똑같이 나누기"), 사람별 건수 = 그날 품목 어디에든 이름이 든 주문 수(답 8). 품목 칸이 없는 주문은
  지금과 같은 값이 나온다. 화면(② 단계)이 읽는 값: ``unassigned_orders``('시공자 없음' = 이름 없는 주문 + 빈 품목이
  있는 주문, §2.3-4 — 위 줄 알약 · 틈 줄 · 태블릿 묶음 글) · 묶음마다 ``elsewhere``("1건은 ○○ 묶음에" — 그 사람 이름이 든 줄이
  다른 묶음에 선 수) · 줄마다 ``item_lines``(품목 줄 칸 자료 — ``item_lines.build_item_lines``).
"""
from __future__ import annotations

from typing import Any

from foms.services.orders.schedule_row_kind import row_as_keeps_units, row_as_visit_too, row_is_as
from foms.services.shipment.item_lines import build_item_lines
from foms.services.shipment.separate_install import row_names_sd
from foms.services.shipment.day_load import day_summary
from foms.services.shipment_dashboard_helpers import (
    _normalize_worker_name,
    visible_spec_units,
)

COLOR_COUNT = 10
#: '별도 시공' 묶음 열쇠(이름이 될 수 없는 값 — 정규화 이름은 앞뒤 공백을 뺀 글이라 제어 글자로 시작하지 않는다).
SEPARATE_GROUP_KEY = '\x00separate'
#: 라우트가 줄에 붙이는 별도 시공 판정 칸 이름(``SeparateView``).
SEPARATE_ATTR = 'shipment_separate'


def _row_workers(order: Any) -> list[str]:
    """줄의 유효 시공자 이름 목록(앞뒤 공백 제거 · 빈 값 버림 · 정규화 이름 중복 제거).

    시공 줄은 본 시공자 칸, AS 줄은 지금 시공자 칸을 읽는다(``separate_install.row_names_sd`` — 줄에 붙은 그날 줄 종류).

    Args:
        order: Order ORM 객체(또는 같은 속성을 가진 객체).

    Returns:
        처음 나온 글자 그대로의 이름 목록(순서 유지).
    """
    raw = (row_names_sd(order).get('shipment') or {}).get('construction_workers') or []
    if not isinstance(raw, list):
        return []
    names: list[str] = []
    seen: set[str] = set()
    for w in raw:
        text = str(w or '').strip()
        norm = _normalize_worker_name(text)
        if norm and norm not in seen:
            seen.add(norm)
            names.append(text)
    return names


def _color_for(position: int) -> int:
    """0부터 센 자리를 1~10 색 번호로 바꾼다(10 넘으면 돌려 씀)."""
    return position % COLOR_COUNT + 1


def _row_shares(view: Any, as_row: bool, units: float, ours: list[str]) -> dict[str, float]:
    """줄 하나의 사람별 자수 ``{정규화 이름: 자수}`` — AS 줄 · 자수 없는 줄은 0(D25 · 답 2).

    판정이 붙은 줄은 품목 몫(``view.shares``)을, 판정 없이 부르는 곳(시공 탭 · 협력사 출고 탭)은 지금처럼 줄 자수 ÷ 우리 이름 수.
    자수가 0 인 줄(ERP 가 아닌 옛 주문 — ``visible_spec_units`` 가 0)은 몫도 0 이다(지금 셈과 같게).
    """
    if as_row or not units:
        return {}
    if view is not None and view.names is not None:
        return {_normalize_worker_name(name): float(share) for name, share in view.shares}
    norms = {_normalize_worker_name(n) for n in ours}
    our_units = units if view is None else (0.0 if view.separate else max(units - float(view.separate_units or 0.0), 0.0))
    return {norm: our_units / len(norms) for norm in norms} if norms else {}


def _prepare_entry(order: Any, separate: bool) -> tuple[dict, str]:
    """줄 하나 → (묶음 · 집계용 줄 자료, 묶음 열쇠(정규화 이름 · '' · :data:`SEPARATE_GROUP_KEY`))."""
    as_row = row_is_as(order)
    keeps = as_row and row_as_keeps_units(order)
    units = 0.0 if as_row and not keeps else float(visible_spec_units(order) or 0.0)
    view = getattr(order, SEPARATE_ATTR, None) if separate else None
    # 판정이 붙은 줄은 그날 품목 이름(제품별 시공자 §6.5), 아니면 주문 목록(지금 그대로).
    per_item = view is not None and view.names is not None
    names = list(view.names) if per_item else _row_workers(order)
    sep_norms = {_normalize_worker_name(n) for n in getattr(view, 'separate_names', ())} if view is not None else set()
    ours = [n for n in names if _normalize_worker_name(n) not in sep_norms]
    is_sep = bool(view is not None and view.separate and not as_row)
    entry = {
        'order': order,
        'view': view,
        'is_as': as_row,
        'as_visit_too': row_as_visit_too(order),
        'units': units,
        'names': names,
        'shares': _row_shares(None, False, units, ours) if keeps else _row_shares(view, as_row, units, ours),
        # 그날 빈 품목 수 — 이름이 든 시공 줄에서만 '시공자 없음'에 더 센다(§2.3-4, AS 줄은 품목 칸이 없다 §2.3-9).
        'empty_items': int(view.empty_items) if per_item and not as_row and not is_sep else 0,
    }
    if is_sep:
        return entry, SEPARATE_GROUP_KEY
    if per_item and not as_row:
        # 묶음 = 그날 품목을 차례로 보며 처음 나오는 우리 시공자(§2.2) — 우리 이름이 없으면 '시공자 없음'.
        return entry, _normalize_worker_name(ours[0] if ours else '')
    head = ours[0] if ours else (names[0] if names else '')
    return entry, _normalize_worker_name(head)


def _elsewhere(prepared_keys: list[tuple[dict, str]], ordered: list[tuple[str, list[dict]]],
               display_name: dict[str, str]) -> dict[str, list[dict]]:
    """묶음마다 "k건은 ○○ 묶음에" 자료(답 5 · §8.7) — ``{묶음 열쇠: [{'name', 'count', 'separate'}]}``.

    사람 묶음: 그 사람 이름이 든 줄이 다른 묶음에 선 수. '시공자 없음'(열쇠 ''): 빈 품목이 있는데 사람 묶음에 선 줄 수.
    """
    counts: dict[str, dict[str, int]] = {}
    for entry, key in prepared_keys:
        for name in entry['names']:
            norm = _normalize_worker_name(name)
            if norm != key:
                counts.setdefault(norm, {})[key] = counts.get(norm, {}).get(key, 0) + 1
        if entry['empty_items'] and key not in ('', SEPARATE_GROUP_KEY):
            counts.setdefault('', {})[key] = counts.get('', {}).get(key, 0) + 1
    order_keys = [key for key, _entries in ordered]
    out: dict[str, list[dict]] = {}
    for owner, by_group in counts.items():
        out[owner] = [{'name': '' if key in ('', SEPARATE_GROUP_KEY) else display_name.get(key, ''), 'count': by_group[key],
                       'separate': key == SEPARATE_GROUP_KEY}
                      for key in dict.fromkeys(order_keys) if key in by_group]
    return out


def _separate_people(separate_installers: list | None) -> dict[str, tuple[str, str]]:
    """별도 상자 → ``{정규화 이름: (글자 그대로 이름, 종류 열쇠)}``(설정 차례, 처음 나온 이름만)."""
    out: dict[str, tuple[str, str]] = {}
    for entry in separate_installers or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get('name') or '').strip()
        norm = _normalize_worker_name(name)
        kind = str(entry.get('kind') or '').strip()
        if norm and kind and norm not in out:
            out[norm] = (name, kind)
    return out


_OUTSOURCE_NAME = '외주'


def _people_order(crew_norms, tech_only, sep_people, settings_by_norm, display_name):
    """이름판 차례(사장님 2026-12-07): 우리 시공자는 가나다순 · '외주'는 그 끝 → AS 기사 → 별도 시공.

    표 묶음 차례는 설정 차례 그대로이고 이 차례는 이름판(people)에만 쓴다. 정렬은 파이썬 문자열 비교라 한글 음절이 곧 가나다순이다.
    """
    def _key(norm):
        name = settings_by_norm[norm]['name'] if norm in settings_by_norm else display_name.get(norm, norm)
        return (1 if name.strip() == _OUTSOURCE_NAME else 0, name)

    crew = sorted((n for n in crew_norms if n not in sep_people), key=_key)
    techs = [n for n in tech_only if n not in sep_people]
    return crew + techs + list(sep_people)


def build_tablet_day_sheet(
    rows: list, worker_settings: list, target_date: str | None, as_technicians: list | None = None,
    separate: bool = False, separate_installers: list | None = None,
) -> dict:
    """하루치 출고표의 시공자 묶음 · 사람별 집계를 만든다(추가 쿼리 없음).

    Args:
        rows: 그날(또는 기간) 출고 줄 Order 리스트. 들어온 순서를 묶음 안 순서로 쓴다.
        worker_settings: normalize_erp_shipment_workers 결과([{name, capacity, off_dates}]).
        target_date: 'YYYY-MM-DD'. None 이면(기간 보기) 쉬는 날 판정을 하지 않는다.
        as_technicians: 출고 설정의 AS 기사 이름 목록. 이름판 자료(people)에 ``as_tech`` 표식으로 싣는다 —
            AS 줄의 이름판은 AS 기사를 먼저 보이고, 시공 줄의 이름판은 AS 기사를 숨긴다(tablet-ship-assign.js).
        separate: 줄에 붙은 별도 시공 판정(``order.shipment_separate``)으로 묶는가 — 출고 화면만 켠다. 끄면 지금과 같다.
        separate_installers: 출고 설정 '별도 시공' 상자(``normalize_separate_installers`` 결과 ``[{name, kind}]``).
            ``separate=True`` 일 때만 본다 — 이름판 자료 맨 끝에 설정 차례로 싣고 ``sep``(종류 열쇠)를 붙인다
            (tablet-ship-assign-sep.js 가 '별도 시공' 묶음으로 그린다). 그날 줄이 없는 이름도 0건으로 싣는다.

    Returns:
        {'groups': [{'key', 'unassigned', 'color_index', 'rows': [
                        {'order', 'no', 'is_as', 'as_visit_too', 'units', 'workers': [{'name', 'color_index'}]}]}],
        (``separate=True`` 면 줄마다 ``'item_lines'``(품목 줄 자료 — ``item_lines.build_item_lines``, AS 줄 None) · ``'marks'`` 가 더 붙는다)
         'people': [{'name', 'count', 'units', 'capacity', 'over', 'off',
                     'color_index', 'in_settings', 'as_tech', 'sep'}],
         'total': 줄 수, 'unassigned': 시공자 없는 줄 수, 'unassigned_orders': '시공자 없음' 주문 수(§2.3-4),
         'unassigned_elsewhere': [{'name', 'count', 'separate'}],
         'load_summary': {'homes', 'items', 'one', 'two', 'both'}(그날 상차지 요약 — ``day_load.day_summary``)}. 별도 시공 묶음(맨 끝)에만 ``'separate': True`` ·
        ``'units'``(묶음 자수 합)가 붙는다. ``as_tech`` · ``sep`` 은 해당하는 사람에게만 싣는다. ``separate=True`` 면
        AS 전용 묶음 밖 묶음마다 ``'elsewhere'``("k건은 ○○ 묶음에" 자료)가 붙는다.
    """
    # 설정 시공자(정규화 이름 중복 제거, 설정 순서)
    settings_by_norm: dict[str, dict] = {}
    for w in worker_settings or []:
        name = str((w or {}).get('name') or '').strip()
        norm = _normalize_worker_name(name)
        if norm and norm not in settings_by_norm:
            settings_by_norm[norm] = {**w, 'name': name}
    settings_order = list(settings_by_norm)

    # 줄 준비 + 첫 시공자로 묶기
    display_name: dict[str, str] = {}
    prepared: list[dict] = []
    keyed: list[tuple[dict, str]] = []
    buckets: dict[str, list[dict]] = {}
    for order in rows or []:
        entry, key_norm = _prepare_entry(order, separate)
        for n in entry['names']:
            display_name.setdefault(_normalize_worker_name(n), n)
        prepared.append(entry)
        keyed.append((entry, key_norm))
        buckets.setdefault(key_norm, []).append(entry)

    extra_norms = sorted(n for n in display_name if n not in settings_by_norm)
    # 화면 순서: 시공자 없는 시공 줄 → 시공자 묶음(묶음 안 일반 → AS) → 시공자 없는 AS 줄 → 별도 시공(맨 끝)
    ordered: list[tuple[str, list[dict]]] = []
    unassigned = buckets.get('', [])
    unassigned_normal = [e for e in unassigned if not e['is_as']]
    unassigned_as = [e for e in unassigned if e['is_as']]
    if unassigned_normal:
        ordered.append(('', unassigned_normal))
    for key_norm in settings_order + extra_norms:
        if key_norm in buckets:
            bucket = buckets[key_norm]
            ordered.append((key_norm, [e for e in bucket if not e['is_as']] + [e for e in bucket if e['is_as']]))
    if unassigned_as:
        ordered.append(('', unassigned_as))
    if SEPARATE_GROUP_KEY in buckets:
        ordered.append((SEPARATE_GROUP_KEY, buckets[SEPARATE_GROUP_KEY]))

    # 사람 색 번호
    color_by_norm: dict[str, int] = {}

    def _assign(norm: str) -> None:
        if norm and norm != SEPARATE_GROUP_KEY and norm not in color_by_norm:
            color_by_norm[norm] = _color_for(len(color_by_norm))

    for key_norm, _ in ordered:
        _assign(key_norm)
    for _, entries in ordered:
        for e in entries:
            for n in e['names']:
                _assign(_normalize_worker_name(n))
    for norm in settings_order:
        _assign(norm)
    # AS 기사(설정) — 시공자 설정 · 그날 줄에 없는 이름만 뒤에 붙인다. 같은 이름이 시공자 설정에도 있으면 시공자다.
    tech_name: dict[str, str] = {}
    for raw_name in as_technicians or []:
        text = str(raw_name or '').strip()
        norm = _normalize_worker_name(text)
        if norm and norm not in tech_name:
            tech_name[norm] = text
            display_name.setdefault(norm, text)
            _assign(norm)
    tech_only = [n for n in tech_name if n not in settings_by_norm and n not in extra_norms]
    # 별도 시공 상자(출고 화면만) — 이름판 맨 끝 '별도 시공' 묶음. 그날 줄이 없는 이름도 색 번호를 받아 0건으로 싣는다.
    sep_people = _separate_people(separate_installers) if separate else {}
    for norm, (name, _kind) in sep_people.items():
        display_name.setdefault(norm, name)
        _assign(norm)

    # 묶음 · 줄 · 사람별 합
    count_by_norm: dict[str, int] = {}
    units_by_norm: dict[str, float] = {}
    groups: list[dict] = []
    elsewhere = _elsewhere(keyed, ordered, display_name)
    no = 0
    for key_norm, entries in ordered:
        out_rows = []
        for e in entries:
            no += 1
            # 사람별 자수 = 품목 몫의 합(D25 · 답 2 — 별도 이름은 건수만). 별도 판정을 끄면 줄 자수 ÷ 이름 수(지금 그대로).
            for n in e['names']:
                norm = _normalize_worker_name(n)
                count_by_norm[norm] = count_by_norm.get(norm, 0) + 1
                units_by_norm[norm] = units_by_norm.get(norm, 0.0) + e['shares'].get(norm, 0.0)
            out_rows.append({
                'order': e['order'],
                'no': no,
                'is_as': e['is_as'],
                'as_visit_too': e['as_visit_too'],
                'units': e['units'],
                'workers': [
                    {'name': n, 'color_index': color_by_norm[_normalize_worker_name(n)]}
                    for n in e['names']
                ],
            })
            if separate:
                # 품목 줄 자료(제품별 시공자 §8.1 · §8.3 — AS 줄은 지금처럼 한 칸, §2.3-9). 품목마다 사람이 갈린 줄과 시공자 칸에
                # 별도 표시가 붙는 줄은 태블릿 표의 사람 색 덩어리를 이웃과 잇지 않는다(PC 카드와 같은 규칙).
                items = None if e['is_as'] else build_item_lines(
                    e['order'], e['view'], lambda n: color_by_norm.get(_normalize_worker_name(n)),
                    lambda n: (sep_people.get(_normalize_worker_name(n)) or ('', ''))[1])
                out_rows[-1]['item_lines'] = items
                out_rows[-1]['marks'] = _has_marks(e['order']) or bool(items and items['split'])
        if key_norm == SEPARATE_GROUP_KEY:
            # 맨 끝 '별도 시공' 묶음 — 건수 · 잔여 · '배정 필요' 없이 합계 자수만(설계서 §8.1).
            groups.append({'key': '', 'unassigned': False, 'as_unassigned': False, 'color_index': None,
                           'separate': True, 'units': round(sum(e['units'] for e in entries), 4), 'rows': out_rows})
            continue
        groups.append({
            'key': display_name.get(key_norm, '') if key_norm else '',
            'unassigned': not key_norm,
            # 시공자 없는 AS 줄만 모은 맨 아래 묶음.
            'as_unassigned': not key_norm and bool(entries) and all(e['is_as'] for e in entries),
            'color_index': color_by_norm.get(key_norm) if key_norm else None,
            'rows': out_rows,
        })
        if separate and not groups[-1]['as_unassigned']:
            # "1건은 ○○ 묶음에"(답 5 · §8.7) — 다음 단계 묶음 머리 · 틈 줄 글이 읽는다.
            groups[-1]['elsewhere'] = elsewhere.get(key_norm, [])

    people: list[dict] = []
    people_norms = _people_order(settings_order + extra_norms, tech_only, sep_people, settings_by_norm, display_name)
    for norm in people_norms:
        setting = settings_by_norm.get(norm)
        units = round(units_by_norm.get(norm, 0.0), 4)
        capacity = None
        off = False
        if setting is not None:
            cap_raw = setting.get('capacity')
            capacity = float(cap_raw) if cap_raw is not None else None
            off = bool(target_date) and target_date in (setting.get('off_dates') or [])
        people.append({
            'name': setting['name'] if setting is not None else display_name[norm],
            'count': count_by_norm.get(norm, 0),
            'units': units,
            'capacity': capacity,
            'over': capacity is not None and units > capacity,
            'off': off,
            'color_index': color_by_norm[norm],
            'in_settings': setting is not None,
        })
        # AS 기사 표식은 해당하는 사람에게만 싣는다(화면 조각에 사람 수만큼 실리는 자료라 false 는 싣지 않는다).
        if setting is None and norm in tech_name:
            people[-1]['as_tech'] = True
        if norm in sep_people:
            people[-1]['sep'] = sep_people[norm][1]

    unassigned = len(buckets.get('', []))
    return {
        'groups': groups,
        'people': people,
        'total': len(prepared),
        'unassigned': unassigned,
        # '시공자 없음' 주문 수(§2.3-4 · §8.7) = 이름 없는 줄(지금 값) + 이름이 든 묶음에 섰지만 빈 품목이 있는 시공 줄(주문마다 한 번).
        # 위 줄 알약이 ``unassigned`` 대신 읽는다(틈 줄 · 태블릿 묶음 글은 묶음 줄 수 + ``unassigned_elsewhere``).
        'unassigned_orders': unassigned + sum(1 for e, key in keyed if e['empty_items'] and key not in ('', SEPARATE_GROUP_KEY)),
        'unassigned_elsewhere': elsewhere.get('', []) if separate else [],
        # 그날 상차지 요약(제품별 상차지) — ``{homes, items, one, two, both}``. AS 줄 · 제품 없는 줄은 세지 않는다.
        'load_summary': day_summary([e['order'] for e in prepared]),
    }


def pc_card_rows(sheet: dict | None) -> list:
    """PC 출고 표가 그릴 줄을 하루치 출고표 순서로 펴고, 줄마다 카드 정보를 붙인다(추가 쿼리 없음).

    PC 표(dashboard_main.html)는 태블릿 하루치 출고표와 같은 묶음 순서 · 번호 · 사람 색을 쓴다
    (설계서 2026-11-23-pc-shipment-card-table §4.1). 묶음(시공자) 하나가 카드 하나다.

    Args:
        sheet: build_tablet_day_sheet 결과. None · 빈 값이면 빈 목록.

    Returns:
        Order 목록(묶음 순서). 각 Order 에 ``pc_card`` dict 가 붙는다:
        {'no', 'first', 'last', 'miss', 'as_miss', 'count', 'workers', 'units', 'is_as', 'item_lines', 'elsewhere',
        'blob_top', 'blob_bottom'}. ``item_lines`` = 품목 줄 자료(``item_lines.build_item_lines`` — 출고 화면만, AS 줄 None),
        ``elsewhere`` = 시공 줄 미배정 묶음의 "k건은 ○○ 묶음에" 자료(그 밖 None).
        blob_top · blob_bottom = 같은 카드에서 시공자 구성이 같은 이웃 줄과 사람 색 덩어리를 잇는지.
        별도 시공 묶음 줄에는 ``'sep': True`` · ``'sep_units'``(묶음 자수 합)가 더 붙는다. 시공자 칸에 별도 표시
        (종류 배지 · 상차 표 · '품목 나누기 필요' · '설정에 없는 이름')가 있는 줄 · 품목 줄로 나뉘는 줄은 이웃과 덩어리를 잇지 않는다.
    """
    out: list = []
    for group in (sheet or {}).get('groups') or []:
        rows = group.get('rows') or []
        # 별도 표시가 붙는 줄 · 품목 줄로 나뉘는 줄(품목 둘 이상 — 제품별 시공자 §8.1)은 이웃과 덩어리를 잇지 않는다.
        sigs = ['|'.join(w['name'] for w in row['workers']) + ('#' if _has_marks(row['order']) or _multi(row) else '')
                for row in rows]
        last = len(rows) - 1
        for i, row in enumerate(rows):
            order = row['order']
            order.pc_card = {
                'no': row['no'],
                'first': i == 0,
                'last': i == last,
                'miss': bool(group.get('unassigned')),
                'as_miss': bool(group.get('as_unassigned')),
                'count': len(rows),
                'workers': row['workers'],
                'units': row['units'],
                'is_as': row['is_as'],
                'item_lines': row.get('item_lines'),
                # '시공자 없음' 틈 줄 "· 1건은 ○○ 묶음에"(제품별 시공자 §8.7) — 시공 줄 미배정 묶음에만.
                'elsewhere': group.get('elsewhere') if group.get('unassigned') and not group.get('as_unassigned') else None,
                'blob_top': i == 0 or sigs[i - 1] != sigs[i] or sigs[i].endswith('#'),
                'blob_bottom': i == last or sigs[i + 1] != sigs[i] or sigs[i].endswith('#'),
            }
            if group.get('separate'):
                order.pc_card['sep'] = True
                order.pc_card['sep_units'] = group.get('units') or 0.0
            out.append(order)
    return out


def _multi(row: dict) -> bool:
    """PC 표에서 품목 줄로 나뉘는 줄인가(그날 품목이 둘 이상인 시공 줄 — 제품별 시공자 §8.1)."""
    items = row.get('item_lines')
    return bool(items and len(items['lines']) > 1)


def _has_marks(order: Any) -> bool:
    """시공자 칸에 별도 표시가 붙는 줄인가(줄에 붙은 판정 기준 — 안 붙은 줄은 False)."""
    view = getattr(order, SEPARATE_ATTR, None)
    if view is None:
        return False
    return bool(view.kinds or view.load_mark or view.needs_item_marks or view.unknown_names)
