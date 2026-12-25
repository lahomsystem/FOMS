"""바뀐 것 목록을 한 줄 글과 펼쳐 보는 나머지 줄로 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.item_cancel_tag import (
    ITEM_CANCEL_KIND,
    line_alerts,
)
from foms.areas.production_base.service.lang import EN, KO, t
from foms.areas.production_base.service.lang_reply import detail_words


def alert_text(alert: dict[str, Any], lang: str = KO) -> str:
    """바뀐 것 한 건의 글 — '도면 재전달 문짝' · '시공일 변경 12/4 → 12/2' · '품목 취소 화장대'.

    영어면 머리 글과 우리가 정한 낱말만 옮기고, 품목 이름과 메모는 적힌 그대로 둔다.
    """
    label = t(str(alert.get('label') or '').strip(), lang)
    detail = str(alert.get('detail') or '').strip()
    if alert.get('kind') == 'construction_date' and alert.get('to_md'):
        sides = [t(alert.get(k) or '미정', lang) if alert.get(k) in (None, '', '미정') else alert.get(k) for k in ('from_md', 'to_md')]
        detail = f"{sides[0]} → {sides[1]}"  # 날짜 숫자는 그대로 두고 '미정'만 영어로
    elif alert.get('kind') == ITEM_CANCEL_KIND:
        detail = str(alert.get('names') or '').strip()  # 사유(detail)는 '바뀐 것' 탭의 작은 글에만
    elif lang == EN and detail:  # 우리가 정한 낱말만 영어로, 메모는 그대로
        detail = detail_words(detail, alert.get('kind'))
    return f"{label} {detail}".strip()


def change_head(alerts: list[dict[str, Any]], by: str = '', lang: str = KO) -> str:
    """가장 최근 한 건의 글에 ``by``('영업 서하나 · 2시간 전')를 붙인다. 바뀐 것이 없으면 ''."""
    if not alerts:
        return ''
    line = alert_text(alerts[0], lang)
    return f"{line} · {by}" if by else line


def change_line(alerts: list[dict[str, Any]], by: str = '', lang: str = KO) -> str:
    """바뀐 것 한 줄 — :func:`change_head` 에 '그 외 n건'을 붙인다."""
    head = change_head(alerts, by, lang)
    return f"{head} · {t('그 외 {n}건', lang, n=len(alerts) - 1)}" if len(alerts) > 1 else head


def change_more(alerts: list[dict[str, Any]], lang: str = KO) -> list[str]:
    """[그 외 n건]을 누르면 펼쳐지는 나머지 — 둘째부터 한 건에 한 줄. 한 건 이하면 빈 목록이고 단추도 없다."""
    return [alert_text(a, lang) for a in alerts[1:]]


def attach_change_lines(row: dict[str, Any], alerts: list[dict[str, Any]], by: str = '') -> None:
    """행에 바뀐 글 셋을 단다 — ``change_line``(한 줄) · ``change_head``(앞 글) · ``change_more``(펼치는 줄).

    품목 취소 줄은 따로 표가 붙는 화면에서 뺀다(:func:`~foms.areas.production_base.service.item_cancel_tag.line_alerts`).
    바뀐 것이 품목 취소뿐이면 셋 다 비지만, '바뀜' 테두리는 그대로 둔다.
    """
    shown = line_alerts(row, alerts)
    row['change_line'] = change_line(shown, by)
    row['change_head'] = change_head(shown, by)
    row['change_more'] = change_more(shown)
