"""기록 바탕이 한 벌인지. 옛 이름으로 불러도 새 자리의 그 모듈 · 그 값이 온다."""
from __future__ import annotations

import importlib
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from foms.core.records import audit, changes, labels, words
from foms.services import audit_message_display

MOVED = {
    "foms.services.audit_writer": "audit",
    "foms.services.security_log_writer": "security",
    "foms.services.error_logging": "errors",
    "foms.services.user_activity": "activity",
    "foms.services.orders.audit_order_context": "order_context",
    "foms.services.orders.order_action_audit": "order_action",
}


@pytest.mark.parametrize(("old", "new"), MOVED.items())
def test_old_name_is_the_same_module(old, new):
    """연결 · 기억 · 잠금이 두 벌로 갈리지 않는다. 옛 이름에 값을 넣으면 새 코드가 그 값을 본다."""
    assert importlib.import_module(old) is importlib.import_module(f"foms.core.records.{new}")


def test_old_words_are_the_same_objects():
    """기록 글은 파일 셋으로 갈렸다. 옛 이름으로 가져온 사전과 함수가 모두 새 자리의 것이다."""
    for name in audit_message_display.__all__:
        homes = [home for home in (labels, words, changes) if getattr(home, name, None) is getattr(audit_message_display, name)]
        assert homes, name


@pytest.fixture
def forgetful():
    """되풀이를 센 기억이 다른 시험과 섞이지 않게 앞뒤로 비운다."""
    audit.reset_dedupe_cache()
    yield
    audit.reset_dedupe_cache()


class _Connection:
    """닫았는지만 아는 가짜 DB 연결."""

    closed = 0

    def dispose(self) -> None:
        self.closed += 1


@pytest.fixture
def made(monkeypatch):
    """감사 기록이 새로 만든 연결들. 만드는 동안 다른 스레드가 끼어들 틈을 준다."""
    connections: list[_Connection] = []

    def make():
        time.sleep(0.05)
        connections.append(_Connection())
        return connections[-1]

    audit.reset_audit_engine()
    monkeypatch.setattr(audit, "_build_audit_engine", make)
    yield connections
    audit.reset_audit_engine()


def test_audit_connection_is_made_once(made):
    """여덟이 한꺼번에 처음 불러도 연결은 하나만 생기고 모두 그것을 받는다."""
    together = Barrier(8)

    def ask(_):
        together.wait(timeout=10)
        return audit.get_audit_engine()

    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(ask, range(8)))
    assert len(made) == 1
    assert all(one is made[0] for one in got)


def test_dropped_audit_connection_is_closed_and_made_again(made):
    first = audit.get_audit_engine()
    audit.reset_audit_engine()
    assert first.closed == 1
    assert audit.get_audit_engine() is not first
    assert len(made) == 2


def test_app_connection_is_never_closed(monkeypatch):
    """SQLite 에서는 앱의 연결을 함께 쓰므로, 감사 기록이 버려도 닫히면 안 된다."""
    import db

    shared = _Connection()
    audit.reset_audit_engine()
    monkeypatch.setattr(db, "engine", shared)
    monkeypatch.setattr(db, "DB_URL", "sqlite:///:memory:")
    assert audit.get_audit_engine() is shared
    audit.reset_audit_engine()
    assert shared.closed == 0


def test_repeated_refusals_become_one_line_with_a_count(forgetful, monkeypatch):
    """1분 안의 되풀이는 적지 않고, 1분이 지난 뒤 처음 온 것이 몇 번을 안 적었는지 함께 적는다."""
    written, now = [], [100.0]
    monkeypatch.setattr(audit, "_monotonic", lambda: now[0])
    monkeypatch.setattr(audit, "write_security_log_detached", lambda text, **rest: written.append((text, rest["detail"])) or True)

    def refuse(at, **who):
        now[0] = at
        return audit.record_access_denied("막음", endpoint="orders.edit", action="policy:X", **who)

    assert [refuse(at, user_id=7) for at in (100.0, 130.0, 159.9, 160.0)] == [True, False, False, True]
    assert refuse(160.0, ip="10.0.0.1") is True
    assert written == [("막음", None), ("막음 (억제 2회)", {"suppressed": 2}), ("막음", None)]


def test_memory_of_repeats_drops_the_longest_unused(forgetful, monkeypatch):
    monkeypatch.setattr(audit, "DEDUPE_CACHE_LIMIT", 2)
    monkeypatch.setattr(audit, "_monotonic", lambda: 0.0)
    monkeypatch.setattr(audit, "write_security_log_detached", lambda *_, **__: True)

    def refuse(user_id):
        return audit.record_access_denied("막음", user_id=user_id)

    assert [refuse(who) for who in (1, 2, 1, 3)] == [True, True, False, True]
    assert audit.dedupe_cache_size() == 2
    assert [refuse(1), refuse(2)] == [False, True]
    audit.reset_dedupe_cache()
    assert audit.dedupe_cache_size() == 0


@pytest.mark.parametrize(("order_id", "kept", "warned"), [
    (4183, {"order_id": 4183}, False), (0, {"order_id": 0}, False), (None, {}, False),
    ("4183", {}, True), (True, {}, True), (41.5, {}, True),
])
def test_file_record_keeps_only_whole_order_numbers(order_id, kept, warned, monkeypatch, caplog):
    """정수가 아닌 주문 번호는 저장을 통째로 실패시키므로 빼고 적는다."""
    written = []
    monkeypatch.setattr(audit, "write_access_log_detached", lambda action, **rest: written.append((action, rest)) or True)
    assert audit.record_file_access("FILE_DOWNLOAD", storage_key="orders/1/a.pdf", user_id=7, order_id=order_id)
    assert written == [("FILE_DOWNLOAD", {"user_id": 7, "ip": None, "user_agent": None,
                                         "additional_data": {"storage_key": "orders/1/a.pdf", **kept}})]
    assert [f"정수가 아니라 감사 payload 에서 제외했다: {order_id!r}" in line for line in caplog.messages] == [True] * warned


def test_second_look_at_a_file_is_counted_into_the_next_line(forgetful, monkeypatch):
    written, now = [], [0.0]
    monkeypatch.setattr(audit, "_monotonic", lambda: now[0])
    monkeypatch.setattr(audit, "write_access_log_detached", lambda _, **rest: written.append(rest["additional_data"]) or True)
    for now[0] in (0.0, 599.0, 600.0):
        audit.record_file_access("FILE_VIEW", storage_key="orders/1/a.jpg", user_id=7, dedupe_window_seconds=600)
    audit.record_file_access("FILE_VIEW", storage_key="orders/1/thumb_a.jpg", user_id=7)
    assert written == [{"storage_key": "orders/1/a.jpg"}, {"storage_key": "orders/1/a.jpg", "suppressed": 1}]


@pytest.mark.parametrize(("field", "value", "shown"), [
    ("measurement_completed", True, "완료"), ("measurement_completed", " FALSE ", "해제"),
    ("is_regional", "true", "예"), (None, False, "아니오"),
    (None, None, "(지움)"), ("notes", " None ", "(지움)"), ("notes", 0, "0"), ("notes", 1, "1"),
    ("status", "MEASURE", "실측"), ("status", "모르는 값", "모르는 값"),
])
def test_stored_value_is_shown_in_words(field, value, shown):
    assert words.format_value(field, value) == shown
