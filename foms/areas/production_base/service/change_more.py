"""change_more.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.item_cancel_tag import (
    ITEM_CANCEL_KIND,
    line_alerts,
)
from foms.areas.production_base.service.lang import EN, KO, t
from foms.areas.production_base.service.lang_reply import detail_words


def alert_text(alert: dict[str, Any], lang: str = KO) -> str:
    """바뀐 것 한 건 글 — '도면 재전달 문짝' · '시공일 변경 12/4 → 12/2'(옛 날이 없으면 '미정 → 12/2') · '품목 취소 화장대'.

    ``lang`` 영어면 머리 글(정해 둔 낱말)과 '미정' · 뒤 글(``detail``)의 우리가 정한 조각('도면 2 바뀜' · '메모:')만 영어 — 품목 이름 ·
    메모 본문은 적힌 그대로다(설계서 2026-12-03 §2-2).
    """
    label = t(str(alert.get('label') or '').strip(), lang)
    detail = str(alert.get('detail') or '').strip()
    if alert.get('kind') == 'construction_date' and alert.get('to_md'):
        sides = [t(alert.get(k) or '미정', lang) if alert.get(k) in (None, '', '미정') else alert.get(k) for k in ('from_md', 'to_md')]
        detail = f"{sides[0]} → {sides[1]}"  # 날 숫자는 그대로, 빈 날 '미정'만 영어(shipment_change_alerts._dates_to_md 가 적은 낱말)
    elif alert.get('kind') == ITEM_CANCEL_KIND:
        detail = str(alert.get('names') or '').strip()  # 사유(detail)는 '바뀐 것' 탭 작은 글에만
    elif lang == EN and detail:  # 뒤 글은 우리가 정한 조각만 영어('도면 2 바뀜' · '메모:'), 메모 본문은 그대로(설계서 §2-2)
        detail = detail_words(detail, alert.get('kind'))
    return f"{label} {detail}".strip()


def change_head(alerts: list[dict[str, Any]], by: str = '', lang: str = KO) -> str:
    """맨 앞(가장 최근) 한 건 + ``by``('영업 서하나 · 2시간 전', 찾기 탭만). 바뀐 것이 없으면 ''."""
    if not alerts:
        return ''
    line = alert_text(alerts[0], lang)
    return f"{line} · {by}" if by else line


def change_line(alerts: list[dict[str, Any]], by: str = '', lang: str = KO) -> str:
    """바뀐 줄 한 줄 = :func:`change_head` + '그 외 n건'(찾기 · '내 공정' 줄은 이 글 그대로)."""
    head = change_head(alerts, by, lang)
    return f"{head} · {t('그 외 {n}건', lang, n=len(alerts) - 1)}" if len(alerts) > 1 else head


def change_more(alerts: list[dict[str, Any]], lang: str = KO) -> list[str]:
    """[그 외 n건]을 누르면 펼쳐지는 나머지 — 둘째(그다음 최근)부터 한 건에 한 줄. 한 건 이하면 빈 목록(단추 없음)."""
    return [alert_text(a, lang) for a in alerts[1:]]


def attach_change_lines(row: dict[str, Any], alerts: list[dict[str, Any]], by: str = '') -> None:
    """행에 바뀐 글 셋을 단다 — ``change_line``(한 줄) · ``change_head``(날짜 줄 앞 글) · ``change_more``(숨은 줄).

    글 재료는 :func:`~foms.services.production.item_cancel_tag.line_alerts` — 표가 선 태블릿 · 폰 줄은 품목 취소 줄을 뺀다.
    ``by`` 는 그 재료의 맨 앞 줄의 '누가 · 언제'다. 바뀐 것이 품목 취소뿐이면 글은 모두 빈 글(줄 꼴 '바뀜' · 테두리는 그대로).
    """
    shown = line_alerts(row, alerts)
    row['change_line'] = change_line(shown, by)
    row['change_head'] = change_head(shown, by)
    row['change_more'] = change_more(shown)
