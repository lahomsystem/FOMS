"""날짜 탭 줄 놓기 — 주문 · 실측 전 · 알림 · 재시공 · AS · 취소 줄을 저마다 설 장에 놓는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.date_panes import apply_group, group_on
from foms.areas.production_base.service.drawing_arrival import (
    deadline_fields,
    drawing_deadline,
)
from foms.areas.production_base.service.factory_home import regroup_factory_row
from foms.areas.production_base.service.home_day import (
    production_home_day,
    production_home_day_plain,
)
from foms.areas.production_base.service.pc_view import (
    attach_late_rows,
    attach_pc_rows,
    pc_due,
)
from foms.areas.production_base.service.separate_rows import sep_on
from foms.areas.production_base.service.ship_dates import (
    PANE_LATER,
    PANE_PAST,
    PANE_RECENT,
    SHIP_LOAD,
    more_slots,
    pane_key,
    pane_slots,
    row_due,
)
from foms.areas.production_floor.service.cancel_rows import cancel_on_day
from foms.areas.production_floor.service.home_bucket import NOTICE_VIEW

#: 장 열쇠마다 ``(놓은 날, 행)`` 목록.
Placed = dict[str, list[tuple[datetime.date, dict[str, Any]]]]


def _pane_row(row: dict[str, Any], day: datetime.date | None, today: datetime.date) -> dict[str, Any]:
    """그 장에 설 행. 장의 날이 행의 판정 날과 같으면 행 그대로, 다르면 그 장의 날로 다시 센 얕은 사본이다(쿼리 0).

    다른 날에 서는 것은 시공일이 여럿인 주문뿐이라 장의 날이 곧 그 장의 시공일이다. 날짜를 나눈 주문은 날이 같아도
    사본을 만들어 그 날 제품만 싣고, 그 날 완료 표시가 살아 있으면 '제작 완료' 칸으로 간다.
    """
    group = group_on(row, day)
    if group is None and (day is None or day == row_due(row)):
        return row
    copy = dict(row)
    if day is not None and day != row_due(row):
        head = production_home_day(day, today)
        copy.update(ship_due=day, build_day=day, day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'])
        copy['sep'] = sep_on(row, day)  # 별도 시공인지는 날마다 다를 수 있다
        if (row.get('ship_mark') or {}).get('sub'):  # 상차일 기준 표의 시공일 글도 그 장의 날로
            copy['ship_mark'] = {**row['ship_mark'], 'build_md': production_home_day_plain(day, today)}
        if 'dw_state' in row:  # 기다림 행만 마감 칸이 있다(attach_drawing_arrival)
            copy.update(deadline_fields(drawing_deadline(day), today))
        if 'pc_due' in row:  # PC 응답만 PC 칸이 있다(attach_pc_rows)
            attach_pc_rows([copy], today)
        elif 'pc_late' in row:  # 태블릿 · 폰의 늦음 글도 그 장의 날로
            attach_late_rows([copy], today)
    if group is not None:
        apply_group(copy, group)
        regroup_factory_row(copy, group.keys, group.uids)  # 공장 칩과 공장별 도면 수도 그 날 몫만
        if 'pc_due' in row:  # PC 시공일 칸의 '외 n'도 그 날 묶음으로
            attach_pc_rows([copy], today)
    return copy


def _notice_sub(row: dict[str, Any], load: datetime.date, today: datetime.date) -> str:
    """알림 줄 상차 표의 꼬리. 상차일이 지났으면 제작 완료는 '함', 아직이면 '지남'이고 오늘 · 앞날이면 빈 글이다."""
    if load >= today:
        return ''
    return '함' if row.get('home_view') == 'done' else '지남'


def _notice_row(row: dict[str, Any], day: datetime.date, today: datetime.date) -> dict[str, Any]:
    """상차일에 놓인 지방 주문이 시공만 하는 날(``build_only_days``) 장에 설 알림 줄.

    그 날은 시공만 한다는 것과 언제 상차했는지를 알려 주는 줄이라 오른쪽에 상차 표를 단다.
    """
    load = row['ship_days'][0]  # build_only_days 가 있는 행은 상차일 하나에 놓여 있다
    return _notice_base(row, day, today, {'k': SHIP_LOAD, 'md': f"{load.month}/{load.day}", 'sub': _notice_sub(row, load, today)})


def _out_notice_row(row: dict[str, Any], day: datetime.date, today: datetime.date) -> dict[str, Any]:
    """시작 전 외주 시공 주문의 시공일 장에 설 알림 줄. 오른쪽에 상차 표 대신 외주 이름(``notice.who``)을 단다."""
    view = sep_on(row, day) or {}
    return _notice_base(row, day, today, {'k': '', 'md': '', 'sub': '', 'who': view.get('who') or ''})


def _notice_base(row: dict[str, Any], day: datetime.date, today: datetime.date, mark: dict[str, Any]) -> dict[str, Any]:
    """알림 줄 행. 누구 것인지(이름 · 번호 · 품목)와 그 날 시공일 표, 오른쪽 표(``mark``), 종류 배지만 싣는다.

    눌러 들어갈 일이 없는 줄이라 링크 · 공정 · 담당 · 늦음 · 바뀜 칸이 없다. 이미 읽은 행에서 만든다(쿼리 0).
    """
    head = production_home_day(day, today)
    notice: dict[str, Any] = {
        'id': row['id'], 'customer_name': row.get('customer_name'), 'v3_product_label': row.get('v3_product_label') or '품목 없음',
        'home_view': NOTICE_VIEW, 'structured_data': {}, 'ship_days': [day], 'ship_due': day, 'build_day': day, 'ship_mark': None,
        'day_label': head['label'], 'day_sub': head['sub'], 'day_is_today': head['is_today'], 'notice': mark,
        'sep': sep_on(row, day),
    }
    notice['pc_due'] = pc_due(notice, today)  # PC 시공일 칸은 그 날만 적는다
    return notice


def place_revisits(revisit_rows: list[dict[str, Any]], by_key: dict[str, list[dict[str, Any]]],
                   today: datetime.date) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """재시공 · AS 줄을 장 열쇠별 ``{'remake': [...], 'asvisit': [...]}`` 로. 그날 장과 지난 7일 · 그 뒤 장에만 선다.

    그 장에 같은 주문의 같은 날 줄이 이미 있으면 뺀다. 여러 날 장에서 날이 다르면 다른 일이라 남긴다.
    """
    visits: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in revisit_rows:
        day, view = row['build_day'], row['home_view']
        key = pane_key(day, today)
        if key != day.isoformat() and key not in (PANE_RECENT, PANE_LATER):  # 오늘은 '지난 7일' 장에 선다
            continue
        if all(r.get('id') != row['id'] or (r.get('ship_due') or r.get('build_day')) != day for r in by_key.get(key, [])):
            visits.setdefault(key, {'remake': [], 'asvisit': []})[view].append(row)
    return visits


def _place_orders(rows: list[dict[str, Any]], today: datetime.date) -> Placed:
    """주문 줄을 출고일 장에 놓는다. 지난 7일 · 그 뒤 장은 시공하는 날마다 한 줄이다(``again`` 은 도면 카드를 한 번만 세우는 표시)."""
    placed: Placed = {}
    for row in rows:
        for key, day in pane_slots(row, today):
            placed.setdefault(key, []).append((day or datetime.date.min, _pane_row(row, day, today)))
        for key, day, again in more_slots(row, today):
            placed.setdefault(key, []).append((day, {**_pane_row(row, day, today), 'again': again}))
    return placed


def _place_pre(placed: Placed, pre_rows: list[dict[str, Any]], today: datetime.date) -> None:
    """'실측 전' 줄을 그날 장에만 놓는다. 여러 날 장과 출고일 없음 장에는 서지 않는다."""
    for row in pre_rows:
        for key, day in pane_slots(row, today):
            if day is not None and key == day.isoformat():
                placed.setdefault(key, []).append((day, _pane_row(row, day, today)))


def _place_notices(placed: Placed, build_only: list[dict[str, Any]], out_rows: list[dict[str, Any]], today: datetime.date) -> None:
    """'시공만' 알림 줄을 그날 장에만 놓는다. 지방 주문의 시공만 하는 날 다음에 외주 시공 주문의 시공일이 온다."""
    marks = [(row, day, _notice_row) for row in build_only for day in row.get('build_only_days') or ()]
    marks += [(row, day, _out_notice_row) for row in out_rows for day in row.get('ship_days') or ()]
    for row, day, make in marks:
        if pane_key(day, today) == day.isoformat():
            placed.setdefault(day.isoformat(), []).append((day, make(row, day, today)))


def place_rows(rows: list[dict[str, Any]], pre_rows: list[dict[str, Any]], out_rows: list[dict[str, Any]],
               today: datetime.date) -> dict[str, list[dict[str, Any]]]:
    """장 열쇠마다 설 행. 놓은 날 순이고 지난 출고일 장만 최근 것부터다. 같은 날은 주문 → 실측 전 → 알림 줄 순서 그대로다.

    외주 시공 주문의 '실측 전' 줄(``sep_out``)은 기다림 칸 대신 외주 알림 줄로 선다.
    """
    placed = _place_orders(rows, today)
    pre = [row for row in pre_rows if not row.get('sep_out')]
    _place_pre(placed, pre, today)
    _place_notices(placed, [*rows, *pre], [*out_rows, *(r for r in pre_rows if r.get('sep_out'))], today)
    return {key: [row for _day, row in sorted(items, key=lambda item: item[0], reverse=key == PANE_PAST)]
            for key, items in placed.items()}


def place_cancels(cancel_rows: list[dict[str, Any]], today: datetime.date) -> dict[str, list[dict[str, Any]]]:
    """취소 줄을 취소 전에 놓였을 장마다. 들어온 순서(최근 취소 먼저)를 지킨다."""
    gone: dict[str, list[dict[str, Any]]] = {}
    for row in cancel_rows:
        for key, day in pane_slots(row, today):
            gone.setdefault(key, []).append(cancel_on_day(row, day, today))
    return gone
