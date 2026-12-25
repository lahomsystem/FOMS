"""foms/core 의 문이 옛 코드와 같은 것을 가리키는지 확인한다."""

from __future__ import annotations

import concurrent.futures
import ast
import inspect
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
import redis.exceptions

from db import db_session
from foms.api import notifications as old_notifications
from foms.core import address, alimtalk, cache, channeltalk, files, jobs, notify, notify_people, threads
from foms.services import (
    channel_client,
    channel_memo,
    channel_send,
    channel_token_cache,
    image_handoff,
    kakao_alimtalk,
    kakao_alimtalk_construction,
    rum_aggregate,
    shipment_as_recommendation_cache,
    sidefx_outbox,
    sidefx_worker,
    storage,
    upload_cleanup,
)
from foms.services.common import address_converter, dashboard_cache, fragment_revalidation, table_version_counter
from foms.services.cs_agent import image_preread, loop, read_budget, realtime
from foms.services.files import cpu_offload, list_thumb
from foms.services.integrations.naver_commerce import triage_count
from foms.services.jobs import queue, tasks
from foms.services.notifications import badge_cache, push_sender, realtime_notifications, recipients
from foms.services.orders import delete_retention
from models import Order

RENAMED = {
    "NAVER_SETTLE_JOB_ID": "_SETTLE_SYNC_JOB_ID",
    "OPEN_API_BASE": "_OPEN_API_BASE",
    "ineligible_reason": "_ineligible_reason",
    "open_api_headers": "_open_api_headers",
    "valid_dates": "_valid_dates",
}
MADE_HERE = {
    "FOMSAddressConverter",
    "cache_name",
    "enqueue_named",
    "file_download_url",
    "file_view_url",
    "geocode_order_address",
    "open_api_get",
    "resolve_notification_recipient_user_ids",
}
OLD_HOMES = {
    address: (address_converter,),
    alimtalk: (kakao_alimtalk, kakao_alimtalk_construction),
    cache: (dashboard_cache, redis.exceptions),
    channeltalk: (channel_client, channel_memo, channel_send),
    jobs: (queue, sidefx_outbox, cpu_offload),
    files: (storage, list_thumb),
    notify: (recipients, push_sender, realtime_notifications, badge_cache),
    threads: (threading, concurrent.futures),
}


DOORS = [(door, name) for door in OLD_HOMES for name in door.__all__ if name not in MADE_HERE]
FUNCTIONS = [(door, name) for door, name in DOORS if door is not threads and inspect.isfunction(getattr(door, name))]
USED_BY_NOTIFY_PEOPLE = ("broad_recipient_ids", "manager_name_recipient_ids", "team_condition")


def label(value):
    return value if isinstance(value, str) else value.__name__.rpartition(".")[2]


@pytest.mark.parametrize(("door", "name"), [pair for pair in DOORS if pair not in FUNCTIONS], ids=label)
def test_door_gives_the_very_same_thing(door, name):
    old_name = RENAMED.get(name, name)
    olds = [getattr(home, old_name) for home in OLD_HOMES[door] if hasattr(home, old_name)]

    assert olds and all(getattr(door, name) is old for old in olds)


@pytest.mark.parametrize(
    ("door", "name"), [*FUNCTIONS, *((notify_people, name) for name in USED_BY_NOTIFY_PEOPLE)], ids=label,
)
def test_door_calls_whatever_sits_in_the_old_place_now(monkeypatch, door, name):
    old_name, through_door = RENAMED.get(name, name), getattr(door, name)
    homes = OLD_HOMES[notify if door is notify_people else door]
    home = next(home for home in homes if hasattr(home, old_name))
    assert inspect.signature(through_door) == inspect.signature(getattr(home, old_name))

    monkeypatch.setattr(home, old_name, lambda *args, **kwargs: (args, kwargs))

    assert through_door("a", key="b") == (("a",), {"key": "b"})


def test_every_enqueue_function_has_a_door():
    old = {name for name in vars(queue) if name.startswith("enqueue_")}

    assert old <= set(jobs.__all__)


def _code_only(function):
    """설명글과 주석을 뺀 코드. 새 파일은 설명글을 다시 쓴다."""
    parsed = ast.parse(inspect.getsource(function)).body[0]
    if ast.get_docstring(parsed) is not None:
        parsed.body = parsed.body[1:]
    return ast.dump(parsed)


def test_moved_recipient_function_is_the_same_code_as_the_old_one():
    moved, old = notify.resolve_notification_recipient_user_ids, old_notifications.resolve_notification_recipient_user_ids

    assert moved.__module__ == "foms.core.notify_people"
    assert _code_only(moved) == _code_only(old)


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


# --- address ----------------------------------------------------------------

