"""네이버 다시 읽기를 대기열에 넣는다."""

from __future__ import annotations

from foms.core.jobs import enqueue_naver_refresh

#: 대기열에 하나도 못 넣었을 때 화면에 보이는 글.
QUEUE_DOWN = "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). 잠시 후 다시 시도하세요."


def queue_refreshes(link_ids: list[int], user_id: int | None) -> tuple[list[int], int]:
    """집마다 다시 읽는 일을 하나씩 넣는다. ``(정말 들어간 연결 줄 번호, 못 넣은 수)`` 를 준다."""
    queued = [link_id for link_id in link_ids if enqueue_naver_refresh(link_id, user_id)]
    return queued, len(link_ids) - len(queued)
