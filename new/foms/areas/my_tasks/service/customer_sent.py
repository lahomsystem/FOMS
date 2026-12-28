"""도면을 고객에게 보냈는지 한 줄로 말한다."""

from __future__ import annotations

import datetime
from typing import NamedTuple

from foms.areas.my_tasks.schemas import ConfirmState
from foms.areas.my_tasks.service.ages import begun
from foms.services.datetime_kst import md_hm
from foms.services.orders.drawing_customer_send_view import failed_text
from foms.services.orders.drawing_customer_sent_state import Send, SentState

__all__ = ["CustomerSent", "customer_sent"]


class CustomerSent(NamedTuple):
    """보낸 상태.

    Attributes:
        since: 며칠째인지 세기 시작하는 시각(UTC). 모르면 `None`.
        sub: 줄에 적는 글.
    """

    state: ConfirmState
    since: datetime.datetime | None
    sub: str


def customer_sent(sent: SentState, came_at: datetime.datetime | None) -> CustomerSent:
    """이번 도면을 고객에게 보냈는지 가른다. 여러 가지에 맞으면 먼저 적은 것이 이긴다.

    Args:
        came_at: 이번 도면이 영업에게 온 시각(UTC).
    """
    last = sent.latest_attempt
    if last is not None and sent.attempt_state == "unsure":
        warning = "보냈는지 확인되지 않았습니다. 고객에게 먼저 확인해 주세요."
        return CustomerSent("unsure", last.at, warning)
    if sent.sent is not None or sent.link_only_at is not None:
        return _reached(sent)
    if sent.earlier is not None:
        return CustomerSent("append", came_at, "추가로 온 도면은 아직 안 보냄")
    if sent.attempt_state == "failed":
        return CustomerSent("failed", came_at, _failure(last))
    return CustomerSent("unsent", came_at, "고객에게 아직 안 보냄")


def _reached(sent: SentState) -> CustomerSent:
    """보냈거나 링크를 만들었을 때. 둘 다 했으면 나중에 한 것을 말한다."""
    opened = _opened(sent)
    link_at = sent.link_only_at
    if sent.sent is not None and begun(sent.sent.at) >= begun(link_at):
        state: ConfirmState = "sent"
        since = sent.sent.at
        words = [f"{md_hm(since)} {sent.sent.channel}", opened or "링크 아직 안 열림"]
    else:
        state, since = "link", link_at
        words = [f"{md_hm(since)} 링크만 만듦", opened or "보냈는지는 기록되지 않음"]
    last = sent.latest_attempt
    if last is not None and sent.attempt_state == "failed" and begun(last.at) > begun(since):
        words.append(_failure(last))
    return CustomerSent(state, since, " · ".join(words))


def _opened(sent: SentState) -> str:
    """고객이 링크를 열었는지. 열지 않았으면 빈 글이다."""
    if sent.views:
        return f"링크 열림 {sent.views}번"
    return f"링크 열림 · 마지막 {md_hm(sent.last_viewed)}" if sent.last_viewed else ""


def _failure(attempt: Send | None) -> str:
    return failed_text(attempt, md_hm(attempt.at) if attempt is not None else None)
