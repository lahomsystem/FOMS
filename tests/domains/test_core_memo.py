"""foms/core/memo.py 가 옛 코드의 기억과 같은 때에 기억하고 같은 때에 잊는지 확인한다."""

from __future__ import annotations

import math
import threading
import weakref
from collections import OrderedDict
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from flask import Flask

from foms.core import memo
from foms.core.company import company_id
from foms.core.memo import TimedMemo, once_per_request


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(at=1000.0)
    monkeypatch.setattr(memo, "time", SimpleNamespace(monotonic=lambda: now.at))
    return now


@contextmanager
def as_company(number):
    token = company_id.set(number)
    try:
        yield
    finally:
        company_id.reset(token)


def counting(*answers):
    """부를 때마다 다음 답을 주는 계산. 예외를 넣으면 그 차례에 낸다."""
    left = list(answers)

    def compute():
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    return compute


@pytest.mark.parametrize("empty", [None, 0, "", {}])
def test_empty_values_are_remembered_too(empty):
    box = TimedMemo(30, 10)
    compute = counting(empty, "두 번째")

    assert box.get_or_compute("a", compute) == empty
    assert box.get_or_compute("a", compute) == empty
    assert box.get("a", "없음") == empty
    assert box.get("b", "없음") == "없음"


def test_value_is_gone_exactly_when_the_time_is_up(clock):
    box = TimedMemo(30, 10)
    box.put("a", 1)

    clock.at += 29.9
    assert box.get("a") == 1
    clock.at += 0.1
    assert box.get("a") is None


def test_reading_does_not_make_it_live_longer(clock):
    box = TimedMemo(30, 10)
    box.put("a", 1)
    clock.at += 20
    box.get("a")
    clock.at += 20

    assert box.get("a") is None


def test_age_counts_from_the_start_of_the_computation(clock):
    box = TimedMemo(30, 10)

    def slow():
        clock.at += 10
        return 1

    box.get_or_compute("a", slow)
    clock.at += 20

    assert box.get("a") is None


def test_endless_seconds_mean_no_expiry(clock):
    box = TimedMemo(math.inf, 10)
    box.put("a", 1)
    clock.at += 10**9

    assert box.get("a") == 1


def test_expired_values_are_let_go_when_another_is_put(clock):
    class Answer:
        pass

    kept, old, living = TimedMemo(seconds=5, limit=100), Answer(), Answer()
    was_old, was_living = weakref.ref(old), weakref.ref(living)
    kept.put("지난달", old)
    clock.at += 1
    kept.put("이번 달", living)
    del old, living
    clock.at += 4
    kept.put("다음 달", Answer())

    assert was_old() is None
    assert was_living() is kept.get("이번 달") is not None


def test_putting_many_values_does_not_look_through_all_of_them_each_time(clock):
    looked = []

    class Watched(OrderedDict):
        def items(self):
            looked.append(len(self))
            return super().items()

    box = TimedMemo(seconds=5, limit=1000)
    box._kept = Watched()
    for number in range(500):
        box.put(number, number)
    clock.at += 5
    box.put("다음", 1)

    assert sum(looked) == 500
    assert list(box._kept) == [(company_id.get(), "다음")]


def test_least_recently_used_goes_first():
    box = TimedMemo(math.inf, 2)
    box.put("a", 1)
    box.put("b", 2)
    box.get("a")
    box.put("c", 3)

    assert [box.get(key) for key in "abc"] == [1, None, 3]


def test_putting_again_replaces_and_counts_as_use():
    box = TimedMemo(math.inf, 2)
    box.put("a", 1)
    box.put("b", 2)
    box.put("a", 9)
    box.put("c", 3)

    assert [box.get(key) for key in "abc"] == [9, None, 3]


def test_forget_drops_one_and_ignores_unknown():
    box = TimedMemo(30, 10)
    box.put("a", 1)
    box.put("b", 2)
    box.forget("a")
    box.forget("없는 열쇠")

    assert [box.get(key) for key in "ab"] == [None, 2]


