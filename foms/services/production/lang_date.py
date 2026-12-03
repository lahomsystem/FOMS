"""날짜 화면 영어 글 — 영어 계정만, 그릴 띠 · 장의 화면 글을 **그 글을 만드는 함수**를 영어로 다시 불러 바꾼다(설계서
``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3 · §5).

한글 계정은 부르지 않는다 — 첫 화면 라우트가 그 요청의 언어가 영어일 때만 부른다(한글 화면은 한 글자도 안 바뀐다, 쿼리 0).

왜 그린 뒤에 다시 부르나: 첫 화면 행 · 띠는 탭 숫자 · 막대 · 2공장 · 불량 숫자가 같이 쓰고, 판정이 한글 글을 견주는 곳도 있다
(``home_stage == '제작 대기'`` · ``ship_mark.k == '희망일'``). 그래서 만들 때는 한글로 두고, 그릴 것(띠 줄 전부 · 고른 장의 줄)만
글을 만드는 함수(``bucket_words`` · ``ship_head_text`` · ``arrival_line`` · ``wait_head_for_day`` · ``production_home_day`` ·
``late_of`` · ``attach_part_holders`` · ``cancel_tag`` · ``change_head`` · ``drawing_people``)를 ``lang='en'`` 으로 다시 부른다.
장의 줄은 **얕은 사본**을 고쳐 장 목록에 넣는다 — 원래 행은 그대로다.

바꾸지 않는 칸(판정 · 화면 틀이 ``T()`` 로 바꾼다): ``home_stage`` · ``ship_mark.k`` · 띠 ``tags[].w`` · ``notice.k`` · ``notice.sub`` ·
``dw_blocker.label`` · ``by_parts[].label``. 단계 큰 글은 영어일 때만 있는 칸 ``stage_text`` 에 싣는다(화면 틀이 먼저 본다).
2공장 그림 칸(``fac_*`` — 공장 이름 칩)은 아직 한글이다(다음 조각).
"""

from __future__ import annotations

import datetime
import re
from typing import Any, Iterable, Optional

from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.production.change_more import change_head, change_more
from foms.services.production.drawing_arrival import NO_DATE_WAIT_HEAD, arrival_line, drawing_people, wait_head_for_day
from foms.services.production.item_cancel_tag import cancel_short, cancel_tag, line_alerts
from foms.services.production.lang import EN, t
from foms.services.production.part_holders import attach_part_holders
from foms.services.production.pc_view import late_of
from foms.services.production.ship_dates import PANE_NONE
from foms.services.production_home_days import bucket_words, ship_head_parts, ship_head_text
from foms.services.production_home_read_model import production_home_day, production_home_day_plain

#: 장 안 줄 묶음(그리는 차례와 상관없이 모두).
ROW_GROUPS = ('wait_rows', 'make_rows', 'elsewhere_rows', 'done_rows', 'notice_rows', 'cancel_rows')
#: 단계 큰 글 가운데 공정 이름이 앞에 붙는 꼴(``production_home_stage`` · ``part_holders.stage_none``).
STAGE_TAILS = (' 작업 중', ' 미정')
#: 지방 상차 표의 남은 날 말('3일 지남' — ``production_home_read_model._day_count`` 가 만든 꼴).
_PAST_RE = re.compile(r'^(\d+)일 지남$')
_NO_ITEM = '품목 없음'
NBSP = ' '


def localize_date(days: Optional[dict[str, Any]], pane: Optional[dict[str, Any]], marks: Optional[list[Any]],
                  today: datetime.date) -> None:
    """날짜 탭 띠 · 고른 장 글을 영어로 — 띠 줄 · 아래 두 칸은 제자리, 장 줄은 사본으로 바꿔 넣는다.

    Args:
        days: ``production_home_days`` 결과(없으면 아무것도 안 한다).
        pane: 그릴 장(``days['panes']`` 가운데 고른 것).
        marks: 첫 화면이 그 장 줄에 읽은 표시 줄(칸 아래 이름을 영어로 다시 단다 — 없으면 이름 칸은 그대로).
        today: KST 오늘.
    """
    if not days:
        return
    for bucket in [*(days.get('strip') or []), *(days.get('footer') or [])]:
        localize_bucket(bucket, today)
    if pane is not None:
        localize_pane_rows(pane, marks, today)


