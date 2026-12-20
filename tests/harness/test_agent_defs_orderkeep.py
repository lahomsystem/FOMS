"""일꾼 정의 넷이 일 지키기 약속을 담고 있는지 본다(설계서 2026-12-11 §7 U12 · [E1] · [H5] · [H6] · [C])."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
AGENTS = REPO / ".claude" / "agents"
sys.path.insert(0, str(REPO / "tools" / "harness"))

from task_card_state import KOREAN_RULE  # noqa: E402

UI_LINE = "코드 주석 · 설계서 낱말을 화면 글로 옮기지 않는다. 화면 글은 `ui_words.json` 과 직원이 쓰는 말로 쓴다."
FOUR = ("fixer", "reviewer", "planner", "mockup-judge")


def _text(name: str) -> str:
    return (AGENTS / f"{name}.md").read_text(encoding="utf-8")


def _front(name: str) -> dict[str, str]:
    head = _text(name).split("---", 2)[1]
    out = {}
    for line in head.strip().splitlines():
        key, _, val = line.partition(":")
        out[key.strip()] = val.strip()
    return out


def _judge_block() -> dict:
    m = re.search(r"```judge-json[ \t]*\r?\n(.*?)```", _text("mockup-judge"), re.S)
    assert m, "mockup-judge.md 에 judge-json 틀이 없다"
    return json.loads(m.group(1))


def _duties() -> list[str]:
    body = _text("mockup-judge").split("하는 일:", 1)[1].split("지키는 것:", 1)[0]
    return re.findall(r"^(\d+)\. ", body, re.M)


def test_judge_has_no_edit_or_write_tool():
    tools = {t.strip() for t in _front("mockup-judge")["tools"].split(",")}
    assert tools == {"Read", "Grep", "Glob", "Bash"}
    assert not tools & {"Edit", "Write", "NotebookEdit"}


def test_judge_name_matches_subagent_type():
    assert _front("mockup-judge")["name"] == "mockup-judge"


def test_judge_json_template_has_goal_checks_and_new_areas():
    block = _judge_block()
    assert {"card", "verdicts", "goal_checks", "new_areas", "outside_cover", "unclear_words"} <= set(block)
    assert {"target", "measures", "counterexample", "result"} <= set(block["goal_checks"][0])


def test_judge_json_template_is_readable_by_hook():
    """훅이 판정 보고를 읽는 정규식(judge_plan.py `_BLOCK_RE` — judge.py 는 judge_plan 의 `_parse` 를 가져다 쓴다)으로 틀이 읽히는지."""
    src = (REPO / ".claude" / "hooks" / "orderkeep" / "judge_plan.py").read_text(encoding="utf-8")
    pat = re.search(r'_BLOCK_RE = re\.compile\(r"(.+?)", re\.S\)', src)
    assert pat
    m = re.search(pat.group(1), _text("mockup-judge"), re.S)
    assert m and json.loads(m.group(1))["card"]


def test_judge_has_eleven_duties_in_order():
    assert _duties() == [str(i) for i in range(1, 12)]


def test_judge_duty_eleven_covers_new_partial_templates():
    body = _text("mockup-judge").split("\n11. ", 1)[1].split("\n", 1)[0]
    assert "새 조각 템플릿" in body
    assert "new_areas" in body


def test_judge_keeps_shots_out_of_work_folder():
    """판정 일꾼이 작업 폴더에 사진 · 임시 파일을 남기면 작업 폴더 지문이 달라져 제 판정이 버려진다([E1])."""
    rules = _text("mockup-judge").split("지키는 것:", 1)[1]
    line = next((x for x in rules.splitlines() if x.startswith("- 사진 · 임시 파일은")), "")
    assert "docs/harness/runtime/tasks/<카드>/" in line and "scratchpad" in line
    for folder in ("screenshots/", "output/", "test-results/", "tmp/", ".playwright/"):
        assert f"`{folder}`" in line
    assert "판정이 스스로 버려진다" in line


@pytest.mark.parametrize("name", FOUR)
def test_korean_rule_line_is_verbatim(name):
    assert KOREAN_RULE in _text(name)


@pytest.mark.parametrize("name", FOUR)
def test_ui_words_line_present(name):
    assert UI_LINE in _text(name)


def test_reviewer_returns_would_labels_as_label_json():
    assert "`would` 라벨은 보고 글 끝의 `label-json` 덩어리로 돌려준다(파일에 적지 않는다)" in _text("reviewer")


@pytest.mark.parametrize("name", ("fixer", "reviewer", "planner"))
def test_workers_read_mockup_rows_first_and_report_compare_path(name):
    text = _text(name)
    assert "시안 칸이 있으면 그 줄부터 읽는다" in text
    assert "비교 보고서 경로를 보고에 넣는다" in text


def test_planner_gives_one_screen_to_one_worker():
    assert "한 화면은 한 일꾼에게 준다" in _text("planner")


@pytest.mark.parametrize("name", FOUR)
def test_no_hanja(name):
    assert not re.search("[\u4e00-\u9fff]", _text(name))
