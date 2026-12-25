"""lang_tabs.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.change_more import change_line
from foms.areas.production_base.service.item_cancel_tag import line_alerts
from foms.areas.production_base.service.lang import EN, t
from foms.areas.production_base.service.lang_reply import localize_block
from foms.areas.production_base.service.lang_row import localize_row, stage_words
from foms.services.datetime_kst import get_today_kst

#: 영어 사본에 다시 다는 '누가 · 언제'(찾기 탭 — ``production_home_attach_change_by`` 가 영어로 만든 글).
CHANGE_BY_EN = 'change_by_en'


def localize_tab_row(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """탭 줄 하나의 영어 사본 — 날짜 탭 줄 글(``localize_row``) + 바뀐 줄 한 줄 · 단계 큰 글 · 막힘 글."""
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
    """줄 목록 → 영어 사본 목록(차례 그대로)."""
    return [localize_tab_row(r, today) for r in rows]


def localize_step_queues(queues: dict[str, Any], today: datetime.date) -> None:
    """'남은 공정' 공정 줄 · '곧 올 것' 줄을 영어 사본으로(같은 주문은 같은 사본 하나), '곧 올 것' 머리 글 · 언어 표시(``lang``)를 단다.

    뒤따르는 [끝] 자리 막힘(``home_step_panel.attach_step_blocks`` · ``attach_step_confirm``)과 오른쪽 판은 ``queues['lang']`` 을 보고
    영어로 만든다.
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
    """'바뀐 것' 탭이 장으로 그릴 행(미확인 · 확인한 것)만 영어 사본으로 — 장의 단계 글(``stage_none``)도 영어 단계 글로."""
    today = get_today_kst()
    out = []
    for row in rows:
        if row.get('home_alerts') or row.get('home_done'):
            row = localize_tab_row(row, today)
            row['stage_none'] = row['stage_text']
        out.append(row)
    return out


def localize_inbox(inbox: list[dict[str, Any]]) -> None:
    """받은함 묘비(취소된 주문) 장 글 — 단계 '주문 취소' · 날 '취소 12/3' · '취소됨'(제자리 — 묘비 장은 이 화면만 쓰는 새 dict)."""
    for item in inbox:
        if item.get('kind') != 'cancelled':
            continue
        day = str(item.get('day_label') or '')
        # 화면 장 글만(주문 단계 쓰기 아님 — 묘비 장은 이 화면만 쓰는 새 dict)
        item.update(stage=t('주문 취소', EN), day_label=t('{md} 취소', EN, md=day[3:]) if day.startswith('취소 ') else t('취소됨', EN))
