"""하루치 출고표(시공자별 묶음)를 만든다."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import chain
from typing import Any

from foms.areas.ship_assign.service.load_view import day_summary
from foms.areas.ship_assign.service.order_days import (
    _normalize_worker_name,
    visible_spec_units,
)
from foms.areas.ship_assign.service.separate_install import row_names_sd
from foms.areas.ship_board.service.item_lines import build_item_lines
from foms.services.orders.schedule_row_kind import (
    row_as_keeps_units,
    row_as_visit_too,
    row_is_as,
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
    """이름판 차례: 우리 시공자는 가나다순 · '외주'는 그 끝 → AS 기사 → 별도 시공.

    표 묶음 차례는 설정 차례 그대로이고 이 차례는 이름판(people)에만 쓴다. 정렬은 파이썬 문자열 비교라 한글 음절이 곧 가나다순이다.
    """
    def _key(norm):
        name = settings_by_norm[norm]['name'] if norm in settings_by_norm else display_name.get(norm, norm)
        return (1 if name.strip() == _OUTSOURCE_NAME else 0, name)

    crew = sorted((n for n in crew_norms if n not in sep_people), key=_key)
    techs = [n for n in tech_only if n not in sep_people]
    return crew + techs + list(sep_people)


@dataclass(frozen=True)
class _DayPeople:
    """하루치 출고표에 나오는 사람들. 열쇠는 모두 정규화 이름이다.

    Attributes:
        settings: 출고 설정의 시공자(설정 차례).
        crew: 설정 시공자 다음에 설정에 없는 이름(이름 차례) — 묶음 차례다.
        names: 화면에 적을 글자 그대로의 이름.
        technicians: 출고 설정의 AS 기사.
        separate: 별도 시공 상자의 ``(이름, 종류 열쇠)``.
        colors: 사람 색 번호.
    """

    settings: dict[str, dict]
    crew: list[str]
    names: dict[str, str]
    technicians: dict[str, str]
    separate: dict[str, tuple[str, str]]
    colors: dict[str, int]

    def color_of(self, name: str) -> int | None:
        """이름의 색 번호. 모르는 이름이면 None."""
        return self.colors.get(_normalize_worker_name(name))

    def separate_kind_of(self, name: str) -> str:
        """별도 시공 종류 열쇠. 별도 시공이 아니면 빈 글자."""
        return self.separate.get(_normalize_worker_name(name), ('', ''))[1]


def build_tablet_day_sheet(
    rows: list, worker_settings: list, target_date: str | None, as_technicians: list | None = None,
    separate: bool = False, separate_installers: list | None = None,
) -> dict:
    """하루치 출고표의 시공자 묶음 · 사람별 집계를 만든다(추가 쿼리 없음).

    Args:
        rows: 그날(또는 기간) 출고 줄 Order 리스트. 들어온 순서를 묶음 안 순서로 쓴다.
        worker_settings: normalize_erp_shipment_workers 결과([{name, capacity, off_dates}]).
        target_date: 'YYYY-MM-DD'. None 이면(기간 보기) 쉬는 날 판정을 하지 않는다.
        as_technicians: 출고 설정의 AS 기사 이름 목록. 이름판 자료에 ``as_tech`` 표식으로 싣는다.
        separate: 줄에 붙은 별도 시공 판정(``order.shipment_separate``)으로 묶는가 — 출고 화면만 켠다.
        separate_installers: 출고 설정 '별도 시공' 상자(``[{name, kind}]``). ``separate=True`` 일 때만 본다.

    Returns:
        ``groups``(:func:`_sheet_groups`) · ``people``(:func:`_people_board`) · ``total``(줄 수) ·
        ``unassigned``(시공자 없는 줄 수) · ``unassigned_orders``('시공자 없음' 주문 수) ·
        ``unassigned_elsewhere``(:func:`_elsewhere`) · ``load_summary``(그날 상차지 요약 ``{homes, items, one, two, both}``).
    """
    keyed = [_prepare_entry(order, separate) for order in rows or []]
    settings = _settings_people(worker_settings)
    names = _first_spellings(name for entry, _key in keyed for name in entry['names'])
    crew = list(settings) + sorted(norm for norm in names if norm not in settings)
    ordered = _ordered_groups(keyed, crew)
    technicians = _setting_technicians(as_technicians)
    sep_people = _separate_people(separate_installers) if separate else {}
    names = {**{norm: name for norm, (name, _kind) in sep_people.items()}, **technicians, **names}
    people = _DayPeople(settings, crew, names, technicians, sep_people,
                        _assign_colors(ordered, chain(settings, technicians, sep_people)))
    elsewhere = _elsewhere(keyed, ordered, names) if separate else {}
    unassigned = sum(1 for _entry, key in keyed if not key)
    return {
        'groups': _sheet_groups(ordered, people, elsewhere, separate),
        'people': _people_board(ordered, people, target_date),
        'total': len(keyed),
        'unassigned': unassigned,
        # 이름 없는 줄 + 이름이 든 묶음에 섰지만 빈 품목이 있는 시공 줄(주문마다 한 번). 위 줄 알약이 ``unassigned`` 대신
        # 읽는다(틈 줄 · 태블릿 묶음 글은 묶음 줄 수 + ``unassigned_elsewhere``).
        'unassigned_orders': unassigned + sum(
            1 for entry, key in keyed if entry['empty_items'] and key not in ('', SEPARATE_GROUP_KEY)),
        'unassigned_elsewhere': elsewhere.get('', []),
        'load_summary': day_summary([entry['order'] for entry, _key in keyed]),
    }


def _settings_people(worker_settings: list | None) -> dict[str, dict]:
    """설정 시공자를 정규화 이름으로 찾게 한다(설정 차례, 같은 이름은 처음 것만)."""
    out: dict[str, dict] = {}
    for worker in worker_settings or []:
        name = str((worker or {}).get('name') or '').strip()
        norm = _normalize_worker_name(name)
        if norm and norm not in out:
            out[norm] = {**worker, 'name': name}
    return out


def _first_spellings(names: Iterable[str]) -> dict[str, str]:
    """``{정규화 이름: 처음 나온 글자 그대로의 이름}``."""
    out: dict[str, str] = {}
    for name in names:
        out.setdefault(_normalize_worker_name(name), name)
    return out


def _setting_technicians(as_technicians: list | None) -> dict[str, str]:
    """설정 AS 기사 ``{정규화 이름: 이름}``(설정 차례). 빈 이름은 버린다."""
    names = _first_spellings(str(raw or '').strip() for raw in as_technicians or [])
    return {norm: name for norm, name in names.items() if norm}


def _ordered_groups(keyed: list[tuple[dict, str]], crew: list[str]) -> list[tuple[str, list[dict]]]:
    """줄을 묶음 열쇠로 모아 화면 차례로 세운다.

    차례: 시공자 없는 시공 줄 → 시공자 묶음(묶음 안은 일반 줄 → AS 줄) → 시공자 없는 AS 줄 → 별도 시공.
    """
    buckets: dict[str, list[dict]] = {}
    for entry, key in keyed:
        buckets.setdefault(key, []).append(entry)
    normal = {key: [e for e in entries if not e['is_as']] for key, entries in buckets.items()}
    as_rows = {key: [e for e in entries if e['is_as']] for key, entries in buckets.items()}
    ordered = [
        ('', normal.get('', [])),
        *((key, normal[key] + as_rows[key]) for key in crew if key in buckets),
        ('', as_rows.get('', [])),
        (SEPARATE_GROUP_KEY, buckets.get(SEPARATE_GROUP_KEY, [])),
    ]
    return [(key, entries) for key, entries in ordered if entries]


def _assign_colors(ordered: list[tuple[str, list[dict]]], others: Iterable[str]) -> dict[str, int]:
    """사람마다 색 번호를 준다 — 묶음 주인 → 줄에 나온 사람(화면 차례) → 그날 줄이 없는 사람(``others``)."""
    owners = (key for key, _entries in ordered if key != SEPARATE_GROUP_KEY)
    in_rows = (_normalize_worker_name(name) for _key, entries in ordered for entry in entries for name in entry['names'])
    colors: dict[str, int] = {}
    for norm in chain(owners, in_rows, others):
        if norm and norm not in colors:
            colors[norm] = _color_for(len(colors))
    return colors


def _sheet_groups(ordered: list[tuple[str, list[dict]]], people: _DayPeople,
                  elsewhere: dict[str, list[dict]], separate: bool) -> list[dict]:
    """묶음 자료를 화면 차례로 만든다. 줄 번호는 묶음이 바뀌어도 이어진다.

    Returns:
        ``[{'key', 'unassigned', 'as_unassigned', 'color_index', 'rows'}]``. 맨 끝 별도 시공 묶음에는 ``'separate': True`` 와
        ``'units'``(묶음 자수 합)가 더 붙고, ``separate`` 를 켜면 시공자 없는 AS 묶음 밖의 묶음마다
        ``'elsewhere'``("k건은 ○○ 묶음에" 자료)가 붙는다.
    """
    groups: list[dict] = []
    first_no = 1
    for key, entries in ordered:
        rows = [_sheet_row(entry, no, people, separate) for no, entry in enumerate(entries, first_no)]
        first_no += len(rows)
        if key == SEPARATE_GROUP_KEY:
            # 건수 · 잔여 · '배정 필요' 없이 합계 자수만 보인다.
            groups.append({'key': '', 'unassigned': False, 'as_unassigned': False, 'color_index': None,
                           'separate': True, 'units': round(sum(e['units'] for e in entries), 4), 'rows': rows})
            continue
        group = {
            'key': people.names.get(key, '') if key else '',
            'unassigned': not key,
            'as_unassigned': not key and all(e['is_as'] for e in entries),
            'color_index': people.colors.get(key) if key else None,
            'rows': rows,
        }
        if separate and not group['as_unassigned']:
            group['elsewhere'] = elsewhere.get(key, [])
        groups.append(group)
    return groups


def _sheet_row(entry: dict, no: int, people: _DayPeople, separate: bool) -> dict:
    """줄 하나의 화면 자료.

    Returns:
        ``{'order', 'no', 'is_as', 'as_visit_too', 'units', 'workers': [{'name', 'color_index'}]}``. ``separate`` 를 켜면
        ``'item_lines'``(품목 줄 자료, AS 줄은 한 칸이라 None)와 ``'marks'`` 가 더 붙는다. ``marks`` 가 참인 줄(품목마다 사람이
        갈렸거나 시공자 칸에 별도 표시가 있는 줄)은 태블릿 표의 사람 색 덩어리를 이웃과 잇지 않는다(PC 카드와 같은 규칙).
    """
    row = {
        'order': entry['order'],
        'no': no,
        'is_as': entry['is_as'],
        'as_visit_too': entry['as_visit_too'],
        'units': entry['units'],
        'workers': [{'name': name, 'color_index': people.colors[_normalize_worker_name(name)]} for name in entry['names']],
    }
    if separate:
        items = None if entry['is_as'] else build_item_lines(
            entry['order'], entry['view'], people.color_of, people.separate_kind_of)
        row['item_lines'] = items
        row['marks'] = _has_marks(entry['order']) or bool(items and items['split'])
    return row


def _people_board(ordered: list[tuple[str, list[dict]]], people: _DayPeople, target_date: str | None) -> list[dict]:
    """이름판 자료 — 사람마다 그날 건수와 자수를 더한다(그날 줄이 없는 사람은 0건).

    사람별 자수는 품목 몫의 합이다. AS 줄과 별도 시공 이름은 건수만 센다.
    """
    counts: dict[str, int] = {}
    units: dict[str, float] = {}
    for entry in chain.from_iterable(entries for _key, entries in ordered):
        for name in entry['names']:
            norm = _normalize_worker_name(name)
            counts[norm] = counts.get(norm, 0) + 1
            units[norm] = units.get(norm, 0.0) + entry['shares'].get(norm, 0.0)
    tech_only = [norm for norm in people.technicians if norm not in people.crew]
    shown = _people_order(people.crew, tech_only, people.separate, people.settings, people.names)
    return [_person(norm, counts.get(norm, 0), round(units.get(norm, 0.0), 4), people, target_date) for norm in shown]


def _person(norm: str, count: int, units: float, people: _DayPeople, target_date: str | None) -> dict:
    """이름판의 한 사람. 맡을 수 있는 자수와 쉬는 날은 설정 시공자에게만 있다.

    ``as_tech``(AS 기사)와 ``sep``(별도 시공 종류)은 해당하는 사람에게만 싣는다. 화면 조각에 사람 수만큼 실리는 자료라
    빈 값은 싣지 않는다. 같은 이름이 시공자 설정에도 있으면 AS 기사가 아니라 시공자다.
    """
    setting = people.settings.get(norm)
    raw_capacity = setting.get('capacity') if setting else None
    capacity = float(raw_capacity) if raw_capacity is not None else None
    person = {
        'name': setting['name'] if setting else people.names[norm],
        'count': count,
        'units': units,
        'capacity': capacity,
        'over': capacity is not None and units > capacity,
        'off': bool(setting and target_date) and target_date in (setting.get('off_dates') or []),
        'color_index': people.colors[norm],
        'in_settings': setting is not None,
    }
    if setting is None and norm in people.technicians:
        person['as_tech'] = True
    if norm in people.separate:
        person['sep'] = people.separate[norm][1]
    return person


def pc_card_rows(sheet: dict | None) -> list:
    """PC 출고 표가 그릴 줄을 하루치 출고표 순서로 펴고, 줄마다 카드 정보를 붙인다(추가 쿼리 없음).

    PC 표(dashboard_main.html)는 태블릿 하루치 출고표와 같은 묶음 순서 · 번호 · 사람 색을 쓴다.
    묶음(시공자) 하나가 카드 하나다.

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
