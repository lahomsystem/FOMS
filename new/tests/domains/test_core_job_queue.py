"""대기열에 넣는 일의 꼴과, 대기열이 없거나 끊겼을 때의 답. 워커가 여기 적힌 이름과 값으로 일을 찾아 한다."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest

from foms.core import job_queue
from foms.core import jobs as door
from foms.services.jobs import queue as old_name

LOST = ConnectionError("끊김")
THUMB_OPTIONS = {"job_id": "thumb:ab", "job_timeout": "2m", "result_ttl": 600, "failure_ttl": 86400}
NAVER = "run_naver_fulfillment_task"

#: 함수, 넘기는 값, 워커가 받는 이름 · 값 · 옵션, 실패했을 때 로그에 적는 이름.
PUTS: list[tuple[str, tuple[Any, ...], dict[str, Any], str, tuple[Any, ...], dict[str, Any], str]] = [
    ("enqueue_thumbnail_generation", ("5", "a.jpg"), {}, "create_thumbnail_for_attachment", (5, "a.jpg"),
     {"job_timeout": "5m"}, "enqueue_thumbnail"),
    ("enqueue_heic_conversion", ("5", "a.heic"), {}, "convert_heic_attachment", (5, "a.heic"),
     {"job_timeout": "5m"}, "enqueue_heic_conversion"),
    ("enqueue_geocode_order_address", ("5",), {}, "geocode_order_address", (5,),
     {"job_timeout": "2m"}, "enqueue_geocode_order_address"),
    ("enqueue_channeltalk_inbound", ("5",), {}, "process_channeltalk_inbound", ("5",),
     {"job_timeout": "5m"}, "enqueue_channeltalk_inbound"),
    ("enqueue_naver_fulfillment", ("5", "ship", 9), {}, NAVER, (5, "ship", 9),
     {"job_timeout": "5m"}, "enqueue_naver_fulfillment"),
    ("enqueue_naver_refresh", ("5", 9), {}, "run_naver_refresh_task", (5, 9),
     {"job_timeout": "5m"}, "enqueue_naver_refresh"),
    ("enqueue_naver_cancel", ("5", "WHY", "글", 9), {}, NAVER, (5, "cancel", 9),
     {"reason": "WHY", "detail": "글", "job_timeout": "5m"}, "enqueue_naver_cancel"),
    ("enqueue_naver_cancel", (5, "WHY"), {"product_order_ids": ()}, NAVER, (5, "cancel", None),
     {"reason": "WHY", "detail": None, "product_order_ids": [], "job_timeout": "5m"}, "enqueue_naver_cancel"),
    ("enqueue_naver_return", ("5", "WHY", "글", 9), {}, NAVER, (5, "return", 9),
     {"reason": "WHY", "detail": "글", "approve": False, "job_timeout": "5m"}, "enqueue_naver_return"),
    ("enqueue_naver_return", (5, "WHY"), {"approve": 1, "product_order_ids": ("1", "2")}, NAVER, (5, "return", None),
     {"reason": "WHY", "detail": None, "approve": True, "product_order_ids": ["1", "2"], "job_timeout": "5m"},
     "enqueue_naver_return"),
    ("enqueue_naver_return_reject", ("5", "문장", 9), {}, NAVER, (5, "return-reject", 9),
     {"reason": "문장", "job_timeout": "5m"}, "enqueue_naver_return_reject"),
    ("enqueue_naver_cancel_approve", ("5", 9), {}, NAVER, (5, "cancel-approve", 9),
     {"job_timeout": "5m"}, "enqueue_naver_cancel_approve"),
    ("enqueue_naver_return_approve", ("5", 9), {}, NAVER, (5, "return-approve", 9),
     {"job_timeout": "5m"}, "enqueue_naver_return_approve"),
    ("enqueue_naver_backfill", ("2026-01-01", "2026-01-02", 1), {}, "run_naver_backfill_task",
     ("2026-01-01", "2026-01-02", True), {"job_timeout": "2h"}, "enqueue_naver_backfill"),
    ("enqueue_naver_order_sync", (1,), {}, "run_naver_order_sync_task", (True,),
     {"job_timeout": "10m"}, "enqueue_naver_order_sync"),
]


class FakeQueue:
    """부른 차례를 적는 대기열. ``broken`` 에 적은 이름을 부르면 끊긴다."""

    def __init__(self, *broken: str, locked: bool = False) -> None:
        self.connection = self
        self.broken, self.locked = broken, locked
        self.did: list[tuple[Any, ...]] = []

    def _do(self, name: str, *args: Any, **options: Any) -> None:
        self.did.append((name, args, options))
        if name in self.broken:
            raise LOST

    def enqueue(self, *args: Any, **options: Any) -> None:
        self._do("enqueue", *args, **options)

    def set(self, *args: Any, **options: Any) -> bool | None:
        self._do("set", *args, **options)
        return None if self.locked else True

    def delete(self, *args: Any) -> None:
        self._do("delete", *args)

    def ping(self) -> None:
        self._do("ping")


@pytest.fixture
def use(monkeypatch: pytest.MonkeyPatch) -> Callable[..., FakeQueue]:
    """이 대기열에 붙어 있는 것으로 만든다."""
    def _use(*broken: str, locked: bool = False) -> FakeQueue:
        fake = FakeQueue(*broken, locked=locked)
        monkeypatch.setattr(job_queue, "_rq_queue", fake)
        monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1")
        return fake

    return _use


@pytest.fixture
def no_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(job_queue, "_rq_queue", None)
    monkeypatch.delenv("REDIS_URL", raising=False)


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> Callable[[], list[tuple[str, str, bool]]]:
    """남긴 로그의 등급과 글, 오류가 난 자리까지 적었는지."""
    caplog.set_level(logging.DEBUG, logger="foms.services.jobs.queue")
    return lambda: [(one.levelname, one.getMessage(), bool(one.exc_info)) for one in caplog.records
                    if one.name == "foms.services.jobs.queue"]


def test_old_name_is_the_same_module(monkeypatch: pytest.MonkeyPatch) -> None:
    """몸이 두 벌이면, 옛 이름에 가짜 대기열을 끼워도 진짜 대기열에 일이 들어간다."""
    assert old_name is job_queue
    monkeypatch.setattr("foms.services.jobs.queue.get_rq_runtime_status", lambda: {"state": "시험"})
    assert door.get_rq_runtime_status() == {"state": "시험"}


@pytest.mark.parametrize("function, args, named, task, sent, options, _label", PUTS)
def test_worker_gets_this_task(use: Callable[..., FakeQueue], function: str, args: Any, named: Any, task: str,
                               sent: Any, options: Any, _label: str) -> None:
    fake = use()
    assert getattr(job_queue, function)(*args, **named) is True
    assert fake.did == [("enqueue", (f"foms.services.jobs.tasks.{task}", *sent), options)]
    assert [type(one) for one in fake.did[0][1][1:]] == [type(one) for one in sent]


@pytest.mark.parametrize("function, args, named, _task, _sent, _options, label", PUTS)
def test_lost_redis_is_logged_and_answered_false(use: Callable[..., FakeQueue], logs: Any, function: str, args: Any,
                                                 named: Any, _task: str, _sent: Any, _options: Any, label: str) -> None:
    use("enqueue")
    assert getattr(job_queue, function)(*args, **named) is False
    assert logs() == [("ERROR", f"[RQ] {label} error: 끊김", True)]


@pytest.mark.usefixtures("no_queue")
@pytest.mark.parametrize("function, args, named", [(put[0], put[1], put[2]) for put in PUTS])
def test_without_queue_nothing_is_done(logs: Any, function: str, args: Any, named: Any) -> None:
    assert getattr(job_queue, function)(*args, **named) is False
    assert logs() == []


def test_value_that_is_not_a_number_is_logged(use: Callable[..., FakeQueue], logs: Any) -> None:
    fake = use()
    assert job_queue.enqueue_naver_refresh("줄") is False  # type: ignore[arg-type]
    assert fake.did == []
    assert logs() == [("ERROR", "[RQ] enqueue_naver_refresh error: invalid literal for int() with base 10: '줄'", True)]


@pytest.mark.parametrize("function", ["enqueue_naver_cancel", "enqueue_naver_return"])
def test_wrong_product_orders_are_not_hidden(use: Callable[..., FakeQueue], logs: Any, function: str) -> None:
    """고른 상품이 목록이 아니면 부른 쪽 잘못이라 예외가 그대로 올라간다."""
    use()
    with pytest.raises(TypeError):
        getattr(job_queue, function)(5, "WHY", product_order_ids=7)
    assert logs() == []


THUMBS = [("list", {}, ("k",)), ("list", {"size": "320"}, ("k",)), ("list", {"size": "640"}, ("k", 640)), ("part", {}, ("k",))]


def _ask_thumb(kind: str, **more: Any) -> str:
    return getattr(job_queue, f"enqueue_{kind}_thumb_generation")("k", job_id="thumb:ab", lock_seconds="60", **more)


@pytest.mark.parametrize("kind, more, sent", THUMBS)
def test_picture_is_asked_once(use: Callable[..., FakeQueue], kind: str, more: Any, sent: Any) -> None:
    lock = ("set", ("foms:thumb:ab:lock", "1"), {"nx": True, "ex": 60})
    fake = use()
    assert _ask_thumb(kind, **more) == "queued"
    assert fake.did == [
        lock, ("enqueue", (f"foms.services.jobs.tasks.create_{kind}_thumb_for_key", *sent), THUMB_OPTIONS)]
    fake = use(locked=True)
    assert _ask_thumb(kind, **more) == "duplicate"
    assert fake.did == [lock]


@pytest.mark.parametrize("kind", ["list", "part"])
@pytest.mark.parametrize("broken, did, said", [
    (("set",), ["set"], [("WARNING", "[RQ] {} thumb lock failed: 끊김", False)]),
    (("enqueue",), ["set", "enqueue", "delete"], [("ERROR", "[RQ] enqueue_{}_thumb_generation error: 끊김", True)]),
    (("enqueue", "delete"), ["set", "enqueue", "delete"],
     [("ERROR", "[RQ] enqueue_{}_thumb_generation error: 끊김", True),
      ("WARNING", "[RQ] {} thumb lock release failed: 끊김", False)]),
])
def test_picture_that_could_not_be_asked_is_unlocked(use: Callable[..., FakeQueue], logs: Any, kind: str, broken: Any,
                                                     did: Any, said: Any) -> None:
    fake = use(*broken)
    assert _ask_thumb(kind) == "unavailable"
    assert [one[0] for one in fake.did] == did
    assert logs() == [(level, text.format(kind), where) for level, text, where in said]


def test_part_picture_lock_is_released(use: Callable[..., FakeQueue], logs: Any) -> None:
    fake = use()
    assert job_queue.release_part_thumb_lock("thumb:ab") is True
    assert fake.did == [("delete", ("foms:thumb:ab:lock",), {})]
    use("delete")
    assert job_queue.release_part_thumb_lock("thumb:ab") is False
    assert logs() == [("WARNING", "[RQ] part thumb lock release failed: 끊김", False)]


@pytest.mark.usefixtures("no_queue")
def test_picture_and_settlement_say_unavailable_without_queue() -> None:
    assert [_ask_thumb("list"), _ask_thumb("part"), job_queue.enqueue_naver_settle_sync()] == ["unavailable"] * 3
    assert job_queue.release_part_thumb_lock("thumb:ab") is False


def _settle_job(monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    """이미 넣어 둔 정산 동기화의 상태. 예외를 주면 물어볼 때 그 예외가 난다."""
    class Job:
        @staticmethod
        def fetch(job_id: str, connection: Any) -> Any:
            assert job_id == "naver_settle_sync"
            if isinstance(answer, Exception):
                raise answer
            return Job()

        def get_status(self, refresh: bool) -> Any:
            assert refresh
            return answer

    monkeypatch.setattr("rq.job.Job", Job)


@pytest.mark.parametrize("status", ["queued", "started", "deferred", "scheduled"])
def test_settlement_is_not_put_twice(use: Callable[..., FakeQueue], logs: Any, monkeypatch: pytest.MonkeyPatch,
                                     status: str) -> None:
    fake = use()
    _settle_job(monkeypatch, status)
    assert job_queue.enqueue_naver_settle_sync(9) == "duplicate"
    assert fake.did == []
    assert logs() == [("INFO", "[RQ] 정산 동기화가 이미 큐에 있다 — 중복 enqueue 하지 않는다", False)]


@pytest.mark.parametrize("status", ["finished", "failed", None, "gone", LOST])
def test_settlement_is_put_when_none_is_running(use: Callable[..., FakeQueue], logs: Any,
                                                monkeypatch: pytest.MonkeyPatch, status: Any) -> None:
    from rq.exceptions import NoSuchJobError

    fake = use()
    _settle_job(monkeypatch, NoSuchJobError() if status == "gone" else status)
    assert job_queue.enqueue_naver_settle_sync(9, backfill_from="", dry_run=1) == "queued"  # type: ignore[arg-type]
    assert fake.did == [("enqueue", ("foms.services.jobs.tasks.run_naver_settle_sync_task", 9, None, True),
                         {"job_id": "naver_settle_sync", "job_timeout": "2h"})]
    assert logs() == ([("WARNING", "[RQ] settle sync dedupe check failed: 끊김", True)] if status is LOST else [])


def test_settlement_that_could_not_be_put_is_unavailable(use: Callable[..., FakeQueue], logs: Any,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    use("enqueue")
    _settle_job(monkeypatch, "finished")
    assert job_queue.enqueue_naver_settle_sync(backfill_from="2026-01-01") == "unavailable"
    assert logs() == [("ERROR", "[RQ] enqueue_naver_settle_sync error: 끊김", True)]


def test_queue_is_made_once(monkeypatch: pytest.MonkeyPatch, logs: Any) -> None:
    """주소가 잘못돼 못 만들었으면 다음에 다시 만들어 본다."""
    monkeypatch.setattr(job_queue, "_rq_queue", None)
    monkeypatch.setenv("REDIS_URL", "이상한 주소")
    assert job_queue.get_rq_queue() is None
    assert [(level, where) for level, _text, where in logs()] == [("WARNING", True)]
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1")
    made = job_queue.get_rq_queue()
    assert made.name == "default"
    waits = made.connection.connection_pool.connection_kwargs
    assert (waits["socket_connect_timeout"], waits["socket_timeout"]) == (2, 2)
    assert job_queue.get_rq_queue() is made


def test_no_queue_means_surely_no_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    """대기열을 쓰지 않을 때의 0대는 못 센 것이 아니다."""
    monkeypatch.setattr(job_queue, "_rq_queue", None)
    monkeypatch.delenv("REDIS_URL", raising=False)
    assert job_queue._probe_rq_workers() == (0, True)


@pytest.mark.parametrize("count, every, answer, warned", [
    (2, None, (2, True), 0), (LOST, ["하나"], (1, True), 1), (LOST, LOST, (0, False), 2)])
def test_workers_are_counted_again_another_way(use: Callable[..., FakeQueue], logs: Any, count: Any, every: Any,
                                               monkeypatch: pytest.MonkeyPatch, answer: Any, warned: int) -> None:
    def give(value: Any) -> Callable[..., Any]:
        def ask(*, connection: Any, queue: Any) -> Any:
            if isinstance(value, Exception):
                raise value
            return value

        return ask

    use()
    monkeypatch.setattr("rq.Worker.count", give(count))
    monkeypatch.setattr("rq.Worker.all", give(every))
    assert job_queue.get_rq_worker_count() == answer[0]
    assert logs() == [("WARNING", f"[RQ] Worker.{way} failed: 끊김", True) for way in ("count", "all fallback")][:warned]
    assert job_queue.get_rq_runtime_status() == {
        "state": "reachable", "worker_count": answer[0], "worker_count_known": answer[1]}


def test_state_of_the_queue(use: Callable[..., FakeQueue], logs: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    none = {"worker_count": 0, "worker_count_known": True}
    use("ping")
    assert job_queue.get_rq_runtime_status() == {"state": "unreachable", **none}
    assert logs() == [("WARNING", "[RQ] ping failed: 끊김", True)]
    monkeypatch.setattr(job_queue, "get_rq_queue", lambda: None)
    assert job_queue.get_rq_runtime_status() == {"state": "unreachable", **none}
    monkeypatch.delenv("REDIS_URL")
    assert job_queue.get_rq_runtime_status() == {"state": "disabled", **none}
