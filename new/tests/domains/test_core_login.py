"""로그인 잠금 · 잠금에 쓰는 열쇠 · 비밀번호 규칙을 맡은 foms/core/login 을 확인한다."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest
from flask import Flask
from limits.storage import MemoryStorage

from foms.core.login import lock_state, lockout
from models import AuthRateKeyState

_HOME = "203.0.113.5"
#: ``Hong`` 을 해시한 앞 16자와, 계정마다 셀 때 쓰는 ``hong`` 을 해시한 앞 16자.
_AS_TYPED = "530ef54ff28cc106"
_AS_ACCOUNT = "9c2364ba04c712fb"
_PAIR_FAIL = f"foms-login:{_AS_TYPED}:{_HOME}:fail"
_PAIR_LOCK = f"foms-login:{_AS_TYPED}:{_HOME}:lock"
_ACCOUNT_FAIL = f"foms-login-acct:{_AS_ACCOUNT}:fail"
_ACCOUNT_LOCK = f"foms-login-acct:{_AS_ACCOUNT}:lock"


class _Clock:
    """저장소가 보는 시계. 손으로만 간다."""

    def __init__(self) -> None:
        self.now = 1_000_000.0

    def time(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch):
    clock = _Clock()
    monkeypatch.setattr("limits.storage.memory.time", clock)
    for name in (
        "FOMS_LOGIN_LOCKOUT_THRESHOLD",
        "FOMS_LOGIN_ACCOUNT_LOCKOUT_THRESHOLD",
        "FOMS_LOGIN_LOCKOUT_WINDOW_SECONDS",
        "FOMS_LOGIN_LOCKOUT_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)
    return clock


@pytest.fixture
def storage(clock):
    return MemoryStorage()


@pytest.fixture
def come_from(storage):
    """손님 주소를 정해 요청 하나를 연다."""
    box = Flask(__name__)
    limiter = type("Limiter", (), {"storage": storage})()
    box.extensions["limiter"] = {limiter}
    return lambda address=_HOME: box.test_request_context("/login", environ_base={"REMOTE_ADDR": address})


def _fail(come_from, username="Hong", address=_HOME) -> str | None:
    with come_from(address):
        return lockout.register_login_failure(username)


def _locked(come_from, username="Hong", address=_HOME) -> bool:
    with come_from(address):
        return lockout.is_login_locked(username)


def _kept(storage, clock) -> dict[str, tuple[int, int]]:
    """저장소에 남은 것. 이름마다 (값, 남은 초)다."""
    return {
        key: (int(count), round(storage.expirations[key] - clock.now))
        for key, count in storage.storage.items()
        if storage.expirations.get(key, 0) > clock.now
    }


def test_the_eighth_wrong_password_locks_for_fifteen_minutes(come_from, storage, clock):
    assert [_fail(come_from) for _ in range(7)] == [None] * 7
    assert not _locked(come_from)
    assert _kept(storage, clock) == {_PAIR_FAIL: (7, 900), _ACCOUNT_FAIL: (7, 900)}
    assert _fail(come_from) == "pair"
    assert _locked(come_from)
    # 횟수는 지우고 잠금 표시만 남긴다. 계정 쪽 횟수는 그대로 이어서 센다.
    assert _kept(storage, clock) == {_PAIR_LOCK: (1, 900), _ACCOUNT_FAIL: (8, 900)}
    clock.now += 899
    assert _locked(come_from)
    clock.now += 2
    assert not _locked(come_from)
    assert [_fail(come_from) for _ in range(8)] == [None] * 7 + ["pair"]


def test_a_lock_here_does_not_lock_the_next_person(come_from):
    for _ in range(8):
        _fail(come_from)
    assert _locked(come_from)
    assert not _locked(come_from, address="203.0.113.6")
    assert not _locked(come_from, username="Kim")
    assert not _locked(come_from, username="hong")


def test_the_twentieth_wrong_password_locks_the_account_everywhere(come_from, storage, clock):
    """주소를 바꿔 가며 틀려도 스무 번째에는 어디서나 잠긴다. 글자를 조금 다르게 써도 같은 계정으로 센다."""
    spellings = ["Hong", "hong", " HONG ", "\uff28ong"]
    answers = [_fail(come_from, spellings[turn % 4], f"203.0.113.{turn + 10}") for turn in range(20)]
    assert answers == [None] * 19 + ["account"]
    assert _locked(come_from, address="198.51.100.1")
    kept = _kept(storage, clock)
    assert kept[_ACCOUNT_LOCK] == (1, 900)
    assert _ACCOUNT_FAIL not in kept
    clock.now += 901
    assert not _locked(come_from, address="198.51.100.1")


def test_the_count_starts_over_after_fifteen_minutes(come_from, clock):
    """횟수를 모으는 시간은 처음 틀린 때부터 잰다. 틀릴 때마다 늘어나지 않는다."""
    for _ in range(7):
        _fail(come_from)
        clock.now += 120
    clock.now += 61
    assert _fail(come_from) is None
    assert not _locked(come_from)


@pytest.mark.parametrize("kept", [_PAIR_LOCK, _ACCOUNT_LOCK])
def test_someone_locked_by_the_old_code_stays_locked(come_from, storage, kept):
    """옛 코드로 잠긴 사람은 새 코드에서도 잠겨 있고, 되돌려도 마찬가지다. 저장소에 적는 이름이 같아야 그렇다."""
    storage.incr(kept, 900)
    assert _locked(come_from)


def test_logging_in_clears_the_counts_but_not_the_account_lock(come_from, storage, clock):
    for key in (_PAIR_FAIL, _PAIR_LOCK, _ACCOUNT_FAIL, _ACCOUNT_LOCK):
        storage.incr(key, 900)
    with come_from():
        lockout.clear_login_failures("Hong")
    assert _kept(storage, clock) == {_ACCOUNT_LOCK: (1, 900)}


@pytest.mark.parametrize(
    ("raw", "threshold"), [("3", 3), (" 4 ", 4), ("0", 1), ("-2", 1), ("abc", 8), ("", 8), ("  ", 8)]
)
def test_the_number_of_tries_can_be_changed_from_outside(come_from, monkeypatch, raw, threshold):
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_THRESHOLD", raw)
    assert [_fail(come_from) for _ in range(threshold)] == [None] * (threshold - 1) + ["pair"]


def test_the_other_three_numbers_can_be_changed_too(come_from, storage, clock, monkeypatch):
    monkeypatch.setenv("FOMS_LOGIN_ACCOUNT_LOCKOUT_THRESHOLD", "2")
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_WINDOW_SECONDS", "50")
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_SECONDS", "70")
    assert _fail(come_from) is None
    assert _kept(storage, clock) == {_PAIR_FAIL: (1, 50), _ACCOUNT_FAIL: (1, 50)}
    assert _fail(come_from) == "account"
    assert _kept(storage, clock) == {_PAIR_FAIL: (2, 50), _ACCOUNT_LOCK: (1, 70)}


# --------------------------------------------------------------------------
# 잠금에 쓰는 열쇠의 상태
# --------------------------------------------------------------------------
_NOW = datetime(2026, 1, 5, 9, 0)


class _OneRow:
    """상태 줄 하나만 든 DB 흉내. 잠그고 읽었는지도 적어 둔다."""

    def __init__(self, row):
        self.row, self.locked, self.flushed = row, 0, 0

    def query(self, _model):
        return self

    def filter(self, *_conditions):
        return self

    def with_for_update(self):
        self.locked += 1
        return self

    def one_or_none(self):
        return self.row

    def flush(self):
        self.flushed += 1


def _envelope(key_id: str) -> str:
    return json.dumps({"key_id": key_id, "box": "x"})


def _slots(row) -> dict[str, object]:
    names = [column.name for column in AuthRateKeyState.__table__.columns]
    return {name: getattr(row, name) for name in names}


def _row(**values):
    return AuthRateKeyState(id=1, version=5, generation=3, **values)


_ACTIVE = {"active_key_id": "one", "active_key_ciphertext": _envelope("one")}
_PENDING = {"pending_key_id": "two", "pending_key_ciphertext": _envelope("two")}
_PREVIOUS = {"previous_key_id": "zero", "previous_key_ciphertext": _envelope("zero")}
_NEW_KEY = {**_PENDING, "prepared_key_artifact_sha256": "paper"}
_ROLLOUT = {"prepared_rollout_artifact_sha256": "rollout"}


@pytest.mark.parametrize(
    ("step", "before", "given", "changed"),
    [
        (
            "bootstrap_prepare",
            {"mode": "EMPTY"},
            _NEW_KEY,
            {"mode": "READY", "generation": 1, "prepared_at": _NOW, **_NEW_KEY},
        ),
        (
            "bootstrap_activate",
            {"mode": "READY", **_PENDING},
            _ROLLOUT,
            {
                "mode": "ACTIVE",
                "active_key_id": "two",
                "active_key_ciphertext": _envelope("two"),
                "pending_key_id": None,
                "pending_key_ciphertext": None,
                "activated_at": _NOW,
                **_ROLLOUT,
            },
        ),
        (
            "rotation_prepare",
            {"mode": "ACTIVE", **_ACTIVE},
            _NEW_KEY,
            {"mode": "ROTATION_READY", "generation": 4, "prepared_at": _NOW, **_NEW_KEY},
        ),
        (
            "rotation_activate",
            {"mode": "ROTATION_READY", **_ACTIVE, **_PENDING},
            {**_ROLLOUT, "grace_seconds": 60},
            {
                "mode": "ROTATING",
                "previous_key_id": "one",
                "previous_key_ciphertext": _envelope("one"),
                "previous_not_after": _NOW + timedelta(seconds=60),
                "active_key_id": "two",
                "active_key_ciphertext": _envelope("two"),
                "pending_key_id": None,
                "pending_key_ciphertext": None,
                "activated_at": _NOW,
                **_ROLLOUT,
            },
        ),
        (
            "rotation_finalize",
            {"mode": "ROTATING", **_ACTIVE, **_PREVIOUS, "previous_not_after": _NOW},
            _ROLLOUT,
            {
                "mode": "ACTIVE",
                "previous_key_id": None,
                "previous_key_ciphertext": None,
                "previous_not_after": None,
                **_ROLLOUT,
            },
        ),
    ],
)
def test_each_step_changes_only_its_own_slots(step, before, given, changed):
    row = _row(**before)
    want = {**_slots(row), **changed, "version": 6, "updated_at": _NOW, "updated_by_admin_user_id": 9}
    db = _OneRow(row)
    answer = getattr(lock_state, step)(db, expected_version=5, updated_by_admin_user_id=9, now=_NOW, **given)
    assert _slots(row) == want
    assert (db.locked, db.flushed) == (1, 1)
    # 승인 기록에는 이 글의 해시가 남는다. 칸의 차례와 띄어쓰기까지 같아야 한다.
    told = {name: want[name] for name in ("active_key_id", "generation", "mode")}
    told["operation"] = f"AUTH_RATE_{step.upper()}"
    told |= {name: want[name] for name in ("pending_key_id", "previous_key_id", "version")}
    assert answer.decode() == json.dumps(told, separators=(",", ":"))


@pytest.mark.parametrize(
    ("step", "before", "given", "said"),
    [
        ("bootstrap_prepare", {"mode": "READY"}, _NEW_KEY, "bootstrap prepare requires mode EMPTY (got READY)."),
        ("bootstrap_activate", {"mode": "ACTIVE"}, _ROLLOUT, "bootstrap activate requires mode READY (got ACTIVE)."),
        ("bootstrap_activate", {"mode": "READY"}, _ROLLOUT, "READY state has no pending key to activate."),
        ("rotation_prepare", {"mode": "EMPTY"}, _NEW_KEY, "rotation prepare requires mode ACTIVE (got EMPTY)."),
        (
            "rotation_prepare",
            {"mode": "ACTIVE", **_ACTIVE, **_PREVIOUS},
            _NEW_KEY,
            "rotation prepare requires empty previous/pending key slots.",
        ),
        (
            "rotation_activate",
            {"mode": "ACTIVE"},
            {**_ROLLOUT, "grace_seconds": 0},
            "rotation activate requires ROTATION_READY (got ACTIVE).",
        ),
        (
            "rotation_activate",
            {"mode": "ROTATION_READY", **_ACTIVE, **_PENDING},
            {**_ROLLOUT, "grace_seconds": -1},
            "grace_seconds must be non-negative.",
        ),
        (
            "rotation_activate",
            {"mode": "ROTATION_READY", **_PENDING},
            {**_ROLLOUT, "grace_seconds": 0},
            "rotation activate requires both active and pending keys.",
        ),
        (
            "rotation_finalize",
            {"mode": "ACTIVE", **_ACTIVE},
            _ROLLOUT,
            "rotation finalize requires mode ROTATING (got ACTIVE).",
        ),
        (
            "rotation_finalize",
            {"mode": "ROTATING", **_ACTIVE, **_PREVIOUS, "previous_not_after": _NOW + timedelta(seconds=1)},
            _ROLLOUT,
            "rotation finalize requires the previous deadline to have passed.",
        ),
        (
            "bootstrap_prepare",
            {"mode": "EMPTY"},
            {**_NEW_KEY, "pending_key_id": ""},
            "pending_key_id must be non-empty.",
        ),
        (
            "bootstrap_prepare",
            {"mode": "EMPTY"},
            {**_NEW_KEY, "pending_key_ciphertext": "bare key"},
            "pending_key_ciphertext must be a JSON envelope.",
        ),
        (
            "bootstrap_prepare",
            {"mode": "EMPTY"},
            {**_NEW_KEY, "pending_key_ciphertext": _envelope("other")},
            "pending_key_ciphertext envelope key_id must match pending_key_id.",
        ),
    ],
)
def test_a_refused_step_changes_nothing(step, before, given, said):
    row = _row(**before)
    kept = _slots(row)
    with pytest.raises(lock_state.AuthRateStateError) as refused:
        getattr(lock_state, step)(_OneRow(row), expected_version=5, updated_by_admin_user_id=9, now=_NOW, **given)
    assert str(refused.value) == said
    assert _slots(row) == kept


def test_a_step_stops_when_someone_changed_the_row_first():
    row = _row(mode="EMPTY")
    with pytest.raises(lock_state.AuthRateStateError) as refused:
        lock_state.bootstrap_prepare(_OneRow(row), expected_version=4, updated_by_admin_user_id=9, now=_NOW, **_NEW_KEY)
    assert str(refused.value) == "state version 5 != expected 4 (concurrent change)."
    assert row.mode == "EMPTY"


def test_a_missing_row_is_told_apart():
    for read in (lock_state.load_singleton_for_update, lock_state.read_state):
        with pytest.raises(lock_state.AuthRateStateError, match="singleton .* is missing"):
            read(_OneRow(None))
