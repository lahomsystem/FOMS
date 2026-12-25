"""화면 속도 측정값의 끝값과 이상한 값: 옛 함수와 새 함수가 같은 답을 내고, 그 답이 바라는 값인지 본다."""

from __future__ import annotations

from typing import Any

import pytest
from flask import Flask

from foms.api import foms_rum as old_rum
from foms.areas.operations.service import rum_payload as new_payload
from foms.areas.operations.service import rum_report as new_report
from foms.services import rum_aggregate as old_report

_URL = "/api/foms/rum"
_NAV = {"dns": 0, "conn": 1, "ttfb": 2, "resp": 3, "dcl": 4, "redir": 120000}
_SLOW = {"h": "cdn.example.com", "p": "/static/a.js", "d": 10, "s": 0, "c": 1, "k": "script"}


def _load(**more: Any) -> dict[str, Any]:
    return {"metric": "LOAD", "value": 10, **more}


def _slow(**change: Any) -> dict[str, Any]:
    return _load(slow=[{**_SLOW, **change}])


def _stuck(**change: Any) -> dict[str, Any]:
    return {"metric": "STUCK", "value": 1, "stuck": change}


def _static(length: int) -> str:
    return "/static/" + "a" * (length - len("/static/"))


def _rows(name: str, payload: dict[str, Any], error: str | None) -> Any:
    return pytest.param(payload, error, id=name)


_PAYLOADS = [
    # 화면 주소
    _rows("주소 500자", _load(path="/" + "a" * 499), None),
    _rows("주소 501자", _load(path="/" + "a" * 500), "invalid path"),
    _rows("주소 빈 글", _load(path=""), "invalid path"),
    _rows("주소가 숫자", _load(path=3), "invalid path"),
    _rows("주소에 빈칸", _load(path="/a b"), None),
    _rows("주소에 제어 문자", _load(path="/a\x1f"), "invalid path"),
    _rows("주소에 #", _load(path="/a#b"), "invalid path"),
    # 화면 크기
    _rows("크기 32자", _load(viewport="0" * 29 + "1x1"), None),
    _rows("크기 33자", _load(viewport="0" * 30 + "1x1"), "invalid viewport"),
    _rows("크기 1", _load(viewport="1x1"), None),
    _rows("크기 0", _load(viewport="0x1"), "invalid viewport"),
    _rows("크기 음수", _load(viewport="1x-1"), "invalid viewport"),
    _rows("크기 10000", _load(viewport="10000x10000"), None),
    _rows("가로 10001", _load(viewport="10001x1"), "invalid viewport"),
    _rows("세로 10001", _load(viewport="1x10001"), "invalid viewport"),
    # 여는 단계마다 걸린 시간
    _rows("단계 0 과 120000", _load(nav=_NAV), None),
    _rows("단계 120001", _load(nav={**_NAV, "dns": 120001}), "invalid nav"),
    _rows("단계 음수", _load(nav={**_NAV, "dns": -1}), "invalid nav"),
    # 오래 걸린 파일
    _rows("파일 셋", _load(slow=[_SLOW] * 3), None),
    _rows("파일 넷", _load(slow=[_SLOW] * 4), "invalid slow"),
    _rows("항목이 이름 목록", _load(slow=[list(_SLOW)]), "invalid slow"),
    _rows("항목이 빈 값", _load(slow=[None]), "invalid slow"),
    _rows("서버 이름 253자", _slow(h="a" * 253), None),
    _rows("서버 이름 254자", _slow(h="a" * 254), "invalid slow"),
    _rows("서버 이름 빈 글", _slow(h=""), "invalid slow"),
    _rows("서버 이름이 숫자", _slow(h=5), "invalid slow"),
    _rows("확장자만", _slow(p=".jpg"), None),
    _rows("파일 주소 200자", _slow(p=_static(200)), None),
    _rows("파일 주소 201자", _slow(p=_static(201)), "invalid slow"),
    _rows("파일 주소 !", _slow(p="/static/!"), None),
    _rows("파일 주소 ~", _slow(p="/static/~"), None),
    _rows("파일 주소 빈칸", _slow(p="/static/a b"), "invalid slow"),
    _rows("파일 주소 지움 문자", _slow(p="/static/a\x7f"), "invalid slow"),
    _rows("파일 주소 한글", _slow(p="/static/가"), "invalid slow"),
    _rows("파일 주소 #", _slow(p="/static/a#b"), "invalid slow"),
    _rows("파일 주소 ?", _slow(p="/static/a?b"), "invalid slow"),
    _rows("파일 주소가 /static 밖", _slow(p="/files/a.jpg"), "invalid slow"),
    _rows("종류가 숫자", _slow(k=5), "invalid slow"),
    _rows("걸린 시간 음수", _slow(d=-1), "invalid slow"),
    _rows("걸린 시간이 글", _slow(d="1"), "invalid slow"),
    _rows("시작 시각이 빈 값", _slow(s=None), "invalid slow"),
    # 스크롤이 멈춘 기록
    _rows("이름 200자", _stuck(html="a" * 200, body="b" * 200), None),
    _rows("이름 201자", _stuck(html="a" * 201), "invalid stuck"),
    _rows("아래 요소 80자", _stuck(under="a" * 80, ov=["b" * 80] * 5), None),
    _rows("아래 요소 81자", _stuck(under="a" * 81), "invalid stuck"),
    _rows("덮개 이름 81자", _stuck(ov=["a" * 81]), "invalid stuck"),
    _rows("덮개 여섯", _stuck(ov=["a"] * 6), "invalid stuck"),
    _rows("이름이 숫자", _stuck(html=1), "invalid stuck"),
    _rows("위치 끝값", _stuck(y=1_000_000, max=-1_000_000, dy=0), None),
    _rows("위치 너무 큼", _stuck(y=1_000_001), "invalid stuck"),
    _rows("위치 너무 작음", _stuck(dy=-1_000_001), "invalid stuck"),
    _rows("위치가 참", _stuck(y=True), "invalid stuck"),
]


