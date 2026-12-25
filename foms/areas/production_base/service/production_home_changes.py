"""생산 첫 화면 '바뀐 것' 탭의 받은함 · 확인한 것과 찾기 줄의 '누가 · 언제' 글을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.queries.production_home_changes import _load_people
from foms.areas.production_base.service.change_more import attach_change_lines
from foms.areas.production_base.service.item_cancel_tag import line_alerts
from foms.areas.production_base.service.lang import EN, KO, t
from foms.areas.production_base.service.lang_reply import detail_words
from foms.areas.production_base.service.lang_tabs import (
    localize_changes_rows,
    localize_inbox,
)
from foms.areas.production_base.service.production_home_read_model import (
    production_home_inbox,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.team_labels import team_label

#: 받은함과 확인한 것을 합쳐 이만큼은 보인다(1280×800 가로 화면에서 2열 4줄).
DONE_FILL = 8

#: 받은함이 길어도 확인한 것을 이만큼은 보여 이력이 있다는 것을 알게 한다.
DONE_MIN = 2

#: ``?done=`` 이 이 값이면 확인한 것을 모두 보인다.
DONE_ALL_VALUE = "all"

#: '팀'을 빼고 짧게 적는 팀. 나머지는 팀 이름을 그대로 쓴다.
_SHORT_TEAM = {"SALES": "영업", "CS": "CS"}
_KST_OFFSET = datetime.timedelta(hours=9)


def _kst(at: datetime.datetime) -> datetime.datetime:
    return at + _KST_OFFSET


def change_when_label(at: datetime.datetime | None, now: datetime.datetime | None = None, lang: str = KO) -> str:
    """바뀐 시각(naive UTC)을 '방금 · N분 전 · N시간 전 · 어제 HH:MM · M/D' 로 적는다. 없으면 빈 글."""
    if not isinstance(at, datetime.datetime):
        return ""
    now = now or now_utc_naive()
    seconds = (now - at).total_seconds()
    if seconds < 60:  # 시계가 조금 앞선 기록(음수)도 방금으로 적는다
        return t("방금", lang)
    if seconds < 3600:
        return t("{n}분 전", lang, n=int(seconds // 60))
    at_k, today_k = _kst(at), _kst(now).date()
    if at_k.date() == today_k:
        return t("{n}시간 전", lang, n=int(seconds // 3600))
    if at_k.date() == today_k - datetime.timedelta(days=1):
        return t("어제 {hm}", lang, hm=f"{at_k:%H:%M}")
    return f"{at_k.month}/{at_k.day}"


def ack_when_label(at: datetime.datetime | None) -> str:
    """확인한 시각(naive UTC)을 한국 시각 'M/D HH:MM' 으로 적는다."""
    if not isinstance(at, datetime.datetime):
        return ""
    at_k = _kst(at)
    return f"{at_k.month}/{at_k.day} {at_k:%H:%M}"


def _who(item: dict[str, Any], people: dict[int, tuple[str, str]], lang: str = KO) -> str:
    """"(팀) (이름)" 글. 팀을 모르면 이름만, 기록에 사람이 없으면 빈 글."""
    name, team = people.get(item.get("by_id"), ("", ""))
    name = name or str(item.get("by_name") or "").strip()
    if not name:
        return ""
    prefix = _SHORT_TEAM.get(team) or (team_label(team) if team else "")
    return f"{t(prefix, lang) if prefix else ''} {name}".strip()


def _by_text(item: dict[str, Any], people: dict[int, tuple[str, str]], now: datetime.datetime, lang: str = KO) -> str:
    return " · ".join(part for part in (_who(item, people, lang), change_when_label(item.get("at"), now, lang)) if part)


def _lines(alerts: list[dict[str, Any]], people: dict[int, tuple[str, str]], now: datetime.datetime,
           lang: str = KO) -> list[dict[str, Any]]:
    """화면 줄을 만든다. 원래 항목은 두고 복사본에 '누가 · 언제 · 메모'(``m``)를 붙인다.

    시공일은 바뀐 내용이 이미 큰 글에 있어 메모가 없다. 도면과 취소는 ``detail`` 을 메모로 옮긴다.
    """
    out = []
    for a in alerts:
        memo = "" if a.get("kind") == "construction_date" else str(a.get("detail") or "").strip()
        if lang == EN and memo:  # 메모 · 사유 · 품목 · 공장 이름은 번역하지 않는다
            memo = detail_words(memo, a.get("kind"))
        m = " · ".join(part for part in (_by_text(a, people, now, lang), memo) if part)
        out.append({**a, "m": m})
    return out


def _done_items(rows: list[dict[str, Any]], me: str) -> list[dict[str, Any]]:
    items = []
    for row in rows:
        if not row.get("home_done") or row.get("home_acked_at") is None:
            continue
        items.append({
            "kind": "done", "id": row["id"], "customer_name": row.get("customer_name") or "-",
            "product_label": row.get("v3_product_label") or "", "stage": row.get("stage_none") or row.get("home_stage") or "",
            "day_label": row.get("day_label") or "", "day_sub": row.get("day_sub") or "",
            "day_is_today": bool(row.get("day_is_today")), "ship_mark": row.get("ship_mark"),
            "alerts": row["home_done"], "acked_at": row["home_acked_at"],
            "ack_by": me, "ack_when": ack_when_label(row["home_acked_at"]),
        })
    items.sort(key=lambda it: it["acked_at"], reverse=True)
    return items


def production_home_changes_view(
    db: Any, user: Any, rows: list[dict[str, Any]], tombstones: list[dict[str, Any]], *,
    show_all_done: bool = False, now: datetime.datetime | None = None, lang: str = KO,
) -> dict[str, Any]:
    """'바뀐 것' 탭에 보일 값 ``{'count', 'inbox', 'done', 'done_more'}``.

    ``inbox`` 는 확인 전인 것과 취소된 주문, ``count`` 는 그 수(탭 숫자와 같다), ``done`` 은 보일 확인한 것, ``done_more`` 는 더 보기 뒤에
    남은 수다. ``lang`` 이 영어면 행의 영어 사본을 쓰고 원래 행은 건드리지 않는다.
    """
    now = now or now_utc_naive()
    if lang == EN:
        rows = localize_changes_rows(rows)
    inbox = production_home_inbox(rows, tombstones)
    if lang == EN:
        localize_inbox(inbox)
    me = str(getattr(user, "name", None) or getattr(user, "username", "") or "").strip()
    done_all = _done_items(rows, me)
    keep = len(done_all) if show_all_done else max(DONE_MIN, DONE_FILL - len(inbox))
    done = done_all[:keep]
    people = _load_people(db, [a for it in inbox + done for a in it["alerts"]])
    for it in inbox + done:
        it["alerts"] = _lines(it["alerts"], people, now, lang)
    return {"count": len(inbox), "inbox": inbox, "done": done, "done_more": len(done_all) - len(done)}


def production_home_attach_change_by(db: Any, rows: list[dict[str, Any]], now: datetime.datetime | None = None,
                                     lang: str = KO) -> None:
    """찾기 탭의 바뀐 줄에 가장 최근 변경의 '누가 · 언제'를 넣는다. 사람 이름은 쿼리 한 번으로 읽고, 읽을 사람이 없으면 읽지 않는다.

    맨 앞 줄은 화면에 실제로 보이는 줄(``line_alerts``)의 맨 앞이다. 품목 취소 표가 보이는 줄은 취소 글이 빠지기 때문이다.
    """
    now = now or now_utc_naive()
    changed = [(row, line_alerts(row, row["home_alerts"])) for row in rows if row.get("home_alerts")]
    people = _load_people(db, [shown[0] for _row, shown in changed if shown])
    for row, shown in changed:
        attach_change_lines(row, row["home_alerts"], by=_by_text(shown[0], people, now) if shown else "")
        if lang == EN and shown:  # 찾기 줄의 영어 사본이 쓴다
            row["change_by_en"] = _by_text(shown[0], people, now, EN)
