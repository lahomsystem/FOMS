"""foms/core 의 문이 옛 코드와 같은 것을 가리키는지 확인한다."""

from __future__ import annotations

import concurrent.futures
import inspect
import threading
from types import SimpleNamespace

import pytest

from foms.api import notifications as old_notifications
from foms.core import cache, channeltalk, files, jobs, notify, threads
from foms.services import (
    channel_client,
    channel_memo,
    channel_send,
    channel_token_cache,
    image_handoff,
    rum_aggregate,
    shipment_as_recommendation_cache,
    sidefx_outbox,
    sidefx_worker,
    storage,
    upload_cleanup,
)
from foms.services.common import dashboard_cache, fragment_revalidation, table_version_counter
from foms.services.cs_agent import image_preread, loop, read_budget, realtime
from foms.services.files import cpu_offload, list_thumb
from foms.services.integrations.naver_commerce import triage_count
from foms.services.jobs import queue
from foms.services.notifications import badge_cache, push_sender, realtime_notifications, recipients
from foms.services.orders import delete_retention

RENAMED = {"NAVER_SETTLE_JOB_ID": "_SETTLE_SYNC_JOB_ID"}
MADE_HERE = {"cache_name", "enqueue_named", "file_view_url", "file_download_url"}
OLD_HOMES = {
    cache: (dashboard_cache,),
    jobs: (queue, sidefx_outbox, cpu_offload),
    files: (storage, list_thumb),
    notify: (recipients, push_sender, realtime_notifications, badge_cache),
    threads: (threading, concurrent.futures),
}


@pytest.mark.parametrize(
    ("door", "name"),
    [(door, name) for door in OLD_HOMES for name in door.__all__
     if name not in MADE_HERE | {"resolve_notification_recipient_user_ids"}],
    ids=lambda value: value if isinstance(value, str) else value.__name__.rpartition(".")[2],
)
def test_door_gives_the_very_same_thing(door, name):
    old_name = RENAMED.get(name, name)
    olds = [getattr(home, old_name) for home in OLD_HOMES[door] if hasattr(home, old_name)]

    assert olds and all(getattr(door, name) is old for old in olds)


def test_every_enqueue_function_has_a_door():
    old = {name for name in vars(queue) if name.startswith("enqueue_")}

    assert old <= set(jobs.__all__)


def test_moved_recipient_function_is_the_same_code_as_the_old_one():
    moved, old = notify.resolve_notification_recipient_user_ids, old_notifications.resolve_notification_recipient_user_ids

    assert moved.__module__ == "foms.core.notify_people"
    assert inspect.getsource(moved) == inspect.getsource(old)


# --- cache_name -------------------------------------------------------------

@pytest.mark.parametrize(
    ("parts", "module", "constant"),
    [
        (("dashcache", "v1"), dashboard_cache, "CACHE_KEY_PREFIX"),
        (("fragver", "v1"), fragment_revalidation, "SHADOW_KEY_PREFIX"),
        (("tabver", "v1"), table_version_counter, "TABLE_VERSION_KEY_PREFIX"),
        (("rum", "v2"), rum_aggregate, "KEY_PREFIX"),
        (("asrec", "v2"), shipment_as_recommendation_cache, "KEY_PREFIX"),
        (("asrec-route", "v1"), shipment_as_recommendation_cache, "ROUTE_KEY_PREFIX"),
        (("cs", "chread", "v1"), read_budget, "_BUDGET_KEY_PREFIX"),
        (("cs_agent_loop",), loop, "LEADER_LOCK_KEY"),
        (("cs_agent_realtime",), realtime, "REALTIME_LOCK_KEY"),
        (("cs_agent_image_read",), image_preread, "PREREAD_LOCK_KEY"),
        (("upload_expiry_scan",), upload_cleanup, "_UPLOAD_EXPIRY_LOCK_KEY"),
        (("sidefx_expiry_scan",), sidefx_worker, "_EXPIRY_LOCK_KEY"),
        (("sidefx_retention_scan",), sidefx_worker, "_RETENTION_LOCK_KEY"),
        (("delete_retention_apply",), delete_retention, "_ADVISORY_LOCK_KEY"),
        # 옛 이름이 콜론으로 끝나는 머리말은 마지막 조각을 비워 적는다.
        (("channel_token", ""), channel_token_cache, "KEY_PREFIX"),
        (("image_handoff", ""), image_handoff, "KEY_PREFIX"),
        (("naver-triage-count", "v1", ""), triage_count, "SHARED_KEY_PREFIX"),
    ],
)
def test_cache_name_spells_the_old_name(parts, module, constant):
    assert cache.cache_name(*parts) == getattr(module, constant)


