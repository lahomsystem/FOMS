"""시안 비교 도구가 시안 칸 · 지난 보고서에서 값을 채우는 차례와 로그인 이름표 — 브라우저 없이 잰다(설계서 8-3)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.qa import fixtures as fx
from tools.qa import mockup_compare as mc

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "harness"))

import task_card_items as tci  # noqa: E402

ROW = {"mockup": "docs/x.html", "viewport": "phone", "url": "row/url", "scope": ".row", "real_state": "행 상태",
       "login": "shipper", "data": "installer_dayoff"}
LAST = {"url": "last/url", "scope": ".last", "state": "지난 상태", "login": "installer", "data": "installer_pay"}


def _args(**kw) -> argparse.Namespace:
    base = {"mockup": None, "mock_state": "", "viewport": None, "url": None, "scope": None, "state": "",
            "login": None, "data": None, "base": "local"}
    return argparse.Namespace(**{**base, **kw})


def test_call_value_beats_row_and_last():
    a = _args(url="call/url", login="admin")
    mc.fill_from_cover(a, ROW, LAST)
    assert (a.url, a.login) == ("call/url", "admin")
    assert (a.scope, a.state, a.data) == (".row", "행 상태", "installer_dayoff")  # 나머지는 시안 칸 줄


def test_row_beats_last_and_last_fills_gaps_with_note():
    a = _args()
    assert mc.fill_from_cover(a, ROW, LAST) == []
    assert (a.url, a.login) == ("row/url", "shipper")
    b = _args()
    notes = mc.fill_from_cover(b, {"mockup": "docs/x.html"}, LAST)
    assert (b.url, b.scope, b.state, b.login, b.data) == ("last/url", ".last", "지난 상태", "installer", "installer_pay")
    assert len(notes) == 1 and notes[0].startswith("지난 보고서에서 이어받음") and "installer" in notes[0]


def test_nothing_anywhere_stays_empty():
    a = _args()
    assert mc.fill_from_cover(a, {"mockup": "docs/x.html"}, None) == []
    assert not (a.url or a.scope or a.login or a.data)


def test_unknown_login_label_stops_instead_of_falling_back_to_admin():
    with pytest.raises(LookupError):
        mc.login_label(_args(login="root"))
    assert mc.login_label(_args()) == "admin"
    with pytest.raises(LookupError):
        mc.check_login(_args(login="installer"))  # 준비물 서버도 스테이징도 아닌데 관리자 아닌 이름표
    mc.check_login(_args(login="installer", data="installer_dayoff"))


def test_start_path_per_login():
    assert mc.start_path(_args(data="installer_dayoff", login="shipper")) == "/erp/shipment"
    assert mc.start_path(_args(data="installer_dayoff", login="installer")) == "/erp/construction/dashboard"
    assert mc.start_path(_args(data="installer_pay", login="admin")) == "/erp/settlement"


def test_login_labels_same_in_three_places():
    assert mc.LOGIN_LABELS == tci.LOGIN_LABELS == fx.LOGIN_LABELS


def test_last_report_values_takes_latest_non_empty(tmp_path):
    for n, body in enumerate(({"url": "old", "scope": ".old"}, {"url": "", "scope": ".new", "login": "installer"})):
        d = tmp_path / "compare" / str(n)
        d.mkdir(parents=True)
        (d / "report.json").write_text(json.dumps(body), encoding="utf-8")
    events = [{"k": "compare", "cover": 29, "report": f"compare/{n}/report.json"} for n in (0, 1)]
    events.append({"k": "compare", "cover": 30, "report": "compare/none/report.json"})
    data = SimpleNamespace(events=events, card_dir=tmp_path)
    got = mc.last_report_values(data, 29)
    assert got == {"url": "old", "scope": ".new", "login": "installer"}


@pytest.mark.parametrize("method,kind,passed", [
    ("GET", "stylesheet", True), ("GET", "font", True), ("GET", "script", True), ("GET", "image", True),
    ("GET", "fetch", False), ("GET", "xhr", False), ("POST", "stylesheet", False), ("GET", "document", False),
])
def test_outside_lets_only_look_files_through(method, kind, passed):
    """바깥 주소는 꾸밈 파일만 받는다 — 꾸밈까지 막으면 실제 화면이 꾸밈 없이 찍힌다. 보내는 요청은 여전히 막는다."""
    seen = []
    route = SimpleNamespace(request=SimpleNamespace(method=method, resource_type=kind),
                            continue_=lambda: seen.append("go"), abort=lambda: seen.append("stop"))
    mc._outside(route)
    assert seen == ["go" if passed else "stop"]
