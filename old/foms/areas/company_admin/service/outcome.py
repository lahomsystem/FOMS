"""저장이 끝난 뒤 화면에 알릴 것."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NamedTuple

__all__ = ["Notice", "Outcome", "Refusal"]


class Notice(NamedTuple):
    """화면 위에 띄울 안내 한 줄."""

    text: str
    kind: Literal["success", "info", "warning", "error"]


@dataclass(frozen=True)
class Outcome:
    """저장을 시도한 결과.

    Attributes:
        notices: 띄울 차례대로 적은 안내.
        is_saved: 저장했으면 True 다.
        username: 이번에 바꾼 로그인 아이디. 바꾸지 않았으면 None 이다. 저장하지 못했어도 값이 있을 수 있다.
        notification_off: 다시 그릴 화면에 보일, 방금 끈 알림. None 이면 저장된 값을 보인다.
        menu_on: 다시 그릴 화면에 보일, 방금 켠 메뉴. None 이면 저장된 값을 보인다.
    """

    notices: tuple[Notice, ...]
    is_saved: bool = False
    username: str | None = None
    notification_off: frozenset[str] | None = None
    menu_on: frozenset[str] | None = None


class Refusal(Exception):
    """받은 값을 그대로 저장할 수 없다. 글은 화면에 그대로 보인다.

    Attributes:
        should_undo: 고치던 값을 버리고 DB 의 값으로 되돌려야 하면 True 다. 도면방을 잘못 적었을 때는
            False 라서, 함께 적은 다른 칸이 다시 뜬 화면에 남는다.
        notification_off: ``Outcome.notification_off`` 와 같다.
        menu_on: ``Outcome.menu_on`` 과 같다.
    """

    def __init__(
        self,
        message: str,
        *,
        should_undo: bool = False,
        notification_off: frozenset[str] | None = None,
        menu_on: frozenset[str] | None = None,
    ) -> None:
        super().__init__(message)
        self.should_undo = should_undo
        self.notification_off = notification_off
        self.menu_on = menu_on
