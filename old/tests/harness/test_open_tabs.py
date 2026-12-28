"""배포 전에 열어 둔 탭 확인 도구(tools/qa/open_tabs.py)가 멈출 표시를 찾아내는지 본다."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tools.qa.open_tabs import lost_marks, main

SCRIPT = """
if (box.dataset.orderActive !== 'true') return;
document.getElementById('undated').hidden = true;
form.querySelector('[name="memo"]').focus();
root.querySelector('.card-open');
"""
PAGE = '<div id="undated" data-order-active="true" class="card {% if x %}card-open{% endif %}"><input name="memo"><b id="unread" name="get"></b></div>'


def _lost(*after: str) -> list[tuple[str, str]]:
    """첫 화면을 바꾸고 나머지 화면을 더했을 때 사라진 표시."""
    new = {f"{number}.html": html for number, html in enumerate(after)}
    return [tuple(one.mark) for one in lost_marks({"0.html": PAGE}, new, {"page.js": SCRIPT})]


@pytest.mark.parametrize(
    ("gone", "lost"),
    [
        (' data-order-active="true"', ("data", "data-order-active")),
        ('id="undated" ', ("id", "undated")),
        ('name="memo"', ("name", "memo")),
        ("card-open", ("class", "card-open")),
    ],
)
def test_a_mark_that_the_old_script_reads_is_reported(gone, lost):
    assert _lost(PAGE.replace(gone, "")) == [lost]


def test_a_mark_left_only_in_a_comment_is_gone():
    kept = PAGE.replace(' data-order-active="true"', "")
    assert _lost("{# " + PAGE + " #}" + kept) == [("data", "data-order-active")]


def test_marks_nobody_reads_and_moved_classes_are_fine():
    """아무도 읽지 않는 표시와, 다른 화면으로 옮긴 class 는 적지 않는다."""
    unread = '<b id="unread" name="get"></b>'
    assert _lost(PAGE.replace("card-open", "").replace(unread, ""), '<i class="card-open"></i>') == []
    assert _lost(PAGE) == []


def _git(root: Path, *words: str) -> None:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null"]
    subprocess.run(["git", *who, "-C", str(root), *words], capture_output=True, check=True)


def test_it_compares_two_commits(tmp_path, capsys):
    """두 커밋을 견줘 표시마다 한 줄을 적는다. 파일째 지운 화면은 한 줄로 묶고, 다른 화면에 남은 class 는 세지 않는다."""
    for name, text in (("static/js/page.js", SCRIPT), ("templates/a.html", PAGE), ("templates/b.html", PAGE)):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "운영에 있는 것")
    (tmp_path / "templates/a.html").write_text(PAGE.replace('id="undated" ', ""), encoding="utf-8")
    (tmp_path / "templates/b.html").unlink()
    _git(tmp_path, "commit", "-qam", "올릴 것")

    assert main(["HEAD~1"], root=tmp_path) == 1
    assert capsys.readouterr().out.splitlines() == [
        "templates/a.html · id undated · 읽는 곳: static/js/page.js",
        "templates/b.html (지운 파일) · 표시 3개 · 읽는 곳: static/js/page.js",
        "사라진 표시 가운데 옛 스크립트가 읽는 것 4개",
    ]
    assert main(["HEAD", "HEAD"], root=tmp_path) == 0
