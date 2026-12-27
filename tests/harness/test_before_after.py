"""비교 도구(tools/qa/before_after.py)를 시험한다: 같은 코드는 같다고, 심은 오류는 하나도 빠짐없이 다르다고 해야 한다.

도구가 놓친 차이는 새 코드로 갈아탄 뒤 운영에서야 드러난다. 그래서 오류를 일부러 심어 보는 쪽이 이 시험의 핵심이다.
화면을 누르는 비교(same_styles)는 브라우저가 필요해 tests/visual/test_same_styles.py 가 맡는다.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from itsdangerous import URLSafeTimedSerializer

from tools.qa import local_pg
from tools.qa.before_after import Client, Visit, changed_lines, clean, flashed, is_html, verdicts
from tools.qa.compare_area import judge
from tools.qa.compare_server import SQL_HEADER

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:1"
VISITS = """
/qa-probe/page
PUT /qa-probe/order {"text": "가"}
POST /qa-probe/form {"text": "폼이 아니면 400"} => 400
POST /qa-probe/form form {"name": "나", "photo": "@png"} => 302
POST /qa-probe/denied {} => 403
/qa-probe/clock
POST /qa-probe/only-pg {}
POST /qa-probe/queue {}
POST /qa-probe/outbound {}
"""
WRONG_CODE = "POST /qa-probe/denied {} => 200\n"
#: 심은 오류 → 그것을 알리는 줄의 꼴. save 는 답에도, extra 와 sql 은 같은 화면에 심는다(답이 달라도 저장과 늘어난 SQL 이 드러나야 한다).
CAUGHT = {"save": "저장된 줄 +PUT /qa-probe/order", "form": "저장된 줄 +POST /qa-probe/form form", "flash": "머리글 +POST /qa-probe/form form",
          "clock": "/qa-probe/clock", "pg": "POST /qa-probe/only-pg", "queue": "밖으로 나간 일", "outbound": "밖으로 나간 일",
          "extra": "다름 200 HTML ", "sql": "다름 SQL "}


def _run(folder: Path, visits: str, *more: str) -> tuple[int, str]:
    folder.mkdir()
    listed = folder / "visits.txt"
    listed.write_text(visits, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-X", "utf8", "tools/qa/before_after.py", "--old", str(ROOT), "--new", str(ROOT), "--data", "compare_probe",
         "--clock", "2026-12-01T09:00:00+09:00", "--db", "pg", "--show", "40", "--urls", str(listed), *more],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300)
    return done.returncode, done.stdout + done.stderr


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, tuple[int, str]]:
    """서버를 띄우는 시간이 길어 두 번의 비교를 함께 돌린다."""
    try:
        local_pg.find_bin()
    except FileNotFoundError as exc:
        if os.environ.get("CI"):  # CI 에는 있어야 한다. 조용히 건너뛰면 아무도 시험하지 않는다
            raise
        pytest.skip(str(exc))
    base = tmp_path_factory.mktemp("compare")
    with ThreadPoolExecutor(2) as pool:
        same = pool.submit(_run, base / "same", VISITS, "--must-run", "foms/services/jobs/queue.py")
        planted = pool.submit(_run, base / "planted", VISITS + WRONG_CODE, "--must-run", "foms/services/ai_staff/evals.py",
                              "--new-env", "QA_PROBE_PLANT=" + ",".join(CAUGHT))
        return {"same": same.result(), "planted": planted.result()}


@pytest.mark.parametrize("number", ["al_1766400000000_{:04x}", "asd_{:012x}", "fr_{:012x}", "blank-{:012x}",
                                    "inspect_{:012x}.png", "new.{:016x}"])
def test_random_part_of_a_number_is_not_a_difference(number: str) -> None:
    """같은 코드라도 누를 때마다 달라지는 번호는 다르다고 하지 않는다."""
    assert clean(number.format(1), BASE) == clean(number.format(2), BASE)


def test_time_inside_a_number_is_a_difference() -> None:
    """AS 기록 번호에 든 시각까지 가리면, 시각을 잘못 적는 새 코드를 놓친다."""
    assert clean("al_1766400000000_0a1b", BASE) != clean("al_1766400000001_0a1b", BASE)


def test_version_number_of_a_picture_is_not_a_difference() -> None:
    """그림은 판 번호가 붙든 안 붙든 같은 그림이다. 스크립트는 번호가 빠지면 옛 파일이 남아 돌 수 있어 다르다고 한다."""
    assert clean("/static/images/logo.png?v=ab12", BASE) == clean("/static/images/logo.png", BASE)
    assert clean("/static/js/board.js?v=ab12", BASE) != clean("/static/js/board.js", BASE)


def test_long_row_shows_the_place_that_differs() -> None:
    """DB 한 줄은 수천 자라서, 앞만 보여 주면 어디가 다른지 알 수 없다."""
    same = "가" * 3000
    lines = changed_lines([same + "옛값", "그대로"], [same + "새값", "그대로"])
    assert [line[-2:] for line in lines[1:]] == ["옛값", "새값"]
    assert max(map(len, lines)) < 450


@pytest.mark.parametrize(
    ("kind", "body", "shown"),
    [
        ("text/html; charset=utf-8", "\n<!doctype html><p>가", True),
        ("text/html; charset=utf-8", "저장했습니다", False),
        ("text/csv; charset=utf-8", "가,<나>", False),
        ("application/json", '{"html": "<p>"}', False),
    ],
)
def test_only_a_screen_counts_as_html(kind: str, body: str, shown: bool) -> None:
    """화면은 모양이 달라도 넘긴다. 내려받는 파일이나 API 의 답까지 화면으로 보면 진짜로 다른 것이 묻힌다."""
    assert is_html({"content-type": kind}, body) is is_html({"Content-Type": kind}, body) is shown


@pytest.mark.parametrize(("new", "same"), [
    ('<p class="new">옛</p><script src="/dist/x.js"></script>', True),
    ('<p class="old" hidden>옛</p>', False),
    ('<p class="old">새</p>', False),
])
def test_only_the_looks_of_a_screen_may_differ(new: str, same: bool) -> None:
    before, after = ((200, {"Content-Type": "text/html", SQL_HEADER: "3"}, body) for body in ('<p class="old">옛</p>', new))
    [(said, rows)] = verdicts(Visit.parse("/x"), before, after)
    assert said.startswith("같음 200 HTML 뼈대와 글 " if same else "다름 200 HTML ") and bool(rows) is not same


def test_a_screen_is_told_from_a_file_and_more_queries_show_either_way() -> None:
    """이 도구가 적는 꼴과 compare_area 가 읽는 꼴이 어긋나면, 파일과 API 의 다른 답이 화면으로 묻힌다."""
    lines = []
    for kind, end in (("text/html; charset=utf-8", "?tab=a"), ("text/csv", ".csv"), ("application/json", "/data")):
        old, new = ((200, {"Content-Type": kind, SQL_HEADER: count}, f"<p>{word}") for word, count in (("옛", "17"), ("새", "18")))
        lines += [f"{said:<44} /erp/x{end}" for said, _ in verdicts(Visit.parse(f"/erp/x{end}"), old, new)]
    assert lines[:2] == [f"{'다름 200 HTML 4자 -> 4자 SQL 17->18':<44} /erp/x?tab=a", f"{'다름 SQL 17번 -> 18번':<44} /erp/x?tab=a"]
    assert judge(1, lines) == ("다름 6", "견줌 3 · SQL 횟수 3 · 내용 2 · 화면 HTML 1")


def test_a_changed_header_does_not_hide_more_queries() -> None:
    old, new = ((200, {"Vary": word, SQL_HEADER: count}, "{}") for word, count in (("Cookie", "1"), ("Origin", "2")))
    assert [said for said, _ in verdicts(Visit.parse("/x"), old, new)] == ["다름 머리글", "다름 SQL 1번 -> 2번"]


@pytest.mark.parametrize("notice", ["저장했습니다", "저장했습니다. " * 40])
def test_the_notice_after_saving_is_read_from_the_session(notice: str) -> None:
    """짧은 세션은 그대로, 긴 세션은 줄여서 쿠키에 실린다."""
    session = URLSafeTimedSerializer("key")
    assert notice in flashed(session.dumps({"user_id": 1, "_flashes": [["success", notice]]}))
    assert [flashed(other) for other in (session.dumps({"user_id": 1}), "theme-dark", "")] == ["", "", ""]


@pytest.mark.parametrize(("heads", "entered"), [
    ({"Location": "/"}, True), ({"location": "/"}, True), ({"location": "/login?next=/"}, False), ({}, False)])
def test_login_reads_the_answer_whatever_the_case_of_its_headers(monkeypatch: pytest.MonkeyPatch, heads: dict[str, str], entered: bool) -> None:
    """스테이징은 머리글 이름을 소문자로 보낸다. 들어갔는데 못 들어갔다고 하면 도구가 거기서 멈춘다."""
    monkeypatch.setattr(Client, "send", lambda *_: (302, heads, ""))
    assert Client(BASE, "").login("a", "b") is entered


class _SendsToOwnScreen(BaseHTTPRequestHandler):
    """로그인하면 `/` 가 그 사람의 화면으로 보내는 서버. 토큰은 그 화면에만 있다."""

    PAGES = {"/": (302, "/home"), "/home": (302, "home/mine?tab=a"), "/home/mine?tab=a": (200, "")}

    def do_GET(self) -> None:
        code, where = self.PAGES.get(self.path, (200, ""))
        self.send_response(code)
        self.send_header("Location", where)
        self.end_headers()
        if self.path.endswith("tab=a"):
            self.wfile.write(b'<meta name="csrf-token" content="found-it">')

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(302)
        self.send_header("Location", "/")
        self.end_headers()

    def log_message(self, *args: object) -> None:
        pass


def test_login_follows_the_first_screen_to_find_the_token() -> None:
    """생산 · 시공 계정은 첫 주소에서 제 화면으로 넘어간다. 거기서 토큰을 못 찾으면 저장이 모두 거절된다."""
    with ThreadingHTTPServer(("127.0.0.1", 0), _SendsToOwnScreen) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        client = Client(f"http://127.0.0.1:{server.server_port}", "")
        assert client.login("a", "b") and client.token == "found-it"
        server.shutdown()


def test_same_code_is_reported_as_the_same(runs: dict[str, tuple[int, str]]) -> None:
    """같은 코드끼리 견주면 저장 · 폼 · 시각 · 대기열 · 바깥 요청이 모두 같다고 나온다."""
    code, out = runs["same"]
    assert code == 0, out


@pytest.mark.parametrize("plant", CAUGHT)
def test_planted_difference_is_caught(runs: dict[str, tuple[int, str]], plant: str) -> None:
    """심은 오류마다 그 자리를 짚어 다르다고 한다."""
    code, out = runs["planted"]
    assert code == 1, out
    assert [line for line in out.splitlines() if line.startswith("다름") and re.search(CAUGHT[plant], line)], out


def test_outbound_and_queue_differences_show_their_content(runs: dict[str, tuple[int, str]]) -> None:
    """대기열과 바깥 요청은 한 줄로 알리므로, 두 내용이 모두 찍혔는지 따로 본다."""
    out = runs["planted"][1]
    changed = [line for line in out.splitlines() if line.strip().startswith("+")]
    assert any("대기열" in line for line in changed), out
    assert any("hook.invalid" in line for line in changed), out


def test_wrong_status_on_both_sides_is_not_a_pass(runs: dict[str, tuple[int, str]]) -> None:
    """양쪽이 똑같이 거절하면 '같음'이 아니라, 바란 답이 아니라고 알린다."""
    assert "양쪽 다 403 (바란 번호 200)" in runs["planted"][1]


def test_unused_new_code_is_reported(runs: dict[str, tuple[int, str]]) -> None:
    """새 코드가 한 줄도 돌지 않았으면 통과가 아니다."""
    assert "한 줄도" in runs["planted"][1]
