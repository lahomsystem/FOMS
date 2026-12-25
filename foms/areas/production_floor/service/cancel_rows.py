"""날짜 탭의 '취소' 묶음. 생산으로 넘어온 뒤 취소된 주문을 원래 출고일 장 맨 아래에 흐린 줄로 둔다.

취소 줄은 만들 것 · 출고 · 상차 숫자에 세지 않고, 링크와 공정 단추도 없다. DB 는 읽지 않는다.
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.areas.production_base.service.home_day import production_home_day
from foms.areas.production_base.service.lang import KO, t
from foms.areas.production_base.service.pc_view import pc_due
from foms.areas.production_base.service.production_dashboard_display import (
    _production_first_item,
    _production_product_label,
)
from foms.areas.production_base.service.production_home_read_model import (
    production_home_steps,
)
from foms.areas.production_base.service.ship_dates import row_due, ship_fields
from foms.areas.production_floor.service.ship_row import (
    customer_label,
    dict_in,
    put_ship_day,
)
from foms.core.clock import parse_datetime_utc

#: 취소 줄 행의 ``home_view`` — 만들 것 · 기다림 · 제작 완료 · 알림 줄 어디에도 안 든다.
CANCEL_VIEW = 'cancel'

#: 띠 숫자 아래 작은 글 · 장 머리 · 묶음 머리 낱말.
CANCEL_WORD = '취소'
_KST = datetime.timezone(datetime.timedelta(hours=9))
_MADE_STAGES = ('시공', 'CONSTRUCTION')  # 제작 완료(시공 기다림)
_MAKING_STAGES = ('생산', 'PRODUCTION')


def made_to(stage: Any, sd: dict[str, Any], lang: str = KO) -> str:
    """취소할 때 어디까지 만들었나. 시공 단계면 '제작 완료', 생산 단계면 앞에서부터 끝난 공정까지 '엣지까지 함'.

    하나도 안 끝났거나 컨펌 단계면 빈 글이다. 공정 칸은 그 공정의 모든 장이 끝나야 켜진다.
    """
    if stage in _MADE_STAGES:
        return t('제작 완료', lang)
    if stage not in _MAKING_STAGES:
        return ''
    done = ''
    for step in production_home_steps(sd, mark_now=False):
        if not step['done']:
            break
        done = step['label']
    return t('{part}까지 함', lang, part=t(done, lang)) if done else ''


def _cancel_md(stamp: Any) -> str:
    """지운 때(``Order.deleted_at``, UTC 글) → 한국 시각 'M/D'. 못 읽으면 빈 글."""
    at = parse_datetime_utc(stamp)
    if at is None:
        return ''
    local = at.astimezone(_KST)
    return f"{local.month}/{local.day}"


def cancel_row(order: Any, today: datetime.date, *, pc: bool = False, lang: str = KO) -> dict[str, Any]:
    """취소된 주문 하나 → 날짜 장 '취소' 줄. 첫 화면 줄과 칸 이름이 같아 시공일 표 · 상차 표 매크로를 그대로 쓴다.

    ``lang`` 은 우리가 정한 글('품목 없음' · '12/1 취소' · '엣지까지 함')에만 쓰고, 이름과 품목은 적힌 그대로 둔다.
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    row: dict[str, Any] = {
        'id': order.id, 'structured_data': sd, 'home_view': CANCEL_VIEW,
        'customer_name': customer_label(order, dict_in(sd, 'parties')),
        'v3_product_label': _production_product_label(_production_first_item(sd)[1]) or t('품목 없음', lang),
        'construction_date': getattr(order, 'erp_construction_date', None),
    }
    put_ship_day(row, order, ship_fields(order, today), today)
    md, made = _cancel_md(getattr(order, 'deleted_at', None)), made_to(getattr(order, 'erp_stage_code', None), sd, lang)
    # 둘째 줄 조각('11/30 취소' · '엣지까지 함'). 조각 안에서는 줄을 바꾸지 않아 좁은 PC 칸에서 '함' 한 글자만 떨어지지 않는다
    row['cancel_bits'] = [part for part in (t('{md} 취소', lang, md=md) if md else t(CANCEL_WORD, lang), made) if part]
    row['cancel_at'] = getattr(order, 'deleted_at', None) or ''
    if pc:
        row['pc_due'] = pc_due(row, today)  # PC ① 시공일 칸(다른 줄과 같은 칸 · 늦음 없음)
    return row


def cancel_rows(orders: Iterable[Any], today: datetime.date, *, pc: bool = False, lang: str = KO) -> list[dict[str, Any]]:
    """취소된 주문들 → 줄 행(최근에 취소한 것부터 — 같으면 주문 번호 순)."""
    ordered = sorted(orders, key=lambda o: int(o.id))
    rows = [cancel_row(order, today, pc=pc, lang=lang) for order in ordered]
    return sorted(rows, key=lambda r: str(r['cancel_at']), reverse=True)


def cancel_on_day(row: dict[str, Any], day: datetime.date | None, today: datetime.date) -> dict[str, Any]:
    """그 장에 설 취소 줄. 시공일이 여럿이라 장의 날이 줄의 날과 다르면, 시공일 표와 PC 칸을 그 장의 날로 다시 센 얕은 사본을 준다."""
    if day is None or day == row_due(row):
        return row
    head = production_home_day(day, today)
    copy = {**row, 'ship_due': day, 'build_day': day, 'day_label': head['label'], 'day_sub': head['sub'],
            'day_is_today': head['is_today']}
    if 'pc_due' in row:
        copy['pc_due'] = pc_due(copy, today)
    return copy


def attach_cancel(pane: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    """장 맨 아래에 취소 줄을 달고, 띠 숫자 아래에 작은 글 '취소 N' 을 붙인다. 줄이 없으면 빈 목록만 단다."""
    pane['cancel_rows'] = rows
    if rows:
        pane['tags'] = [*pane['tags'], {'w': CANCEL_WORD, 'n': len(rows), 'k': CANCEL_VIEW}]
