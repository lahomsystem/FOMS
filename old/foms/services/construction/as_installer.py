"""AS 담당 기사님 계정 판정 — 한 곳 규칙(ASINST-01, 설계서 ``docs/specs/2026-12-16-as-installer-as-tab_SPEC.md`` §1).

* 칸 ``users.as_installer``(Boolean, NULL = 아님)는 관리자 화면의 'AS 담당' 체크 칸이다.
* 시공팀(``CONSTRUCTION``) 계정일 때만 뜻이 있다. 팀이 바뀌어도 칸 값이 남을 수 있으니
  읽는 쪽은 늘 :func:`account_as_installer` 를 거친다(반장 칸 ``production_lead`` 와 같은 꼴).
"""

from __future__ import annotations

from typing import Any, Optional

from foms.services.orders.order_mutation_policy import team_has_capability

AS_INSTALLER_TEAM = "CONSTRUCTION"


def team_can_be_as_installer(team: Optional[str]) -> bool:
    """팀이 AS 담당 칸을 가질 수 있는지(시공팀만)."""
    return bool(team) and team_has_capability(team, (AS_INSTALLER_TEAM,))


def as_installer_for_team(team: Optional[str], checked: bool) -> Optional[bool]:
    """저장할 AS 담당 칸 — 시공팀이고 체크했으면 참, 아니면 None(다른 팀이면 체크했어도 비운다).

    Args:
        team: 같이 저장할 팀 글.
        checked: 관리자 화면의 'AS 담당' 체크 칸이 켜졌는지.

    Returns:
        ``True`` 또는 None.
    """
    return True if checked and team_can_be_as_installer(team) else None


def stored_as_installer(user: Any) -> bool:
    """행에 적힌 AS 담당 칸이 참인지(팀은 안 본다 — 감사 스냅샷용)."""
    return getattr(user, "as_installer", None) is True


def account_as_installer(user: Any) -> bool:
    """계정이 AS 담당 기사님인지 — 시공팀이고 칸이 참(이미 읽은 행, 쿼리 0).

    Args:
        user: 사용자 객체. None 허용.

    Returns:
        시공팀 + AS 담당 칸 참이면 True.
    """
    return (
        user is not None
        and team_can_be_as_installer(getattr(user, "team", None))
        and stored_as_installer(user)
    )