def test_companies_do_not_see_or_drop_each_other():
    box = TimedMemo(30, 10)
    box.put("a", "첫 회사")
    with as_company(2):
        assert box.get("a") is None
        box.put("a", "둘째 회사")
        box.put("b", "둘째 회사")
        box.forget("b")
        assert box.get("a") == "둘째 회사"
        box.forget_company()
        assert box.get("a") is None

    assert box.get("a") == "첫 회사"


def test_failed_computation_is_not_remembered():
    box = TimedMemo(30, 10)
    compute = counting(ValueError("못 읽음"), 7)

    with pytest.raises(ValueError, match="못 읽음"):
        box.get_or_compute("a", compute)
    assert box.get_or_compute("a", compute) == 7


def test_keep_decides_by_the_result():
    box = TimedMemo(30, 10)
    compute = counting(0, 5, 6)

    assert [box.get_or_compute("a", compute, keep=bool) for _ in range(3)] == [0, 5, 5]


@pytest.mark.parametrize("drop", [lambda box: box.forget("a"), lambda box: box.forget_company()])
def test_result_is_not_kept_if_forgotten_meanwhile(drop):
    box = TimedMemo(30, 10)

    def compute():
        drop(box)
        return "바뀌기 전"

    assert box.get_or_compute("a", compute) == "바뀌기 전"
    assert box.get("a") is None


def test_others_can_read_while_one_computes():
    box = TimedMemo(30, 10)
    box.put("b", 2)
    seen = []

    def compute():
        reader = threading.Thread(target=lambda: seen.append(box.get("b")), daemon=True)
        reader.start()
        reader.join(timeout=5)
        return 1

    box.get_or_compute("a", compute)

    assert seen == [2]


# --- once_per_request ---------------------------------------------------------

def test_once_in_a_request_and_again_in_the_next():
    app, compute = Flask(__name__), counting(None, "다음 요청")

    with app.test_request_context():
        assert [once_per_request("구역.이름", compute) for _ in range(2)] == [None, None]
    with app.test_request_context():
        assert once_per_request("구역.이름", compute) == "다음 요청"


def test_an_open_app_context_does_not_carry_the_value_into_the_next_request():
    app, compute = Flask(__name__), counting("첫 요청", "다음 요청")
    app.add_url_rule("/", view_func=lambda: once_per_request("구역.이름", compute) + once_per_request("구역.이름", compute))

    with app.app_context():
        assert [app.test_client().get("/").text for _ in range(2)] == ["첫 요청" * 2, "다음 요청" * 2]


@pytest.mark.parametrize("name", ["", "이름", ".이름", "구역."])
def test_a_name_without_its_area_is_refused_everywhere(name):
    with pytest.raises(ValueError, match="구역.이름"):
        once_per_request(name, lambda: 1)
    with Flask(__name__).test_request_context(), pytest.raises(ValueError, match="구역.이름"):
        once_per_request(name, lambda: 1)


def test_names_and_companies_are_kept_apart_in_a_request():
    with Flask(__name__).test_request_context():
        assert once_per_request("구역.a", lambda: 1) == 1
        assert once_per_request("구역.b", lambda: 2) == 2
        with as_company(2):
            assert once_per_request("구역.a", lambda: 3) == 3
        assert once_per_request("구역.a", lambda: 4) == 1


def test_failure_is_not_kept_in_a_request():
    compute = counting(ValueError("못 읽음"), 7)
    with Flask(__name__).test_request_context():
        with pytest.raises(ValueError, match="못 읽음"):
            once_per_request("구역.a", compute)
        assert once_per_request("구역.a", compute) == 7


def test_without_a_request_it_computes_every_time():
    compute = counting(1, 2, 3)

    assert once_per_request("구역.a", compute) == 1
    with Flask(__name__).app_context():
        assert [once_per_request("구역.a", compute) for _ in range(2)] == [2, 3]
