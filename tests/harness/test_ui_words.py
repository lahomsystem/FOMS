"""화면 글 쓰지 않을 낱말 검사(ui_words_check) 시험 — 설계서 [H1], §7 U14."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / "tools" / "qa"))

import order_ledger as ol  # noqa: E402
import ui_words_check as uw  # noqa: E402

SID = "bbbb2222-0000"
WORDS = uw.load_words()


def lines(*texts: str) -> list[tuple[int, str]]:
    return list(enumerate(texts, 1))


def kinds(path: str, *texts: str) -> list[str]:
    return [f["kind"] for f in uw.check_lines(path, lines(*texts), WORDS)]


def test_words_file_has_no_single_char_term():
    assert all(len(w["term"].replace(" ", "")) >= 2 and w["use"] and w["basis"] for w in WORDS["words"])


def test_single_char_term_is_rejected(tmp_path):
    bad = tmp_path / "w.json"
    bad.write_text(json.dumps({"words": [{"term": "판", "use": "x", "basis": "y"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        uw.load_words(bad)


def test_term_in_added_line_is_caught():
    assert kinds("templates/a.html", "<td>값 정본 자리: 견적</td>") == ["쓰지 않을 낱말"]
    assert kinds("templates/a.html", "<td>정본 자리에서 가져옵니다</td>") == ["쓰지 않을 낱말"]


def test_word_unit_not_substring():
    assert kinds("templates/a.html", "<td>판매 내역 · 판 번호</td>") == []
    assert kinds("templates/a.html", "<td>공통 바탕색을 고릅니다</td>") == []


def test_number_marks_and_code_values_are_caught():
    assert kinds("templates/a.html", "<li>① 이름을 고릅니다</li>") == ["번호 부호"]
    assert kinds("templates/a.html", "<p>저장 위치 orders.status 입니다</p>") == ["점 코드값"]
    assert kinds("templates/a.html", "<p>원래 값 calc:product/7 입니다</p>") == ["콜론 코드값"]
    assert kinds("templates/a.html", "<p>값은 order_status 에 있습니다</p>") == ["snake_case 코드값"]


def test_code_outside_text_is_not_caught():
    assert kinds("templates/a.html", '<div class="order_status" data-x="a:b">저장</div>') == []
    assert kinds("templates/a.html", "<p>{{ order.order_status }} 저장</p>") == []
    assert kinds("templates/a.html", "<p>문의 10:30 · foms.com</p>") == []
    assert kinds("static/js/a.js", "const order_id = row.order_id; // 값 정본 자리") == []
    assert kinds("static/js/a.js", "toast('공통 바탕 저장');") == ["쓰지 않을 낱말"]
    assert kinds("static/css/a.css", "/* 정본 자리 */") == []


def test_two_names_for_one_feature():
    got = kinds("templates/a.html", "<b>점검 질문</b>", "<b>능력 질문</b>")
    assert got == ["이름이 둘", "이름이 둘"]
    assert kinds("templates/a.html", "<b>점검 질문</b>", "<b>점검 질문 목록</b>") == []


def test_diff_only_added_lines_are_read():
    diff = (
        "diff --git a/templates/a.html b/templates/a.html\n"
        "--- a/templates/a.html\n+++ b/templates/a.html\n"
        "@@ -3,0 +4,2 @@\n+<td>정본 자리</td>\n+<td>저장</td>\n"
        "@@ -9 +11 @@\n-<td>위 낱말</td>\n+<td>상위 분류</td>\n"
    )
    added = uw.added_lines(diff)
    assert added == {"templates/a.html": [(4, "<td>정본 자리</td>"), (5, "<td>저장</td>"),
                                          (11, "<td>상위 분류</td>")]}
    found = uw.check_lines("templates/a.html", added["templates/a.html"], WORDS)
    assert [(f["line"], f["found"]) for f in found] == [(4, "정본 자리")]


# ---------------------------------------------------------------- 카드 명령(--task)

def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       capture_output=True, text=True, encoding="utf-8", check=True)
    return r.stdout.strip()


@pytest.fixture()
def card(tmp_path, monkeypatch):
    """옛 글에 같은 낱말이 있는 저장소와, 그 위에 열린 카드."""
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    repo = tmp_path / "repo"
    (repo / "templates").mkdir(parents=True)
    git(repo, "init", "-q")
    (repo / "templates" / "old.html").write_text("<p>옛 정본 자리 글</p>\n", encoding="utf-8")
    (repo / "templates" / "weak.html").write_text("<p>저장</p>\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    name = "w-1211-bbbb2222"
    ev = ol.tasks_root() / name / "events.jsonl"
    ol.append(ev, "open", "test", base_commit=base)
    ol.append(ev, "attached", "test", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    return name, repo


def edit(repo: Path, rel: str, kind: str = "edit") -> None:
    path = ol.tasks_root() / "_sessions" / SID / "edits.jsonl"
    fields = {"path": str(repo / rel), "root": str(repo), "sha": "x", "tool_use_id": rel}
    if kind == "edit":
        fields.update(tool="Edit", agent_type="", existed=True)
    ol.append(path, kind, "test", **fields)


def test_task_reads_only_added_lines_of_counted_files(card):
    name, repo = card
    old = repo / "templates" / "old.html"
    old.write_text(old.read_text(encoding="utf-8") + "<p>새 정본 자리 글</p>\n", encoding="utf-8")
    (repo / "templates" / "weak.html").write_text("<p>저장 위 낱말 글</p>\n", encoding="utf-8")
    (repo / "templates" / "new.html").write_text("<p>신뢰도 보기</p>\n", encoding="utf-8")
    edit(repo, "templates/old.html")
    edit(repo, "templates/new.html")
    edit(repo, "templates/weak.html", "shell")  # 약한 줄에만 있는 파일은 훑지 않는다
    found = uw.check_task(name, WORDS, repo)
    assert sorted((f["path"], f["line"], f["found"]) for f in found) == [
        ("templates/new.html", 1, "신뢰도"), ("templates/old.html", 2, "정본 자리")]


def test_cli_exit_codes(card, capsys):
    name, repo = card
    edit(repo, "templates/old.html")
    assert uw.main(["--task", name]) == 0
    assert "잡힌 것 없음" in capsys.readouterr().out
    old = repo / "templates" / "old.html"
    old.write_text(old.read_text(encoding="utf-8") + "<p>① 정본 자리</p>\n", encoding="utf-8")
    assert uw.main(["--task", name]) == 1
    assert "건 잡힘" in capsys.readouterr().out
    assert uw.main(["--task", "없는카드"]) == 2
