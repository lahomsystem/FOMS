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
2공장 그림 칸(``fac_*`` — 공장 이름 칩)은 아직 한글이다(다음 조각). 줄 하나의 사본 글(:func:`localize_row` · :func:`stage_words`)은
``lang_row`` 에 있다(탭 사본 ``lang_tabs`` 와 같이 쓰고, 읽기 모델이 맨 위에서 부를 수 있게 이 파일의 띠 · 장 몫과 갈랐다).
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.services.production.drawing_arrival import NO_DATE_WAIT_HEAD, arrival_line, wait_head_for_day
from foms.services.production.lang import EN, t
from foms.services.production.lang_row import STAGE_TAILS, localize_row, rel_words, stage_words
from foms.services.production.part_holders import attach_part_holders
from foms.services.production.ship_dates import PANE_NONE
from foms.services.production_home_days import bucket_words, ship_head_parts, ship_head_text

#: 장 안 줄 묶음(그리는 차례와 상관없이 모두).
ROW_GROUPS = ('wait_rows', 'make_rows', 'elsewhere_rows', 'done_rows', 'notice_rows', 'remake_rows', 'as_rows', 'as_nodate_rows',
              'as_delivery_rows', 'cancel_rows')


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
    bucket['ship_head'] = ship_head_text(bucket['ship'], bucket['load'], bucket['sep'], EN, as_n=bucket.get('as_visit', 0))
    bucket['ship_head_parts'] = ship_head_parts(bucket['ship'], bucket['load'], bucket['sep'], EN, as_n=bucket.get('as_visit', 0))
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


def iter_rows(pane: dict[str, Any]) -> Iterable[dict[str, Any]]:
    """장 안 줄 전부(시험 · 실화면 점검용)."""
    for group in ROW_GROUPS:
        yield from pane.get(group) or []


__all__ = ['ROW_GROUPS', 'STAGE_TAILS', 'iter_rows', 'localize_bucket', 'localize_date', 'localize_pane_rows', 'localize_row',
           'rel_words', 'stage_words']
