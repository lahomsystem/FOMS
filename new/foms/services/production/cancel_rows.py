"""생산 첫 화면 날짜 탭 '취소' 묶음 — 생산으로 넘어온 뒤 취소된 주문을 원래 출고일 장 맨 아래에 흐린 줄로(사장님 2026-12-01).

사장님 "생산으로 넘어온 뒤 취소 된 주문은 생산탭에서 취소임을 확인 할 수 있는 UI가 필요 할거같애" — 시안 셋 가운데 "가. 날짜 탭 그날 장에
'취소' 묶음"(원래 출고일 장 맨 아래 흐린 줄 · 왼쪽 날짜 줄 숫자 아래 '취소 1' · 만들 것 · 출고 숫자에는 안 셈 · 취소 14일 뒤 사라짐).

- 누구: '바뀐 것' 탭 묘비와 같은 주문(``production_change_alerts.production_tombstone_orders`` — 14일 안 · 컨펌 · 생산 · 시공 단계에서 지운
  ERP 주문 · 협력사 거르기 · 켜진 프리랜서는 내 주문만). 첫 화면 라우트가 한 번 읽어 '바뀐 것' 숫자와 같이 쓴다. '바뀐 것'의 [확인했어요]
  (사람마다)는 이 묶음을 지우지 않는다 — 날짜 장은 그날 일을 보는 곳이라 14일 동안 누구에게나 같다.
- 어디: 취소 전 날짜 탭에 놓였을 장(``ship_dates.ship_fields`` · ``pane_slots`` 그대로 — 시공일 · 지방 상차일 · 협력사 희망일). 지난 7일 ·
  그 뒤 · 지난 출고일 · 출고일 없음 장도 같은 꼴(``production_home_days`` 가 놓는다).
- 무엇: 시공일 표 · '주문 취소' 표 · 이름(줄 그음) · 번호 · 품목 · 'M/D 취소'(지운 때, 한국 시각) · 취소 때 공정(:func:`made_to`).
- 안 하는 것: 링크 · 공정 단추 · 카드 · 만들 것 · 출고 · 상차 · 막대 · 도면 x/n · 탭 숫자. 순수 함수(쿼리 0).
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.services.datetime_kst import parse_datetime_utc
from foms.services.production.pc_view import pc_due
from foms.services.production.lang import KO, t
from foms.services.production.ship_dates import SHIP_LOAD, loading_day, row_due, ship_fields
from foms.services.production_dashboard_display import _production_first_item, _production_product_label
from foms.services.production_home_read_model import _load_mark, production_home_day, production_home_steps

#: 취소 줄 행의 ``home_view`` — 만들 것 · 기다림 · 제작 완료 · 알림 줄 어디에도 안 든다.
CANCEL_VIEW = 'cancel'
#: 띠 숫자 아래 작은 글 · 장 머리 · 묶음 머리 낱말.
CANCEL_WORD = '취소'
_KST = datetime.timezone(datetime.timedelta(hours=9))
_MADE_STAGES = ('시공', 'CONSTRUCTION')  # 제작 완료(시공 기다림)
_MAKING_STAGES = ('생산', 'PRODUCTION')


def made_to(stage: Any, sd: dict[str, Any], lang: str = KO) -> str:
    """취소 때 어디까지 만들었나 — 시공 단계 = '제작 완료', 생산 단계 = 주문 칸 공정 4칸(``production.steps`` — 날짜 줄 네모와 같은 값)을
    앞에서부터 끝난 데까지 '엣지까지 함'. 하나도 안 끝났거나 컨펌 단계면 빈 글(안 적는다 — 장 몇 장을 잘랐는지는 표시 줄을 더 읽어야 해
    뺐다). 공정 칸은 그 공정의 모든 장이 끝나야 켜진다(``part_steps_sync``)."""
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
    """지운 때(``Order.deleted_at`` — UTC 고정폭 글) → 한국 시각 'M/D'. 못 읽으면 빈 글."""
    at = parse_datetime_utc(stamp)
    if at is None:
        return ''
    local = at.astimezone(_KST)
    return f"{local.month}/{local.day}"


def cancel_row(order: Any, today: datetime.date, *, pc: bool = False, lang: str = KO) -> dict[str, Any]:
    """취소된 주문 하나 → 날짜 장 '취소' 줄 행(칸 이름은 첫 화면 행과 같다 — 시공일 표 · 상차 표 매크로를 그대로 쓴다).
    lang = 우리가 정한 글('품목 없음' · '12/1 취소' · '엣지까지 함')의 언어 — 이름 · 품목은 적힌 그대로(설계서 2026-12-03 §2-2)."""
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    parties = sd.get('parties') if isinstance(sd.get('parties'), dict) else {}
    customer = parties.get('customer') if isinstance(parties.get('customer'), dict) else {}
    row: dict[str, Any] = {
        'id': order.id, 'structured_data': sd, 'home_view': CANCEL_VIEW,
        'customer_name': str(customer.get('name') or getattr(order, 'customer_name', '') or '').strip() or '-',
        'v3_product_label': _production_product_label(_production_first_item(sd)[1]) or t('품목 없음', lang),
        'construction_date': getattr(order, 'erp_construction_date', None),
    }
    row.update(ship_fields(order, today))
    load = loading_day(getattr(order, 'shipping_scheduled_date', None)) if (row['ship_mark'] or {}).get('k') == SHIP_LOAD else None
    if load is not None:  # 지방 상차 표 — 생산 행과 같은 글(남은 날은 상차일로)
        row['ship_mark'] = _load_mark(row['ship_mark'], load, row['build_day'], today)
    head = production_home_day(row['build_day'], today)
    row.update(day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'])
    md, made = _cancel_md(getattr(order, 'deleted_at', None)), made_to(getattr(order, 'erp_stage_code', None), sd, lang)
    # 둘째 줄 조각 '11/30 취소' · '엣지까지 함' — 조각 안은 안 꺾는다(PC 7rem 칸에서 '함' 한 글자만 다음 줄로 갔다, UI 평가 D7 과 같은 수)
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
    """그 장에 설 취소 줄 — 장의 날이 행의 판정 날과 같으면 그대로, 다르면(시공일이 여럿인 주문의 둘째 장부터) 그 장의 날로 다시 센 얕은
    사본(시공일 표 · PC 칸만, 생산 행의 ``production_home_days._pane_row`` 와 같은 뜻 — 늦음 · 마감은 취소 줄에 없다)."""
    if day is None or day == row_due(row):
        return row
    head = production_home_day(day, today)
    copy = {**row, 'ship_due': day, 'build_day': day, 'day_label': head['label'], 'day_sub': head['sub'],
            'day_is_today': head['is_today']}
    if 'pc_due' in row:
        copy['pc_due'] = pc_due(copy, today)
    return copy


def attach_cancel(pane: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    """장에 취소 줄을 단다 — ``cancel_rows``(맨 아래 묶음) + 띠 숫자 아래 작은 글 '취소 N'(빨강, 줄 · 숫자 밖). 줄이 없는 장은 칸만 빈
    목록(띠 · 장 글자 그대로)."""
    pane['cancel_rows'] = rows
    if rows:
        pane['tags'] = [*pane['tags'], {'w': CANCEL_WORD, 'n': len(rows), 'k': CANCEL_VIEW}]


__all__ = ['CANCEL_VIEW', 'CANCEL_WORD', 'attach_cancel', 'cancel_on_day', 'cancel_row', 'cancel_rows', 'made_to']
