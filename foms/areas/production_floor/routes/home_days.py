"""생산 첫 화면이 그릴 주문 줄 · 날짜 장 · 부품 표시를 읽는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Optional

from flask import request

from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.factory_home import (
    attach_factory_rows,
    attach_factory_stage,
)
from foms.areas.production_base.service.factory_item_chips import (
    attach_item_factory_chips,
)
from foms.areas.production_base.service.factory_scope import home_factory, scene_on
from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.home_step_panel import parse_step_order
from foms.areas.production_base.service.materials_card import attach_material_cells
from foms.areas.production_base.service.part_access import user_factory
from foms.areas.production_base.service.pc_view import attach_late_rows, attach_pc_rows
from foms.areas.production_base.service.production_change_alerts import (
    production_tombstone_orders,
)
from foms.areas.production_base.service.production_home_read_model import (
    build_production_home,
)
from foms.areas.production_floor.routes.home_ask import DAY_TABS, HomeAsk
from foms.areas.production_floor.routes.home_flow import screen_marks, wide_marks
from foms.areas.production_floor.service.cancel_rows import cancel_rows
from foms.areas.production_floor.service.home_bucket import restripe
from foms.areas.production_floor.service.pre_measure import pre_measure_rows
from foms.areas.production_floor.service.production_home_days import (
    production_home_days,
)
from foms.areas.production_floor.service.revisit_rows import read_revisit_rows


@dataclass
class HomeRows:
    """첫 화면의 주문 줄. ``pre_orders`` 는 실측 단계 주문, ``out_rows`` 는 시작 전 외주 시공 줄이다(둘 다 ``rows`` 밖)."""

    rows: list[dict[str, Any]]
    stats: dict[str, int]
    pre_orders: list[Any]
    out_rows: list[dict[str, Any]]
    pre: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class HomeDays:
    """고른 날까지 정한 결과. 날짜 장을 그리지 않는 탭이면 ``days`` 와 ``pane`` 이 None."""

    today: datetime.date
    scene: dict[str, Any]
    gone: list[Any]
    days: Optional[dict[str, Any]]
    pane: Optional[dict[str, Any]]
    marks: Optional[list[Any]] = None
    wide: bool = False


def read_home_rows(ask: HomeAsk) -> HomeRows:
    """첫 화면의 주문을 한 번 읽는다. 실측 단계 주문과 외주 시공 주문도 같은 쿼리에서 받는다."""
    pre_orders: list[Any] = []
    out_rows: list[dict[str, Any]] = []
    rows, stats = build_production_home(ask.db, ask.user, partner_org=ask.partner_org, pre_orders=pre_orders,
                                        outsource_rows=out_rows)
    return HomeRows(rows, stats, pre_orders, out_rows)


def attach_row_texts(ask: HomeAsk, read: HomeRows, today: datetime.date) -> None:
    """실측 전 줄을 만들고, 줄마다 시공일 · 늦음 글을 단다. 쿼리를 더하지 않는다."""
    read.pre = pre_measure_rows(read.pre_orders, today) if ask.tab in DAY_TABS else []
    if ask.pc_view:
        attach_pc_rows(read.rows + read.pre, today, tag_slot=ask.tab == 'date')
    else:
        attach_late_rows(read.rows + read.pre, today)


def _factory_scene(user, rows: list, pc_view: bool) -> dict:
    """두 공장을 나눠 그릴지 정하고, 나눠 그리면 줄에 공장 칸을 단다. 묶을 공장과 위 줄 공장 글을 돌려준다.

    한 공장 계정의 태블릿 · 폰만 날짜 줄을 공장으로 묶는다. 관리자 · 보기만 하는 직원 · PC 는 두 공장을 합쳐 본다.
    2공장 장이 하나도 없고 보는 공장이 1공장이면 아무것도 달지 않는다.
    """
    group = None if pc_view else home_factory(user)
    viewer = group or user_factory(user)
    if not scene_on((r.get('structured_data') or {} for r in rows), viewer):
        return {'group': None, 'label': None, 'on': False}
    attach_factory_rows(rows, viewer=viewer, group=group)
    if pc_view:
        attach_item_factory_chips(rows)
    return {'group': group, 'label': factory_label(group) if group else None, 'on': True}


def selected_day_pane(days: dict) -> dict:
    """고른 날의 장 하나. 주소에 날이 없으면 자동으로 고른 날이다."""
    return next((p for p in days['panes'] if p['key'] == days['selected']), days['panes'][0])


def _read_days(ask: HomeAsk, read: HomeRows, gone: list[Any], today: datetime.date) -> Optional[dict[str, Any]]:
    """날짜 띠와 장을 만든다. 띠 숫자는 모든 날을 세지만 그리는 장은 고른 날 하나다. 날짜 장이 없는 탭이면 None."""
    if ask.tab not in DAY_TABS:
        return None
    return production_home_days(
        read.rows, today, request.args.get('day'), past_hidden=read.stats['past_hidden'], pre_rows=read.pre,
        out_rows=read.out_rows, cancel_rows=cancel_rows(gone, today, pc=ask.pc_view, lang=ask.lang),
        revisit_rows=read_revisit_rows(ask.db, ask.user, today, partner_org=ask.partner_org, lang=ask.lang),
        focus_order=parse_step_order(request.args.get('order') or request.args.get('focus_order')),
    )


def _attach_marks(ask: HomeAsk, read: HomeRows, home: HomeDays) -> None:
    """부품 표시 줄을 한 번 읽어 이름 · 띠 막대 · 공장 단계 글에 함께 쓴다."""
    home.wide = wide_marks(ask.tab, ask.door, ask.day_view)
    bar = home.days is not None and not ask.day_view and (
        ask.door is not None or (ask.pc_view and ask.tab == 'date'))
    home.marks = screen_marks(ask.db, ask.tab, home.pane, read.rows, ask.pc_view, home.today, wide=home.wide or bar)
    if home.marks is None:
        return
    if bar:
        restripe(home.days, home.marks, home.today)
    if home.scene['group'] is not None and ask.tab == 'date':
        attach_factory_stage(home.pane.get('make_rows') or [], home.marks, home.scene['group'])


def read_home_days(ask: HomeAsk, read: HomeRows, today: datetime.date) -> HomeDays:
    """자재 칸 · 공장 칸 · 취소된 주문 · 날짜 장 · 부품 표시를 차례로 읽는다.

    취소된 주문은 날짜 장의 '취소' 묶음과 '바뀐 것' 탭이 함께 쓴다. 장 하나만 받는 요청은 날짜 탭일 때만 읽는다.
    """
    attach_material_cells(ask.db, read.rows + read.pre, tab=ask.tab, pc_view=ask.pc_view, user=ask.user)
    scene = _factory_scene(ask.user, read.rows, ask.pc_view)
    gone = []
    if not ask.day_view or ask.tab == 'date':
        gone = production_tombstone_orders(ask.db, ask.user, production_home_mine_only(ask.user), ask.partner_org)
    days = _read_days(ask, read, gone, today)
    home = HomeDays(today, scene, gone, days, selected_day_pane(days) if days is not None else None)
    _attach_marks(ask, read, home)
    return home
