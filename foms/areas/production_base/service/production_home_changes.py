"""production_home_changes.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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

#: 받은함 + 확인한 것을 합쳐 이만큼 보이게 채운다(1280×800 가로 2열 = 4줄). 목업은 오른쪽 500px 한 줄이라 1장이었다.
DONE_FILL = 8

#: 받은함이 길어도 확인한 것은 이만큼은 보인다(이력이 있다는 것을 알게).
DONE_MIN = 2

#: ``?done=`` 이 값이면 확인한 것을 모두 그린다(더 보기).
DONE_ALL_VALUE = "all"

#: 목업 "영업 이서연" · "CS 김민지" — 이 두 팀은 '팀' 없이 짧게, 나머지는 팀 이름 정본(도면팀 · 생산팀 …).
_SHORT_TEAM = {"SALES": "영업", "CS": "CS"}
_KST_OFFSET = datetime.timedelta(hours=9)


def _kst(at: datetime.datetime) -> datetime.datetime:
    return at + _KST_OFFSET


def change_when_label(at: datetime.datetime | None, now: datetime.datetime | None = None, lang: str = KO) -> str:
    """바뀐 시각(naive UTC) → 방금 · N분 전 · N시간 전(KST 오늘) · 어제 HH:MM · M/D. 시각이 없으면 ''. 영어는 낱말만('3 min ago')."""
    if not isinstance(at, datetime.datetime):
        return ""
    now = now or now_utc_naive()
    seconds = (now - at).total_seconds()
    if seconds < 60:  # 시계가 조금 앞선 기록(음수)도 방금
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
    """확인 시각(naive UTC) → KST 'M/D HH:MM'(목업 "11/3 14:10")."""
    if not isinstance(at, datetime.datetime):
        return ""
    at_k = _kst(at)
    return f"{at_k.month}/{at_k.day} {at_k:%H:%M}"


def _who(item: dict[str, Any], people: dict[int, tuple[str, str]], lang: str = KO) -> str:
    """'영업 서하나' · '도면팀 도윤재' · 이름만 · ''(기록에 사람이 없으면)."""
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
    """화면 줄 — 원래 항목은 그대로 두고 복사본에 ``m``('누가 · 언제 · 메모')을 더한다.

    시공일은 'from → to' 가 이미 큰 글에 있어 메모가 없다. 도면 · 취소는 ``detail``(전달 메모 · 안내)을 메모로 옮긴다(목업 m 줄).
    """
    out = []
    for a in alerts:
        memo = "" if a.get("kind") == "construction_date" else str(a.get("detail") or "").strip()
        if lang == EN and memo:  # 우리가 정한 조각만 영어(메모 · 사유 본문 · 품목 · 공장 이름 그대로, 설계서 2026-12-03 §2-2)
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
    """탭 "바뀐 것" 화면 값 — ``{'count', 'inbox', 'done', 'done_more'}``.

    ``inbox`` = :func:`production_home_inbox`(미확인 + 묘비, 시공일 순) · ``count`` = 그 장 수(머리 · 탭 숫자와 같다) ·
    ``done`` = 보이는 확인한 것 · ``done_more`` = 더 보기 뒤에 남은 수(다 보이면 0).
    ``lang`` 영어면 장의 행 글(단계 · 시공일 표 · 상차 표)은 영어 사본에서, 묘비 글 · '누가 · 언제' · 뒤 글 조각도 영어(원래 행 그대로).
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
    """찾기 탭 바뀐 줄에 '누가 · 언제'를 넣는다("시공일 변경 11/10 → 11/12 · 영업 서하나 · 2시간 전 · 그 외 1건").

    맨 앞(가장 최근) 변경 한 건의 사람만 읽는다 — 쿼리 1회(바뀐 주문이 없거나 사람 기록이 없으면 0). PC 찾기 줄([그 외 n건] 단추,
    ``home_pc_macros._who``)도 같은 '누가 · 언제'가 앞 글에 붙는다(``change_head``). 맨 앞 줄 = 줄 글 재료(``line_alerts`` — 표가 선
    태블릿 · 폰 줄은 품목 취소 줄을 뺀다, 답 204)의 맨 앞이다.
    """
    now = now or now_utc_naive()
    changed = [(row, line_alerts(row, row["home_alerts"])) for row in rows if row.get("home_alerts")]
    people = _load_people(db, [shown[0] for _row, shown in changed if shown])
    for row, shown in changed:
        attach_change_lines(row, row["home_alerts"], by=_by_text(shown[0], people, now) if shown else "")
        if lang == EN and shown:  # 영어 계정 — 찾기 줄 영어 사본이 쓸 '누가 · 언제'(lang_tabs.CHANGE_BY_EN, 한글 글은 위 그대로)
            row["change_by_en"] = _by_text(shown[0], people, now, EN)
