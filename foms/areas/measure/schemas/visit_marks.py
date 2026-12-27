"""주문 문서에 적는 '다녀옴' 표시를 읽고 고친다."""

from __future__ import annotations

import datetime
import re
from typing import Any, Optional

MEASUREMENT_VISITS_KEY = "measurement_visits"

#: 날짜 키 상한 — 넘으면 가장 오래된 날짜부터 지운다(무한 증가 방지).
MEASUREMENT_VISITS_CAP = 20

#: 담당자 이름이 없을 때 묶음 머리에 보이는 이름.
UNASSIGNED_MANAGER_LABEL = "담당 미정"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_visit_date(raw: Any) -> Optional[str]:
    """엄격한 ISO 날짜('YYYY-MM-DD')면 그 문자열, 아니면 None."""
    if not isinstance(raw, str) or not _ISO_DATE_RE.match(raw):
        return None
    try:
        datetime.date.fromisoformat(raw)
    except ValueError:
        return None
    return raw


def _visits_of(sd: Any) -> Optional[dict]:
    if not isinstance(sd, dict):
        return None
    visits = sd.get(MEASUREMENT_VISITS_KEY)
    return visits if isinstance(visits, dict) else None


def visit_entry(sd: Any, date_iso: Optional[str]) -> Optional[dict]:
    """그 날짜의 체크 기록(dict). 없거나 모양이 틀리면 None."""
    if not date_iso:
        return None
    visits = _visits_of(sd)
    if visits is None:
        return None
    entry = visits.get(date_iso)
    return entry if isinstance(entry, dict) else None


def is_visit_marked(sd: Any, date_iso: Optional[str]) -> bool:
    """그 날짜에 실측 방문 체크가 되어 있는가."""
    return visit_entry(sd, date_iso) is not None


def apply_visit_mark(
    sd: dict,
    date_iso: str,
    done: bool,
    *,
    at_iso: str,
    by_user_id: Any,
    by_name: str,
) -> bool:
    """이미 deepcopy 된 ``sd`` 를 직접 고친다. 바뀌었으면 True.

    - done=True: 그 날짜 기록이 없을 때만 ``{at, by_user_id, by_name}`` 를 넣는다.
    - done=False: 있을 때만 그 날짜 키를 지운다.
    - 날짜 키가 상한을 넘으면 ISO 문자열 정렬로 오래된 것부터 지운다.
    - 기존 값이 dict 가 아니면 ``{}`` 로 바꾼다(모양 복구도 변경으로 친다).
    """
    raw = sd.get(MEASUREMENT_VISITS_KEY)
    changed = False
    if isinstance(raw, dict):
        visits = dict(raw)
    else:
        visits = {}
        if MEASUREMENT_VISITS_KEY in sd:
            changed = True

    has_entry = isinstance(visits.get(date_iso), dict)
    if done:
        if not has_entry:
            visits[date_iso] = {"at": at_iso, "by_user_id": by_user_id, "by_name": by_name}
            changed = True
    elif date_iso in visits:
        del visits[date_iso]
        changed = True

    if len(visits) > MEASUREMENT_VISITS_CAP:
        # 방금 체크한 날짜는 지우지 않는다(옛 날짜를 뒤늦게 체크해도 남아야 한다).
        evictable = sorted((k for k in visits if not (done and k == date_iso)), key=str)
        for old_key in evictable[: len(visits) - MEASUREMENT_VISITS_CAP]:
            del visits[old_key]
        changed = True

    if changed:
        sd[MEASUREMENT_VISITS_KEY] = visits
    return changed
