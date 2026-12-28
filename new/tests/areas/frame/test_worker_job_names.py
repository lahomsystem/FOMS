"""대기열에 이미 든 일은 작업 함수를 글자(``foms.services.jobs.tasks.<이름>``)로 찾고, 인자를 자리와 이름으로 넘긴다.

그래서 작업의 이름 · 매개변수 이름과 차례 · 기본값이 하나라도 달라지면, 배포 전에 큐에 든 일이 넘어진다.
"""

from __future__ import annotations

import inspect

import pytest

from foms.services.jobs import tasks

_NONE = inspect.Parameter.empty

#: 작업 이름 → (매개변수 이름, 기본값) 차례. 값을 바꿀 때는 큐에 남은 옛 일이 그대로 도는지부터 본다.
JOBS = {
    "create_thumbnail_for_attachment": (("attachment_id", _NONE), ("storage_key", _NONE)),
    "create_list_thumb_for_key": (("storage_key", _NONE), ("size", 320)),
    "create_part_thumb_for_key": (("storage_key", _NONE),),
    "convert_heic_attachment": (("attachment_id", _NONE), ("storage_key", _NONE)),
    "geocode_order_address": (("order_id", _NONE),),
    "process_channeltalk_inbound": (("event_log_id", _NONE),),
    "send_push_for_notification_task": (("notification_id", _NONE),),
    "run_naver_fulfillment_task": (
        ("link_id", _NONE), ("action", _NONE), ("actor_user_id", None), ("reason", None), ("detail", None),
        ("approve", False), ("product_order_ids", None)),
    "run_naver_refresh_task": (("link_id", _NONE), ("actor_user_id", None)),
    "run_naver_backfill_task": (("start_iso", _NONE), ("end_iso", _NONE), ("dry_run", False)),
    "run_naver_order_sync_task": (("dry_run", False),),
    "run_naver_settle_sync_task": (("actor_user_id", None), ("backfill_from", None), ("dry_run", False)),
    "run_brain_change_request_task": (("request_id", _NONE),),
}


@pytest.mark.parametrize("name", sorted(JOBS))
def test_큐에_든_일이_부르는_이름과_매개변수가_그대로다(name: str) -> None:
    job = getattr(tasks, name)
    parameters = inspect.signature(job).parameters.values()
    assert tuple((p.name, p.default) for p in parameters) == JOBS[name]
    assert {p.kind for p in parameters} == {inspect.Parameter.POSITIONAL_OR_KEYWORD}
    assert (job.__module__, job.__qualname__) == ("foms.services.jobs.tasks", name)


def test_작업_함수가_늘거나_줄면_위_표도_함께_고친다() -> None:
    public = {
        name for name, value in vars(tasks).items()
        if inspect.isfunction(value) and value.__module__ == tasks.__name__ and not name.startswith("_")
    }
    assert public == set(JOBS)