def test_address_door_asks_the_fake_converter_and_never_the_map_service(monkeypatch):
    class FakeConverter:
        def convert_address(self, address):
            return 37.5, 127.0, f"가짜: {address}"

    monkeypatch.setattr(address_converter, "FOMSAddressConverter", FakeConverter)

    assert address.FOMSAddressConverter().convert_address("가짜시 가짜로 1") == (37.5, 127.0, "가짜: 가짜시 가짜로 1")


def test_a_method_faked_on_the_old_converter_is_faked_through_the_door(monkeypatch):
    monkeypatch.setattr(address_converter.FOMSAddressConverter, "convert_address", lambda _self, _address: "가짜")

    assert address.FOMSAddressConverter().convert_address("가짜시 가짜로 1") == "가짜"


def test_a_method_cannot_be_faked_on_the_door_by_mistake():
    """문에 끼운 가짜는 진짜 변환기를 막지 못한다. 끼워진 줄 알고 넘어가지 않게 그 자리에서 오류가 나야 한다."""
    assert not hasattr(address.FOMSAddressConverter, "convert_address")


def test_geocoding_door_runs_whatever_sits_in_the_old_place_now(monkeypatch):
    asked = []
    monkeypatch.setattr(tasks, "geocode_order_address", asked.append)

    address.geocode_order_address(7)

    assert asked == [7]


def test_loading_the_address_door_does_not_start_the_worker_setup():
    check = "import sys, foms.core.address; sys.exit('foms.services.jobs.tasks' in sys.modules)"
    root = Path(address.__file__).parents[2]

    assert subprocess.run([sys.executable, "-c", check], cwd=root, check=False).returncode == 0


# --- 바깥으로 나가는 문 --------------------------------------------------------

def test_one_fake_in_the_old_place_stops_both_reading_and_writing_channeltalk(monkeypatch):
    calls = []

    def fake(verb):
        return lambda url, **options: calls.append((verb, url, options)) or SimpleNamespace(status_code=200)

    monkeypatch.setattr(channel_client, "requests", SimpleNamespace(get=fake("get"), patch=fake("patch")))
    monkeypatch.setenv("CHANNEL_OPENAPI_KEY_LAHOM", "가짜")
    monkeypatch.setenv("CHANNEL_OPENAPI_SECRET_LAHOM", "가짜")

    answer = channeltalk.open_api_get(f"{channeltalk.OPEN_API_BASE}/open/user-chats", params={"limit": 1}, timeout=3)
    named = channeltalk.label_user_chat("LAHOM", user_chat_id="", user_id="u1", customer_name="합성손님", description="")

    assert answer.status_code == 200
    assert named["success"]
    assert calls[0] == ("get", "https://api.channel.io/open/user-chats", {"params": {"limit": 1}, "timeout": 3})
    assert [(verb, url) for verb, url, _ in calls[1:]] == [("patch", "https://api.channel.io/open/users/u1")]


@pytest.fixture
def sent(monkeypatch):
    """알림톡을 보내는 맨 끝 한 자리만 가짜로 바꾸고, 보낼 수 있는 설정을 지어 넣는다. 나갈 뻔한 것을 모아 준다."""
    messages = []
    monkeypatch.setattr(kakao_alimtalk, "_solapi_send", lambda **message: messages.append(message) or "가짜-1")
    for name in ("API_KEY", "API_SECRET", "SENDER_PHONE", "PF_ID_LAHOM", "TEMPLATE_MEASURE_ID_LAHOM", "TEMPLATE_CONSTRUCTION_ID_LAHOM"):
        monkeypatch.setenv(f"SOLAPI_{name}", "가짜")
    monkeypatch.setenv("FOMS_GRAFT_CONSTRUCTION_ALIMTALK_ENABLED", "1")
    return messages


def order_document():
    return {
        "parties": {"orderer": {"name": "라홈"}, "customer": {"name": "합성손님", "phone": "010-0000-0001"}},
        "schedule": {"measurement": {"date": "2030-01-02", "time": "3시"}, "construction": {"date": "2030-02-03"}},
    }


def test_faking_the_last_step_stops_an_alimtalk_sent_through_the_door(sent):
    result = alimtalk.send_alimtalk_for_sd(order_document(), sent_by=1, dedupe_key="가짜")

    assert result == {"sent": True, "error": None, "message_id": "가짜-1"}
    assert [message["to"] for message in sent] == ["01000000001"]


@pytest.mark.usefixtures("app")
def test_faking_the_last_step_stops_a_construction_notice_sent_through_the_door(sent):
    order = Order(
        received_date="2030-01-01", customer_name="합성손님", phone="010-0000-0001", address="가짜시 가짜로 1",
        product="합성 품목", status="PRODUCTION", is_erp_order=True, structured_data=order_document(),
    )
    db_session.add(order)
    db_session.commit()

    result = alimtalk.send_construction_alimtalk(order.id, manual_by=None, dedupe_key="가짜")

    assert result == {"sent": True, "error": None}
    assert [message["to"] for message in sent] == ["01000000001"]
