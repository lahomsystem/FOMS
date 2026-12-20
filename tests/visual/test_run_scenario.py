"""U15 할 일 대본 시험 — 시험용 화면 셋으로 `run_scenario.py` 의 끝 코드를 확인한다. 낱말 세기 도구의 막는 길도 본다.

시험용 화면(이 컴퓨터의 작은 서버, 앱 아님):
- /still : 단추를 눌러도 아무것도 안 바뀐다(자리 이동 # 만 있는 링크 포함) → 끝 코드 1
- /moves : 단추를 누르면 글이 바뀌고 '본문' 입력칸이 나온다 → 끝 코드 0
- /halfway : 눌러서 글은 바뀌지만 끝 모습(본문 칸)에는 못 닿는다 → 끝 코드 1
브라우저(Playwright chromium)가 필요하다.
"""
from __future__ import annotations

import http.server
import json
import sqlite3
import threading
from pathlib import Path

import pytest

from tools.qa import run_scenario as rs
from tools.qa import word_usage as wu

PAGES = {
    "/still": "<html><body><h1>목록</h1><a href='#more'>틀린 답 신고</a><button>다음</button>"
              "<div id='more'>본문 아래</div></body></html>",
    "/moves": "<html><body><h1>목록</h1><button id=b>다음</button><div id=out></div>"
              "<script>document.getElementById('b').onclick=function(){"
              "document.getElementById('out').innerHTML='<label for=t>고칠 본문</label><textarea id=t></textarea>';"
              "document.querySelector('h1').textContent='고치는 곳';};</script></body></html>",
    "/halfway": "<html><body><h1>목록</h1><button id=b>다음</button>"
                "<script>document.getElementById('b').onclick=function(){"
                "document.querySelector('h1').textContent='다른 목록';};</script></body></html>",
}


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = PAGES.get(self.path.split("?")[0])
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((body or "없음").encode("utf-8"))

    def log_message(self, *args: object) -> None:
        return


@pytest.fixture(scope="module")
def base():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    srv.server_close()


def _run(tmp_path: Path, base: str, **sc) -> int:
    scenario = {"name": "시험", "start": "/moves", "max_presses": 3, "login": False,
                "steps": [{"press": "다음"}], "done": {"field": "본문"}, **sc}
    f = tmp_path / "sc.json"
    f.write_text(json.dumps(scenario, ensure_ascii=False), encoding="utf-8")
    return rs.main([str(f), "--base", base])


def test_screen_that_changes_reaches_end(base, tmp_path):
    assert _run(tmp_path, base) == 0


def test_press_that_changes_nothing_is_code_1(base, tmp_path, capsys):
    code = _run(tmp_path, base, start="/still", steps=[{"press": "틀린 답 신고"}])
    assert code == 1
    assert "화면이 그대로" in capsys.readouterr().out


def test_screen_changes_but_end_not_reached_is_code_1(base, tmp_path, capsys):
    assert _run(tmp_path, base, start="/halfway") == 1
    assert "끝 모습에 닿지 못했습니다" in capsys.readouterr().out


def test_missing_button_is_code_1(base, tmp_path):
    assert _run(tmp_path, base, steps=[{"press": "없는 단추"}]) == 1


def test_press_limit_is_code_1(base, tmp_path, capsys):
    code = _run(tmp_path, base, max_presses=1, steps=[{"press": "다음"}, {"press": "다음"}])
    assert code == 1
    assert "누름 수 상한" in capsys.readouterr().out


def test_expected_text_after_press(base, tmp_path):
    assert _run(tmp_path, base, steps=[{"press": "다음", "expect": "고치는 곳"}]) == 0
    assert _run(tmp_path, base, steps=[{"press": "다음", "expect": "엉뚱한 글"}]) == 1


def test_bad_scenario_is_code_2(base, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    assert rs.main([str(bad), "--base", base]) == 2


def test_first_scenario_file_is_valid():
    path = Path(__file__).resolve().parents[2] / "tools" / "qa" / "scenarios" / "brain_fix_wrong_answer.json"
    sc = rs.load_scenario(str(path))
    assert sc["max_presses"] == 3 and sc["done"]["field"] == "본문"


# ---------------- 낱말 세기(word_usage) ----------------
@pytest.mark.parametrize("url,env,kind", [
    ("sqlite:///x.db", {}, "local"),
    ("postgresql://u:p@localhost/furniture_orders", {}, "local"),
    ("postgresql://u:p@localhost/furniture_orders", {"RAILWAY_PROJECT_NAME": "FOMS-PRODUCTION"}, "production"),
    ("postgresql://u:p@localhost/x", {"FOMS_ENV": "production"}, "production"),
    ("postgresql://u:p@db.prod.example.com/x", {}, "production"),
    ("postgresql://u:p@x.proxy.rlwy.net:1/railway", {}, "unknown-remote"),
    ("postgresql://u:p@postgres.railway.internal/railway",
     {"RAILWAY_PROJECT_NAME": "FOMS-DEV", "RAILWAY_SERVICE_ID": "abc"}, "staging"),
])
def test_word_usage_classify(url, env, kind):
    assert wu.classify(url, env)[0] == kind


def test_word_usage_refuses_production():
    code, lines = wu.run(["승인율"], "postgresql://u:p@x.proxy.rlwy.net:1/railway", {})
    assert code == wu.REFUSED and "거부" in lines[0]


def test_word_usage_counts_and_falls_back(tmp_path):
    db = tmp_path / "w.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE orders (id INTEGER, notes TEXT, regional_memo TEXT)")
    con.commit()
    code, lines = wu.run(["승인율"], f"sqlite:///{db.as_posix()}", {})
    out = "\n".join(lines)
    assert code == 0 and "직원 글이 든 칸 모두 0개" in out and "내려가" in out and "ui_words.json" in out
    con.execute("INSERT INTO orders VALUES (1, '승인율 확인, 승인율 다시', '')")
    con.commit()
    con.close()
    _code, lines = wu.run(["승인율", "없는말"], f"sqlite:///{db.as_posix()}", {})
    out = "\n".join(lines)
    assert "'승인율': DB 직원 글에 2번" in out and "'없는말': DB 직원 글에 0번 → 처음 쓰는 낱말" in out
    assert "내려가" not in out
