"""'내 할 일' 목록의 주소."""

from __future__ import annotations

from flask import Response

from foms.areas.my_tasks.routes.gate import for_readers
from foms.areas.my_tasks.service.board import my_tasks
from foms.core.answers import done
from foms.core.auth import current_user
from foms.core.clock import now_kst
from foms.core.db import get_db

__all__ = ["my_tasks_list"]


@for_readers
def my_tasks_list() -> Response:
    """로그인한 사람의 할 일과 일정을 답한다."""
    return done(my_tasks(get_db(), current_user(), now_kst()))
