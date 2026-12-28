"""도면 작업실 [도면 전달] 창 — '교체' 로 보내는데 바뀌지 않고 남는 기존 도면을 보내기 전에 알린다(운영 주문 6480).

화면 계약 시험: 템플릿 인라인 ``leftoverNotice`` 를 꺼내 node 로 돌려 글을 확인하고, 생산 단계 확인 창 쪽(extra)도 본다.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support.asset_urls import asset_url_call
from tests.support.drawing_detail_paths import TRANSFER_FIX_SCRIPT, detail_body_text, old_inline_script

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = old_inline_script()
FIX_JS = (ROOT / "static/js/drawing/workbench-transfer-fix.js").read_text(encoding="utf-8")

FILES = [
    {"key": "k/1", "filename": "도면_가_1.png"},
    {"key": "k/2", "filename": "도면_가_2.png"},
    {"key": "k/3", "filename": "도면_가_3.png"},
    {"key": "k/4", "filename": "도면_가_4.png"},
]


def _fn_source() -> str:
    m = re.search(r"    function leftoverNotice\(.*?\n    }\n", TEMPLATE, re.S)
    assert m, "leftoverNotice 함수가 템플릿에 없다"
    return m.group(0)


def _run(mode: str, targets: list, picked: list, files: list | None = None) -> str:
    if not shutil.which("node"):
        pytest.skip("node 없음")
    script = (
        "const drawingFiles = " + json.dumps(files if files is not None else FILES, ensure_ascii=False) + ";\n"
        + _fn_source()
        + "\nconsole.log(JSON.stringify(leftoverNotice("
        + json.dumps(mode) + "," + json.dumps(targets) + "," + json.dumps(picked) + ")));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def test_replace_with_two_picked_of_four_names_the_two_that_stay():
    text = _run("REPLACE", [], ["k/1", "k/2"])
    assert text.startswith("3번 · 4번 도면(도면_가_3.png, 도면_가_4.png)은 바뀌지 않고 그대로 남아요.")
    assert "전달 모드를 '전체 교체'로 바꿔 주세요" in text


def test_target_cards_and_new_pick_count_as_changed():
    assert _run("REPLACE", ["k/1", "k/2", "k/3"], ["NEW", ""]).startswith("4번 도면(도면_가_4.png)은")
    assert _run("REPLACE", ["k/1", "k/2", "k/3", "k/4"], []) == ""


def test_append_and_replace_all_say_nothing():
    assert _run("APPEND", [], []) == ""
    assert _run("REPLACE_ALL", [], []) == ""


def test_wizard_sheet_drawings_are_not_counted_so_no_false_warning():
    files = [dict(f, sheet_id="s%d" % i) if i >= 2 else f for i, f in enumerate(FILES)]
    assert _run("REPLACE", [], ["k/1", "k/2"], files) == ""


def test_many_leftovers_are_shortened():
    files = [{"key": "k/%d" % i, "filename": "f%d.png" % i} for i in range(1, 6)]
    text = _run("REPLACE", [], ["k/1"], files)
    assert text.startswith("2번 · 3번 · 4번 · 5번 도면(f2.png, f3.png 외 2장)은")


def test_submit_transfer_adds_the_notice_for_both_paths():
    assert "leftoverNotice(mode, replaceTargetKeys, fix ? fix.picked() : [])" in TEMPLATE
    assert "if (leftover && !fix) confirmMsg += " in TEMPLATE            # 그 밖 단계: 지금 확인 글 꼬리
    assert "fix.confirmSend(confirmMsg + (leftover" in TEMPLATE and ", leftover)" in TEMPLATE   # 생산 단계: 확인 창 한 줄
    assert asset_url_call(TRANSFER_FIX_SCRIPT) in detail_body_text()
    assert "function confirmSend(oldText, extra)" in FIX_JS and "picked: picked," in FIX_JS