def test_cache_name_spells_the_lock_the_old_queue_releases(monkeypatch):
    deleted = []
    monkeypatch.setattr(queue, "get_rq_queue", lambda: SimpleNamespace(connection=SimpleNamespace(delete=deleted.append)))

    assert jobs.release_part_thumb_lock("part_thumb_1")
    assert deleted == [cache.cache_name("part_thumb_1", "lock")] == ["foms:part_thumb_1:lock"]


# --- enqueue_named ----------------------------------------------------------

def test_enqueue_named_hands_the_path_and_values_to_the_queue_unchanged(monkeypatch):
    seen = []
    monkeypatch.setattr(jobs, "get_rq_queue", lambda: SimpleNamespace(enqueue=lambda *a, **k: seen.append((a, k))))

    assert jobs.enqueue_named("foms.services.jobs.tasks.some_task", 7, "a", job_id="some_7", job_timeout="2m") is True
    assert seen == [(("foms.services.jobs.tasks.some_task", 7, "a"), {"job_id": "some_7", "job_timeout": "2m"})]


def test_enqueue_named_says_no_when_there_is_no_queue(monkeypatch):
    monkeypatch.setattr(jobs, "get_rq_queue", lambda: None)

    assert jobs.enqueue_named("some.task", 7) is False


def test_enqueue_named_says_no_and_hides_the_values_when_the_queue_breaks(monkeypatch, caplog):
    def broken(*_args, **_kwargs):
        raise ConnectionError("010-0000-0000")

    monkeypatch.setattr(jobs, "get_rq_queue", lambda: SimpleNamespace(enqueue=broken))

    assert jobs.enqueue_named("some.task", "010-0000-0000") is False
    assert "some.task" in caplog.text and "ConnectionError" in caplog.text
    assert "010-0000-0000" not in caplog.text


# --- channeltalk ------------------------------------------------------------

SENDERS = [
    ("is_configured", channel_client, "is_configured"),
    ("build_channel_bot_name", channel_client, "build_channel_bot_name"),
    ("send_group_message", channel_client, "send_group_message"),
    ("send_user_chat_message", channel_client, "send_user_chat_message"),
    ("send_user_chat_buttons", channel_client, "send_user_chat_buttons"),
    ("label_user_chat", channel_client, "label_user_chat"),
    ("open_api_headers", channel_client, "_open_api_headers"),
    ("send_public_bot_message", channel_send, "send_public_bot_message"),
    ("send_private_memo", channel_memo, "send_private_memo"),
]


@pytest.mark.parametrize(("name", "module", "old_name"), SENDERS, ids=[name for name, *_ in SENDERS])
def test_channeltalk_door_calls_whatever_sits_in_the_old_place_now(monkeypatch, name, module, old_name):
    sender = getattr(channeltalk, name)
    assert inspect.signature(sender) == inspect.signature(getattr(module, old_name))

    monkeypatch.setattr(module, old_name, lambda *args, **kwargs: (args, kwargs))

    assert sender("a", key="b") == (("a",), {"key": "b"})


def test_channeltalk_constants_are_the_old_ones():
    assert channeltalk.CHAT_ID is channel_send.CHAT_ID
    assert channeltalk.WAM_NAMES is channel_memo.WAM_NAMES
    assert channeltalk.PrivateOptionMissing is channel_memo.PrivateOptionMissing
    assert set(channeltalk.__all__) == {name for name, *_ in SENDERS} | {"CHAT_ID", "WAM_NAMES", "PrivateOptionMissing"}
