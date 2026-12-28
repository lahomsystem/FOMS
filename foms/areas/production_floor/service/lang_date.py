"""날짜 탭 글을 영어로 바꾼다 — 띠 · 장 머리와 장 안의 줄."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.drawing_arrival import (
    NO_DATE_WAIT_HEAD,
    arrival_line,
    wait_head_for_day,
)
from foms.areas.production_base.service.lang import EN, t
from foms.areas.production_base.service.lang_row import localize_row, stage_words
from foms.areas.production_base.service.part_holders import attach_part_holders
from foms.areas.production_base.service.ship_dates import PANE_NONE
from foms.areas.production_floor.service.home_bucket import (
    bucket_words,
    ship_head_parts,
    ship_head_text,
)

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