def localize_bucket(bucket: dict[str, Any], today: datetime.date) -> None:
    """띠 한 줄 · 장 머리 글 — 이름 · 작은 글 · 장 제목 · 건수 글 · 도면 글 · 기다림 머리 마감 글 · 안 보이는 건수 글."""
    key = bucket['key']
    words = bucket_words(key, today, past_hidden=bucket.get('hidden') or 0, lang=EN)
    bucket.update(label=words['label'], sub=words['sub'], title=words['title'])
    if bucket.get('note'):
        bucket['note'] = words['note']
    bucket['ship_head'] = ship_head_text(bucket['ship'], bucket['load'], bucket['sep'], EN)
    bucket['ship_head_parts'] = ship_head_parts(bucket['ship'], bucket['load'], bucket['sep'], EN)
    rows = [r for group in ('wait_rows', 'make_rows', 'elsewhere_rows', 'done_rows') for r in bucket.get(group) or []]
    bucket['arrival'] = arrival_line(rows, today, EN)
    if bucket.get('wait_head'):
        bucket['wait_head'] = ({'text': t(NO_DATE_WAIT_HEAD['text'], EN), 'state': ''} if key == PANE_NONE
                               else wait_head_for_day(datetime.date.fromisoformat(key), today, EN))


def localize_pane_rows(pane: dict[str, Any], marks: Optional[list[Any]], today: datetime.date) -> None:
    """고른 장의 줄 — 사본마다 날 글 · 상차 표 · 늦음 줄 · 바뀐 글 · 품목 취소 표 · 도면 장 수 · 담당 머리말을 영어로, 만들 것 줄은
    칸 아래 이름(:func:`attach_part_holders`)도 영어로 다시 단다."""
    by_order: dict[int, list[Any]] = {}
    for mark in marks or []:
        by_order.setdefault(int(mark.order_id), []).append(mark)
    for group in ROW_GROUPS:
        copies = [localize_row(dict(row), today) for row in pane.get(group) or []]
        if group in ('make_rows', 'elsewhere_rows') and marks is not None:
            attach_part_holders([r for r in copies if 'part_holders' in r], by_order, today, EN)
        for row in copies:
            row['stage_text'] = stage_words(row.get('stage_none') or row.get('home_stage') or '')
        pane[group] = copies


def localize_row(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """줄 사본 하나의 화면 글을 영어로(제자리). 사람이 적은 글(이름 · 품목 · 규격 · 색 · 메모)은 그대로다(설계서 §2-2)."""
    build = row.get('build_day')
    head = production_home_day(build, today, EN)
    row.update(day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'],
               day_past=isinstance(build, datetime.date) and build < today)
    if (row.get('ship_mark') or {}).get('sub'):
        row['ship_mark'] = _load_mark_words(row['ship_mark'], build, today)
    if 'pc_late' in row:
        row['pc_late'] = late_of(row, today, EN)
    if row.get('item_cancel_names') is not None:
        row['item_cancel_tag'] = cancel_tag(row['item_cancel_names'], EN)
        row['item_cancel_short'] = cancel_short(row['item_cancel_names'], EN)
    if row.get('has_changes'):
        shown = line_alerts(row, row.get('home_alerts') or [])
        row['change_head'], row['change_more'] = change_head(shown, '', EN), change_more(shown, EN)
    if 'drawing_label' in row:
        count = len(resolve_final_drawing_files(row.get('structured_data') or {}))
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


def iter_rows(pane: dict[str, Any]) -> Iterable[dict[str, Any]]:
    """장 안 줄 전부(시험 · 실화면 점검용)."""
    for group in ROW_GROUPS:
        yield from pane.get(group) or []


__all__ = ['ROW_GROUPS', 'STAGE_TAILS', 'iter_rows', 'localize_bucket', 'localize_date', 'localize_pane_rows', 'localize_row',
           'rel_words', 'stage_words']
