"""날짜 탭 — 왼쪽 2주 띠와 오른쪽 장을 모두 만들고 처음 열 장을 고른다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.drawing_arrival import (
    NO_DATE_WAIT_HEAD,
    wait_head_for_day,
)
from foms.areas.production_base.service.ship_dates import (
    PANE_LATER,
    PANE_NONE,
    PANE_PAST,
    PANE_RECENT,
    pane_key,
    pane_slots,
)
from foms.areas.production_floor.service.cancel_rows import attach_cancel
from foms.areas.production_floor.service.home_bucket import (
    PRODUCTION_HOME_STRIP_DAYS,
    bucket_words,
    home_bucket,
)
from foms.areas.production_floor.service.home_place import (
    place_cancels,
    place_revisits,
    place_rows,
)
from foms.core.clock import get_today_kst


def _nodate_not_in(nodate: list[dict[str, Any]], day_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """'AS · 날짜 미정' 줄 가운데 그 장에 아직 없는 것. 이미 선 주문은 두 번 세우지 않는다."""
    here = {r.get('id') for r in day_rows}
    return [r for r in nodate if r['id'] not in here]


def _delivery_on(key: str, dated: dict[str, dict[str, list[dict[str, Any]]]], every_day: list[dict[str, Any]],
                 here: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """그 장의 'AS · 영업/택배' 줄 — 전달하는 날이 그 장인 줄, 그 뒤에 날마다 보이는 줄. 여러 날 장에는 날마다 보이는 줄을 안 단다."""
    rows = (dated.get(key) or {}).get('asvisit') or []
    return rows if key in (PANE_RECENT, PANE_LATER, PANE_PAST, PANE_NONE) else [*rows, *_nodate_not_in(every_day, here)]


def _buckets(by_key: dict[str, list[dict[str, Any]]], revisit_rows: list[dict[str, Any]], past_hidden: int,
             today: datetime.date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """띠(지난 7일 · 내일부터 하루씩 · 그 뒤)와 띠 아래(지난 출고일 · 출고일 없음) 장.

    방문일이 없는 AS 줄(``as_nodate``)은 놓을 날이 없어 하루 장마다 같은 묶음으로 단다.
    영업/택배 줄(``as_delivery``)은 전달하는 날 장에 서고, 날이 없으면 하루 장마다 선다.
    """
    nodate = [r for r in revisit_rows if r.get('as_nodate')]
    delivery = [r for r in revisit_rows if r.get('as_delivery')]
    handed = place_revisits([r for r in delivery if not r['as_every_day']], by_key, today)
    every_day = [r for r in delivery if r['as_every_day']]
    visits = place_revisits([r for r in revisit_rows if not r.get('as_nodate') and not r.get('as_delivery')], by_key, today)

    def bucket(key: str, **flags: Any) -> dict[str, Any]:
        words = bucket_words(key, today, past_hidden=past_hidden)
        rows, mine = by_key.get(key, []), visits.get(key) or {}
        return home_bucket(key, words, rows, today, mine, **flags,
                           as_delivery_rows=_delivery_on(key, handed, every_day, [*rows, *(mine.get('asvisit') or [])]))

    days = [today + datetime.timedelta(days=offset) for offset in range(1, PRODUCTION_HOME_STRIP_DAYS + 1)]
    strip = [
        bucket(PANE_RECENT, show_day=True),
        *(bucket(day.isoformat(), is_weekend=day.weekday() >= 5, wait_head=wait_head_for_day(day, today),
                 as_nodate_rows=_nodate_not_in(nodate, by_key.get(day.isoformat(), []))) for day in days),
        bucket(PANE_LATER, show_day=True),
    ]
    footer = [bucket(PANE_PAST, show_day=True, hidden=past_hidden), bucket(PANE_NONE, wait_head=dict(NO_DATE_WAIT_HEAD))]
    return strip, footer


def _first_pane(strip: list[dict[str, Any]], footer: list[dict[str, Any]]) -> str:
    """처음 여는 장. 내일이고, 비었으면 일이 있는 가장 가까운 장(내일 뒤 → 그 뒤 → 지난 7일 → 지난 출고일 → 출고일 없음)이다."""
    nearest = strip[1:] + [strip[0]] + footer
    return next((b['key'] for b in nearest if b['total']), strip[1]['key'])


def _chosen_pane(selected: Any, today: datetime.date) -> str:
    """주소 ``day=`` 가 가리키는 장 열쇠. 오늘과 지난 7일은 날마다 선 줄이 없고 '지난 7일' 장에 들어 있다.

    어제 그린 화면에서 '내일' 줄을 오늘 누르면 오늘 날짜가 온다. 그 밖의 글자는 그대로 돌려준다.
    """
    key = str(selected or '')
    try:
        day = datetime.date.fromisoformat(key)
    except ValueError:
        return key
    return PANE_RECENT if pane_key(day, today) == PANE_RECENT else key


def production_home_days(
    rows: list[dict[str, Any]], today: datetime.date | None = None, selected: Any = None, *, past_hidden: int = 0,
    focus_order: int | None = None, pre_rows: list[dict[str, Any]] | None = None,
    cancel_rows: list[dict[str, Any]] | None = None, out_rows: list[dict[str, Any]] | None = None,
    revisit_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """날짜 탭의 띠 · 장 · 고른 장. 주문은 출고 화면과 같은 출고일(지방은 상차 예정일)에 놓인다.

    Args:
        rows: 생산 주문 행. ``focus_order`` 인 행에는 ``home_focus`` 를 켠다(줄 테두리).
        today: KST 오늘. 없으면 지금 날짜.
        selected: 고른 장 열쇠(주소 ``day=``). 없거나 모르는 값이면 저절로 고른다.
        past_hidden: 너무 오래되어 보이지 않는 주문 수.
        focus_order: 알림 · 검색에서 바로 온 주문. ``selected`` 가 없으면 이 주문이 선 첫 장을 고르고, 사람이 고른 장으로 친다.
        pre_rows: '실측 전' 줄. 건수와 도면 수에는 들고 만들 것 · 막대 · 마감 경고에는 들지 않는다.
        cancel_rows: 생산으로 넘어온 뒤 취소된 주문. 어떤 숫자에도, 처음 여는 장 고르기에도 들지 않는다.
        out_rows: 공정을 시작하기 전인 외주 시공 주문. 시공일 장에 알림 줄로만 선다.
        revisit_rows: 출고 탭이 그날 시공으로 세는 재시공 · AS 줄. 출고 건수에만 들고 만들 것에는 들지 않는다.

    Returns:
        ``{strip, footer, panes, selected, auto, today_key, focus}``. ``auto`` 는 사람이 고른 장이 아니라는 뜻이다.
    """
    today = today or get_today_kst()
    focus_row = next((r for r in rows if r.get('id') == focus_order), None) if focus_order is not None else None
    if focus_row is not None:
        focus_row['home_focus'] = True  # 장마다 다시 센 사본도 테두리를 갖도록 놓기 전에 켠다
    by_key = place_rows(rows, pre_rows or [], out_rows or [], today)
    strip, footer = _buckets(by_key, revisit_rows or [], past_hidden, today)
    panes = strip + footer
    gone = place_cancels(cancel_rows or [], today)
    for pane in panes:
        attach_cancel(pane, gone.get(pane['key'], []))
    key = _chosen_pane(selected, today)
    auto = not any(p['key'] == key for p in panes)
    if auto and focus_row is not None:
        key, auto = pane_slots(focus_row, today)[0][0], False
    elif auto:
        key = _first_pane(strip, footer)
    return {'strip': strip, 'footer': footer, 'panes': panes, 'selected': key, 'auto': auto, 'today_key': today.isoformat(),
            'focus': focus_order if focus_row is not None else None}
