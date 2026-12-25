"""공지를 받는 팀의 이름과 표시."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.orders.team_labels import TEAM_LABELS

#: 공지를 고를 수 있는 본사 팀(정규화 값 — 실측팀 MEASURE 는 영업팀 SALES 로 묶인다).
NOTICE_TEAM_CODES: tuple[str, ...] = (
    "CS", "SALES", "DRAWING", "PRODUCTION", "CONSTRUCTION", "SHIPMENT", "ACCOUNTING",
)

# 팀 라벨 정본(``TEAM_LABELS``)에 없는 팀(2026-09-02 신설 회계팀)만 여기서 채운다.
_EXTRA_TEAM_LABELS = {"ACCOUNTING": "회계팀"}
_NO_TEAM_LABEL = "팀 없음"


def notice_team_label(code: Any) -> str:
    """팀 코드 → 화면 팀 이름(예 ``SALES`` → ``영업팀``). 비면 ``팀 없음``."""
    key = normalize_team(code)
    if not key:
        return _NO_TEAM_LABEL
    return TEAM_LABELS.get(key) or _EXTRA_TEAM_LABELS.get(key) or key


def _short_team(code: str) -> str:
    """받는 쪽 이름에 쓰는 짧은 팀 이름(``영업팀`` → ``영업``)."""
    label = notice_team_label(code)
    return label[:-1] if label.endswith("팀") and len(label) > 1 else label


def notice_team_codes(notice: Any) -> list[str]:
    """공지의 본사 팀 코드(정규화 · 중복 없음 · 순서 유지)."""
    out: list[str] = []
    for raw in getattr(notice, "audience_staff_teams", None) or []:
        code = normalize_team(raw)
        if code and code not in out:
            out.append(code)
    return out


def notice_org_ids(notice: Any) -> list[int]:
    """공지의 협력사 id(정수 · 중복 없음 · 순서 유지). 숫자가 아닌 값은 버린다."""
    out: list[int] = []
    for raw in getattr(notice, "audience_partner_org_ids", None) or []:
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        if value not in out:
            out.append(value)
    return out


def is_live(notice: Any, now: Optional[datetime.datetime] = None) -> bool:
    """게시 중인가(지우지 않음 · 시작 지남 · 끝 안 지남). ``now`` 는 UTC naive."""
    if notice is None or getattr(notice, "deleted_at", None) is not None:
        return False
    now = now or now_utc_naive()
    starts_at = getattr(notice, "starts_at", None)
    ends_at = getattr(notice, "ends_at", None)
    if starts_at is not None and starts_at > now:
        return False
    if ends_at is not None and ends_at <= now:
        return False
    return True


def _account_on(user: Any) -> bool:
    """켜진 계정인가(꺼진 계정 · 가입 승인 대기는 받지 않는다)."""
    if user is None or getattr(user, "is_active", None) is False:
        return False
    status = getattr(user, "approval_status", None)
    return status in (None, "", "ACTIVE")


def user_matches(notice: Any, user: Any, org_active: bool) -> bool:
    """이 사람이 이 공지를 받는가(게시 기간은 보지 않는다 — :func:`is_live` 가 따로 본다).

    Args:
        notice: :class:`models.Notice`.
        user: :class:`models.User`.
        org_active: 협력사 직원이면 그 협력사가 켜져 있는가(본사 직원은 무시).
    """
    if notice is None or not _account_on(user):
        return False
    org_id = getattr(user, "partner_org_id", None)
    if org_id is None:
        if bool(getattr(notice, "audience_staff_all", False)):
            return True
        return normalize_team(getattr(user, "team", None)) in set(notice_team_codes(notice))
    if not org_active:
        return False
    if bool(getattr(notice, "audience_partner_all", False)):
        return True
    return int(org_id) in set(notice_org_ids(notice))


#: 협력사 직원이 보는 받는 쪽 이름 — 다른 회사 이름 · 본사 팀 구성은 보이지 않는다.
PARTNER_ONLY_LABEL = "협력사 공지"
PARTNER_WITH_STAFF_LABEL = "본사 · 협력사 공지"
