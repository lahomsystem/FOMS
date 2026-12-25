"""생산 첫 화면 탭들의 줄과 받은함 카드를 영어 사본으로 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.change_more import change_line
from foms.areas.production_base.service.item_cancel_tag import line_alerts
from foms.areas.production_base.service.lang import EN, t
from foms.areas.production_base.service.lang_reply import localize_block
from foms.areas.production_base.service.lang_row import localize_row, stage_words
from foms.services.datetime_kst import get_today_kst

#: 영어 사본에 다는 '누가 · 언제' 칸(``production_home_attach_change_by`` 가 만든다).
CHANGE_BY_EN = 'change_by_en'


def localize_tab_row(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """탭 줄 하나의 영어 사본. 날짜 탭 줄 글에 더해 바뀐 줄 · 단계 큰 글 · 막힌 까닭까지 바꾼다."""
    copy = localize_row(dict(row), today)
    if copy.get('has_changes'):
        shown = line_alerts(copy, copy.get('home_alerts') or [])
        copy['change_line'] = change_line(shown, copy.get(CHANGE_BY_EN) or '', EN)
    copy['stage_text'] = stage_words(copy.get('stage_none') or copy.get('home_stage') or '')
    copy['home_stage_sub'] = t(copy.get('home_stage_sub') or '', EN)
    for field in ('revise_block', 'step_block'):
        if copy.get(field):
            copy[field] = localize_block(copy[field], EN)
    return copy


def localize_rows(rows: list[dict[str, Any]], today: datetime.date) -> list[dict[str, Any]]:
    """줄 목록을 차례 그대로 영어 사본 목록으로."""
    return [localize_tab_row(r, today) for r in rows]


def localize_step_queues(queues: dict[str, Any], today: datetime.date) -> None:
    """'남은 공정' 줄과 '곧 올 것' 줄을 영어 사본으로 바꾸고 ``queues['lang']`` 을 단다. 같은 주문은 사본 하나를 함께 쓴다.

    뒤에 만드는 [끝] 자리의 막힌 까닭과 옆 판이 ``queues['lang']`` 을 보고 영어로 나온다.
    """
    copies: dict[int, dict[str, Any]] = {}

    def _copy(row: dict[str, Any]) -> dict[str, Any]:
        if row['id'] not in copies:
            copies[row['id']] = localize_tab_row(row, today)
        return copies[row['id']]

    prev = None
    for q in queues.get('queues') or []:
        q['rows'] = [_copy(r) for r in q.get('rows') or []]
        q['incoming'] = [_copy(r) for r in q.get('incoming') or []]
        q['incoming_label'] = t('제작 대기', EN) if prev is None else t('{part} 중', EN, part=t(prev['label'], EN))
        prev = q
    queues['lang'] = EN


def localize_changes_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """'바뀐 것' 탭이 그릴 행만 영어 사본으로. 단계 글(``stage_none``)도 함께 바꾼다."""
    today = get_today_kst()
    out = []
    for row in rows:
        if row.get('home_alerts') or row.get('home_done'):
            row = localize_tab_row(row, today)
            row['stage_none'] = row['stage_text']
        out.append(row)
    return out


def localize_inbox(inbox: list[dict[str, Any]]) -> None:
    """취소된 주문의 받은함 카드 글을 제자리에서 영어로 바꾼다."""
    for item in inbox:
        if item.get('kind') != 'cancelled':
            continue
        day = str(item.get('day_label') or '')
        # 화면 글만 바꾼다. 주문 단계를 쓰는 것이 아니다
        item.update(stage=t('주문 취소', EN), day_label=t('{md} 취소', EN, md=day[3:]) if day.startswith('취소 ') else t('취소됨', EN))