@pytest.mark.parametrize(("payload", "error"), _PAYLOADS)
def test_payload_limits(payload: dict[str, Any], error: str | None) -> None:
    with Flask(__name__).test_request_context(_URL):
        old = old_rum._validate_rum_payload(payload)
    new = new_payload.validate_rum_payload(payload, _URL)

    assert new == old
    assert new[1] == error
    assert (new[0] is None) == (error is not None)


def _day(samples: Any, p50: float | None) -> dict[str, Any]:
    return {"samples": samples, "p50": p50}


def _shift(recent: list[dict[str, Any]], base: list[dict[str, Any]], expected: bool, name: str) -> Any:
    return pytest.param("detect_sample_shift", (recent, base), expected, id=name)


def _case(name: str, function: str, args: tuple[Any, ...], expected: Any) -> Any:
    return pytest.param(function, args, expected, id=name)


_NONE = (None, None, None, None)
_CALLS = [
    _case("읽은 값이 없음", "histogram_from_hash", (None,), [0] * 14),
    _case("읽을 수 없는 칸", "histogram_from_hash", ({"x": "1", "0": None, "13": "2", "14": "9"},), [0] * 13 + [2]),
    _case("표본 하나", "percentile_from_histogram", ([1], 0.95), 47.5),
    _case("더한 수가 0", "percentile_from_histogram", ([-1, 1], 0.95), None),
    _case("더한 수가 음수", "percentile_from_histogram", ([-5, 1], 0.95), None),
    _case("음수 칸은 건너뜀", "percentile_from_histogram", ([-3, 0, 8], 0.5), 115.625),
    _case("빈 칸은 건너뜀", "percentile_from_histogram", ([0, 5], 0.0), 50.0),
    _case("표본 29", "p95_for_regression", (10.0, 29), None),
    _case("표본 30", "p95_for_regression", (10.0, 30), 10.0),
    _case("기준에 빈 날", "detect_regression", ([15.0, 15.0], [None, 10.0, 10.0, 10.0]), (True, 15.0, 10.0, 1.5)),
    _case("기준 사흘", "detect_regression", ([20.0, 20.0], [10.0] * 3), (True, 20.0, 10.0, 2.0)),
    _case("기준 이틀", "detect_regression", ([20.0, 20.0], [10.0] * 2), (None, 20.0, 10.0, 2.0)),
    _case("기준 값 0", "detect_regression", ([5.0, 5.0], [0.0] * 3), (None, 5.0, 0.0, None)),
    _case("기준 값 1", "detect_regression", ([2.0, 2.0], [1.0] * 3), (True, 2.0, 1.0, 2.0)),
    _case("최근이 없음", "detect_regression", ([None], [10.0]), _NONE),
    _shift([_day(30, 100.0)], [_day(60, 100.0)], True, "표본 30 과 절반"),
    _shift([_day(31, 100.0)], [_day(60, 100.0)], False, "표본이 절반보다 많음"),
    _shift([_day(29, 100.0)], [_day(100, 100.0)], False, "최근 표본 29"),
    _shift([_day(30, 100.0)], [_day(29, 100.0), _day(100, 100.0)], True, "기준의 29 는 뺌"),
    _shift([_day(40, 100.0)], [_day(30, 100.0), _day(90, 100.0)], False, "기준의 30 은 셈"),
    _shift([_day("30", 100.0)], [_day("60", 100.0), _day("100", 100.0), _day("80", 100.0)], True, "표본이 글"),
    _shift([_day(30, 125.0)], [_day(60, 100.0)], True, "가운데 값 1.25 배"),
    _shift([_day(30, 126.0)], [_day(60, 100.0)], False, "가운데 값 1.25 배 넘음"),
    _shift([_day(30, None), _day(30, 100.0)], [_day(100, 100.0)], True, "최근에 빈 가운데 값"),
    _shift([_day(30, 100.0)], [_day(100, None), _day(100, 100.0)], True, "기준에 빈 가운데 값"),
    _shift([_day(30, 100.0)], [_day(100, None)], False, "기준 가운데 값이 모두 빔"),
    _shift([_day(30, 0.0)], [_day(100, 0.0)], False, "기준 가운데 값 0"),
    _shift([_day(30, 1.0)], [_day(100, 1.0)], True, "기준 가운데 값 1"),
]


@pytest.mark.parametrize(("function", "args", "expected"), _CALLS)
def test_report_limits(function: str, args: tuple[Any, ...], expected: Any) -> None:
    new = getattr(new_report, function)(*args)
    old = getattr(old_report, function)(*args)

    if function == "detect_regression":
        new, old = tuple(new), tuple(old)
    assert new == old
    assert new == expected


class _Days:
    """오늘과 어제 · 그제는 느리고 그 앞은 빠른 여드레치. 하루에 40건씩이다."""

    def __init__(self) -> None:
        self.dates = old_report.recent_kst_dates(8)

    def hgetall(self, key: str) -> dict[str, str]:
        date = key.split(":")[-2]
        if date not in self.dates:
            return {}
        return {"11" if self.dates.index(date) < 3 else "1": "40"}


def test_report_leaves_out_only_today() -> None:
    new = new_report.build_rum_report(_Days(), days=1)

    assert new == old_report.build_rum_report(_Days(), days=1)
    assert new["days"] == 8
    assert new["regressed"] is True
    assert new["metrics"][0]["regression"]["recent_samples"] == 80
    assert new["metrics"][0]["regression"]["baseline_samples"] == 200
