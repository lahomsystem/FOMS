"""한 번에 저장하고, 못 하면 되돌린 뒤 화면에 보일 까닭을 낸다."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.failure_reason import _failure_reason

__all__ = ["Refused", "saving"]

logger = logging.getLogger("foms.web.admin.naver_ingest")


class Refused(Exception):
    """요청을 받아 주지 않는다. ``error`` 는 화면에 보일 글, ``status`` 는 답의 상태 번호다."""

    def __init__(self, error: str, status: int = 400) -> None:
        super().__init__(error)
        self.error = error
        self.status = status


@contextmanager
def saving(db: Session, failure: str, *args: Any, known: tuple[type[Exception], ...] = ()) -> Iterator[None]:
    """안에서 한 일을 끝에 한 번 commit 한다. 중간에 실패하면 모두 되돌린다.

    Args:
        db: 저장할 세션.
        failure: 뜻밖의 실패를 로그에 남길 글. 마지막 ``%s`` 에 오류가 들어간다.
        args: ``failure`` 의 앞쪽 ``%s`` 에 넣을 값.
        known: 사람에게 보일 글을 이미 담고 있는 오류. 로그를 남기지 않고 그 글을 그대로 보여 준다.

    Raises:
        Refused: 저장하지 못했을 때(400).
    """
    try:
        yield
        db.commit()
    except known as exc:
        db.rollback()
        raise Refused(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — 어떤 실패든 되돌리고 까닭을 사람에게 보여 준다
        db.rollback()
        logger.warning(failure, *args, exc, exc_info=True)
        raise Refused(_failure_reason(exc)) from exc
