"""영어 보기 줄 사본 한 줄 — 날 글 · 상차 표 · 늦음 줄 · 품목 취소 표 · 바뀐 글 · 도면 장 수 · 담당 머리말 · 단계 큰 글을 영어로
(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3). 날짜 탭(``lang_date``) · 다른 탭(``lang_tabs``)이 같이 쓴다.

읽기 모델(``production_home_read_model`` · ``production_home_changes`` · ``defect_board_read``)이 영어 사본을 맨 위에서 부르므로 이 파일은
읽기 모델 · PC 줄 모듈을 부르지 않는다 — 날 글은 ``home_day``, 늦음 줄은 ``late_rule`` 에서(서로 부르는 고리를 끊어 늦은 불러오기를 없앴다).
사람이 적은 글(이름 · 품목 · 규격 · 색 · 메모)은 그대로다(설계서 §2-2).
"""

from __future__ import annotations

import datetime
import re
from typing import Any

from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.production.as_row import as_drawing_label
from foms.services.production.change_more import change_head, change_more
from foms.services.production.drawing_arrival import drawing_people
from foms.services.production.home_day import production_home_day, production_home_day_plain
from foms.services.production.item_cancel_tag import cancel_short, cancel_tag, line_alerts
from foms.services.production.lang import EN, t
from foms.services.production.late_rule import late_of

#: 단계 큰 글 가운데 공정 이름이 앞에 붙는 꼴(``production_home_stage`` · ``part_holders.stage_none``).
STAGE_TAILS = (' 작업 중', ' 미정')
#: 지방 상차 표의 남은 날 말('3일 지남' — ``home_day._day_count`` 가 만든 꼴).
_PAST_RE = re.compile(r'^(\d+)일 지남$')
_NO_ITEM = '품목 없음'
NBSP = ' '


def localize_row(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """줄 사본 하나의 화면 글을 영어로(제자리). 사람이 적은 글(이름 · 품목 · 규격 · 색 · 메모)은 그대로다(설계서 §2-2)."""
    build = row.get('build_day')
    head = production_home_day(build, today, EN)
    row.update(day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'],
               day_past=isinstance(build, datetime.date) and build < today)
    if (row.get('ship_mark') or {}).get('sub'):
        row['ship_mark'] = _load_mark_words(row['ship_mark'], build, today)
    if 'pc_late' in row:  # PC 줄 ② 상태 칸 아래 글이 늦음 줄이면 같이(pc_view._status_sub — 늦음 줄이 먼저)
        old = (row.get('pc_late') or {}).get('line') or ''
        row['pc_late'] = late_of(row, today, EN)
        if old and row.get('pc_status_sub') == old:
            row['pc_status_sub'] = row['pc_late']['line']
    if row.get('item_cancel_names') is not None:
        row['item_cancel_tag'] = cancel_tag(row['item_cancel_names'], EN)
        row['item_cancel_short'] = cancel_short(row['item_cancel_names'], EN)
    if row.get('has_changes'):
        shown = line_alerts(row, row.get('home_alerts') or [])
        row['change_head'], row['change_more'] = change_head(shown, '', EN), change_more(shown, EN)
    if row.get('is_as'):  # AS 주문의 도면 칸은 원래 도면 수가 아니라 AS 도면 · AS 내용(as_row)
        row['drawing_label'] = as_drawing_label(row.get('as_drawing_count') or 0, row.get('as_content') or '', EN)
    elif 'drawing_label' in row:
        group = row.get('date_group')  # 날짜 나눔 줄은 그 날 몫 도면 수(date_panes.apply_group)
        count = len(group['keys']) if isinstance(group, dict) else len(resolve_final_drawing_files(row.get('structured_data') or {}))
        row['drawing_label'] = t('도면 {n}장', EN, n=count) if count else t('도면 없음', EN)
    if row.get('v3_product_label') == _NO_ITEM:
        row['v3_product_label'] = t(_NO_ITEM, EN)
    if 'dw_people' in row:
        row['dw_people'] = drawing_people(row.get('structured_data') or {}, row.get('manager_name'), EN)
    return row


def stage_words(stage: str) -> str:
    """단계 큰 글 → 영어 — '재단 작업 중' → 'Cutting in progress' · '조립 미정' → 'Assembly · To do', 그 밖은 표 그대로(이미 영어면 그대로).

    128px 단계 칸에서 끝 낱말 하나만 다음 줄로 넘어가지 않게(한글 '작업&nbsp;중'과 같은 수) 끝 두 낱말 · ' · ' 앞을 안 꺾이는 빈칸으로 잇는다
    ("Cutting · / To do" · "Cutting / in progress").
    """
    text = t(stage, EN)
    for tail in STAGE_TAILS:
        if stage.endswith(tail):
            text = t('{part}' + tail, EN, part=t(stage[:-len(tail)], EN))
            break
    text = text.replace(' · ', NBSP + '· ')
    head, _sep, last = text.rpartition(' ')
    return f"{head}{NBSP}{last}" if head and NBSP not in last else text


def rel_words(word: str) -> str:
    """지방 상차 표의 남은 날 말(한글 — '오늘' · '내일' · 'D-3' · '3일 지남') → 영어. 'D-n' 은 그대로."""
    past = _PAST_RE.match(word or '')
    if past:
        return t('{n}일 지남', EN, n=int(past.group(1)))
    return t(word, EN)


def _load_mark_words(mark: dict[str, Any], build: Any, today: datetime.date) -> dict[str, Any]:
    """지방 상차 표 사본 — 남은 날 말 · 시공일 표 글만 영어(``production_home_read_model._load_mark`` 와 같은 갈래). 날 숫자 · 색은 그대로."""
    md = (production_home_day(build, today, EN)['label'] if mark.get('state') and build
          else production_home_day_plain(build, today, EN))
    return {**mark, 'sub': rel_words(str(mark.get('sub') or '')), 'build_md': md}


__all__ = ['NBSP', 'STAGE_TAILS', 'localize_row', 'rel_words', 'stage_words']
