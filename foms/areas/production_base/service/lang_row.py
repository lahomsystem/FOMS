"""날짜 탭 줄의 화면 글을 영어로 바꾼다."""

from __future__ import annotations

import datetime
import re
from typing import Any

from foms.areas.production_base.service.as_row import as_drawing_label
from foms.areas.production_base.service.change_more import change_head, change_more
from foms.areas.production_base.service.drawing_arrival import drawing_people
from foms.areas.production_base.service.home_day import (
    production_home_day,
    production_home_day_plain,
)
from foms.areas.production_base.service.item_cancel_tag import (
    cancel_short,
    cancel_tag,
    line_alerts,
)
from foms.areas.production_base.service.lang import EN, t
from foms.areas.production_base.service.late_rule import late_of
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files

#: 단계 큰 글 가운데 공정 이름이 앞에 붙는 꼴(``production_home_stage`` · ``part_holders.stage_none``).
STAGE_TAILS = (' 작업 중', ' 미정')

#: 지방 상차 표의 지난 날 말('3일 지남').
_PAST_RE = re.compile(r'^(\d+)일 지남$')
_NO_ITEM = '품목 없음'
NBSP = ' '


def localize_row(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """줄 사본의 화면 글을 제자리에서 영어로 바꾼다. 사람이 적은 글(이름 · 품목 · 규격 · 색 · 메모)은 그대로 둔다."""
    build = row.get('build_day')
    head = production_home_day(build, today, EN)
    row.update(day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'],
               day_past=isinstance(build, datetime.date) and build < today)
    if (row.get('ship_mark') or {}).get('sub'):
        row['ship_mark'] = _load_mark_words(row['ship_mark'], build, today)
    if 'pc_late' in row:  # 상태 칸 아래 글이 늦음 줄이면 같이 바꾼다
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
    if row.get('is_as'):  # AS 주문의 도면 칸에는 AS 도면과 AS 내용이 들어 있다(as_row)
        row['drawing_label'] = as_drawing_label(row.get('as_drawing_count') or 0, row.get('as_content') or '', EN)
    elif 'drawing_label' in row:
        group = row.get('date_group')  # 날짜를 나눈 주문은 그 날 몫 도면 수를 쓴다
        count = len(group['keys']) if isinstance(group, dict) else len(resolve_final_drawing_files(row.get('structured_data') or {}))
        row['drawing_label'] = t('도면 {n}장', EN, n=count) if count else t('도면 없음', EN)
    if row.get('v3_product_label') == _NO_ITEM:
        row['v3_product_label'] = t(_NO_ITEM, EN)
    if 'dw_people' in row:
        row['dw_people'] = drawing_people(row.get('structured_data') or {}, row.get('manager_name'), EN)
    return row


def stage_words(stage: str) -> str:
    """단계 큰 글을 영어로('재단 작업 중' → 'Cutting in progress' · '조립 미정' → 'Assembly · To do').

    좁은 단계 칸에서 마지막 낱말만 다음 줄로 넘어가지 않게 끝 두 낱말과 ' · ' 앞을 줄이 안 꺾이는 빈칸으로 잇는다.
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
    """지방 상차 표의 남은 날 말을 영어로. 'D-3' 같은 글은 그대로다."""
    past = _PAST_RE.match(word or '')
    if past:
        return t('{n}일 지남', EN, n=int(past.group(1)))
    return t(word, EN)


def _load_mark_words(mark: dict[str, Any], build: Any, today: datetime.date) -> dict[str, Any]:
    """지방 상차 표의 사본에서 남은 날 말과 시공일 글만 영어로 바꾼다. 갈래는 ``production_home_read_model._load_mark`` 와 같아야 한다."""
    md = (production_home_day(build, today, EN)['label'] if mark.get('state') and build
          else production_home_day_plain(build, today, EN))
    return {**mark, 'sub': rel_words(str(mark.get('sub') or '')), 'build_md': md}
