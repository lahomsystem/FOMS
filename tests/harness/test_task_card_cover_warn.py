"""`cover` 가 html 이 아닌 시안을 받으면 경고 글을 낸다 — 거절은 하지 않는다(기존 카드를 깨지 않게).

기간 보고(`order_report.py`)가 'html 이 아닌 파일로 생긴 시안 칸'으로 따로 센다. 장치는 `test_task_card.py` 의 것을 쓴다.
"""

from __future__ import annotations

from test_task_card import MOCK, env, events, run, start  # noqa: F401 — env 는 pytest 장치

BASE = ["--state", "주문 > 저장", "--viewport", "pc", "--anchor", "저장"]


def test_non_html_cover_is_kept_with_warning(env, capsys):
    md = "docs/design/mockups/README.md"
    (env / "repo" / md).write_text("가\n나\n다\n", encoding="utf-8")
    start()
    assert run("cover", f"{md}:1-2", *BASE) == 0
    err = capsys.readouterr().err
    assert "시안 파일이 html 이 아닙니다(docs/design/mockups/README.md)" in err
    assert [r["mockup"] for r in events("work") if r["k"] == "cover"] == [md]


def test_html_cover_has_no_warning(env, capsys):
    start()
    assert run("cover", f"{MOCK}:1-2", *BASE) == 0
    assert "html 이 아닙니다" not in capsys.readouterr().err


def test_upper_case_html_cover_has_no_warning(env, capsys):
    """확장자를 대문자로 써도(.HTML) html 시안이다 — 경고하지 않는다."""
    up = "docs/design/mockups/upper.HTML"
    (env / "repo" / up).write_text("<p>가</p>\n<p>나</p>\n", encoding="utf-8")
    start()
    assert run("cover", f"{up}:1-2", *BASE) == 0
    assert "html 이 아닙니다" not in capsys.readouterr().err
