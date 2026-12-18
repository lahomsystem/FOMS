"""시안 칸 지문 맞추기 시험 — 설계서 2026-12-18-mockup-compare-root-fingerprint 3-2 · 3-3 · 3-4 · 8-1.

되는 것: 커밋 줄의 뿌리가 메인이어도 일한 폴더에서 화면 파일을 잰다 · 줄바꿈만 다르면 같은 파일로 본다 ·
판정은 그 판정 바로 앞의 비교로 확인한다. 대조군: 글자를 진짜 바꾸면 여전히 '다시 확인'.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(Path(__file__).parent))

import order_ledger as ol  # noqa: E402
import task_card_state_load as tcl  # noqa: E402
from test_task_card_state import Card, _status, env  # noqa: E402,F401  (env 는 시험 틀)
from tools.qa import mockup_compare as mc  # noqa: E402
from tools.qa import mockup_compare_report as mcr  # noqa: E402

REL = "templates/x/a.html"
MAIN = "C:/DEV/FOMS"


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _lf(body: bytes) -> bytes:
    return body.replace(b"\r\n", b"\n")


class World:
    """워크트리 하나(`work`)와 메인 폴더 하나(`main`)가 있는 카드. 장부의 마지막 지문은 커밋 줄(뿌리 = 메인, LF 지문)이다."""

    def __init__(self, env: Path, eol: bytes = b"\r\n") -> None:
        self.c = Card(env)
        self.work, self.main = env / "work", env / "main"
        self.eol = eol
        for root, text in ((self.work, "<p>가</p>{n}<p>나</p>{n}"), (self.main, "<p>메인의 옛 화면</p>{n}")):
            (root / "templates/x").mkdir(parents=True)
            (root / REL).write_bytes(text.format(n=eol.decode()).encode("utf-8"))
        mock = self.c.repo / "m.html"
        mock.write_text("<p>시안</p>", encoding="utf-8")
        self.c.ev("cover", mockup="m.html", lines="1-9", state="첫 화면", viewport="pc", data="",
                  sha=_sha(mock.read_bytes()), anchor="시안")
        self.n_report = 0
        self.log("edit", self.work, self.read())
        self.log("shell-commit", self.main, _lf(self.read()))  # 커밋 줄: 뿌리는 메인으로 적히고 지문은 LF

    def read(self) -> bytes:
        return (self.work / REL).read_bytes()

    def log(self, kind: str, root: Path, body: bytes, path: str = REL) -> None:
        ol.append(self.c._path("edits"), kind, "test", path=path, root=str(root), sha=_sha(body), tool_use_id="tu",
                  existed=True)

    def change(self, text: str) -> None:
        """작업 폴더의 파일을 진짜로 바꾸고(줄바꿈은 처음과 같게) 훅처럼 새 지문 줄 둘을 적는다."""
        (self.work / REL).write_bytes(text.replace("\n", self.eol.decode()).encode("utf-8"))
        self.log("edit", self.work, self.read())
        self.log("shell-commit", self.main, _lf(self.read()))

    def data(self):
        return tcl.load_card(self.c.name, self.c.repo)

    def compare(self, drop_lf: bool = False) -> None:
        """`mockup_compare.compare` 가 하는 것과 같게 보고서와 비교 줄을 적는다(`screen_shas` · `screen_shas_lf` 를 그대로 쓴다)."""
        data = self.data()
        self.n_report += 1
        report = ol.tasks_root() / self.c.name / "compare" / f"r{self.n_report}" / "report.json"
        report.parent.mkdir(parents=True)
        body = {"code": 0, "screen_shas": mc.screen_shas(data)}
        if not drop_lf:  # drop_lf 는 새 칸이 없던 옛 보고서
            body["screen_shas_lf"] = mcr.screen_shas_lf(data)
        report.write_text(json.dumps(body), encoding="utf-8")
        self.c.ev("compare", report=f"compare/r{self.n_report}/report.json", sha=_sha(report.read_bytes()), cover=1, code=0)

    def status(self) -> dict:
        return _status(self.c.state(), 1)


def test_work_roots_edit_row_beats_commit_row(env):
    w = World(env)
    assert tcl.work_roots(w.data()) == {REL: w.work}


@pytest.mark.parametrize("rows,want", [
    ([("shell", "W"), ("shell-commit", "M")], "W"),  # edit 가 없으면 마지막 shell 줄
    ([("shell-commit", "M")], "M"),  # 일한 줄이 하나도 없으면 커밋 줄
])
def test_work_roots_fallback_order(rows, want):
    roots = {"W": "C:/tmp/work", "M": MAIN}
    data = SimpleNamespace(edits=[{"k": k, "path": REL, "root": roots[r], "sha": "s"} for k, r in rows],
                           repo_root=Path("C:/card"))
    assert tcl.work_roots(data) == {REL: Path(roots[want])}


def test_work_roots_uses_main_work_folder_when_path_has_only_commit_row():
    """이 경로에 edit · shell 줄이 없으면 카드가 주로 일한 폴더를 쓴다(커밋 줄 뿌리보다 앞)."""
    rows = [{"k": "edit", "path": "foms/x.py", "root": "C:/tmp/work", "sha": "a"},
            {"k": "edit", "path": "foms/y.py", "root": "c:\\tmp\\work", "sha": "b"},
            {"k": "shell-commit", "path": REL, "root": MAIN, "sha": "c"}]
    data = SimpleNamespace(edits=rows, repo_root=Path("C:/card"))
    assert tcl.work_roots(data)[REL] == Path("C:/tmp/work")


def test_screen_shas_measures_work_folder_not_commit_row_root(env):
    w = World(env)
    assert mc.screen_shas(w.data()) == {REL: _sha(w.read())}


def test_crlf_file_with_lf_ledger_passes(env):
    w = World(env)
    assert tcl.last_shas(w.data())[REL] != _sha(w.read())  # 장부 지문은 LF 라 파일 그대로와 다르다
    w.compare()
    w.c.verdict(1)
    assert w.status()["status"] == "합격"


def test_compare_again_after_verdict_keeps_pass(env):
    w = World(env)
    w.compare()
    w.c.verdict(1)
    w.compare()  # 화면 그대로 비교만 한 번 더
    assert w.status()["status"] == "합격"


# ---------------------------------------------------------------- 대조군 — 여전히 잡혀야 하는 것

@pytest.mark.parametrize("eol", [b"\r\n", b"\n"], ids=["CRLF 파일", "LF 파일"])
def test_real_change_is_still_recheck(env, eol):
    w = World(env, eol)
    w.compare()
    w.c.verdict(1)
    assert w.status()["status"] == "합격"
    w.change("<p>가</p>\n<p>다른 글자</p>\n")  # 글자를 진짜 바꿨다
    assert w.status() == {**w.status(), "status": "다시 확인", "notes": ["비교 보고서 지문이 다름"]}


def test_main_folder_change_does_not_move_work_fingerprint(env):
    w = World(env)
    before = mc.screen_shas(w.data())
    (w.main / REL).write_bytes("<p>메인만 바뀜</p>\r\n".encode("utf-8"))
    assert mc.screen_shas(w.data()) == before
    assert mcr.screen_shas_lf(w.data()) == {REL: _sha(_lf(w.read()))}
    w.compare()
    w.c.verdict(1)
    assert w.status()["status"] == "합격"


def test_verdict_before_compare_is_not_pass(env):
    w = World(env)
    w.c.verdict(1)
    w.compare()  # 판정 뒤에 비교
    st = w.status()
    assert (st["status"], st["notes"]) == ("다시 확인", ["판정 전에 비교한 기록이 없음"])


def test_fix_screen_then_only_compare_does_not_revive_pass(env):
    w = World(env)
    w.compare()
    w.c.verdict(1)
    w.change("<p>가</p>\n<p>고친 화면</p>\n")
    w.compare()  # 고친 화면으로 비교만 다시 — 판정 일꾼은 이 화면을 본 적이 없다
    st = w.status()
    assert (st["status"], st["notes"]) == ("다시 확인", ["비교 보고서 지문이 다름"])
    w.c.verdict(1, agent="ag2")  # 다시 판정을 받으면 합격
    assert w.status()["status"] == "합격"


def test_old_report_without_lf_field_passes_when_file_is_same_now(env):
    w = World(env)  # CRLF 파일 + LF 장부 지문
    w.compare(drop_lf=True)
    w.c.verdict(1)
    assert w.status()["status"] == "합격"  # 장부와는 줄바꿈이 달라도 지금 파일이 보고서 그대로면 맞다


def test_other_window_change_after_my_edit_passes_when_judged_on_it(env):
    """다른 창이 같은 파일을 나중에 고쳐 장부 지문이 옛것이어도, 판정 때 찍은 파일이 지금 파일이면 합격(사장님 「지금 파일 기준」)."""
    w = World(env)
    (w.work / REL).write_bytes("<p>다른 창이 고친 화면</p>\r\n".encode("utf-8"))  # 이 카드 장부에는 줄이 없다
    w.compare()
    w.c.verdict(1)
    assert w.status()["status"] == "합격"
    (w.work / REL).write_bytes("<p>판정 뒤 또 바뀜</p>\r\n".encode("utf-8"))  # 대조군: 판정 뒤에 바뀌면 다시 확인
    assert w.status()["status"] == "다시 확인"


def test_old_report_with_same_raw_fingerprint_passes(env):
    w = World(env, b"\n")  # LF 파일이라 파일 그대로의 지문이 장부와 같다
    w.compare(drop_lf=True)
    w.c.verdict(1)
    assert w.status()["status"] == "합격"


def test_binary_file_gets_no_lf_fingerprint(env):
    w = World(env)
    png = "static/img/p.png"
    (w.work / "static/img").mkdir(parents=True)
    (w.work / png).write_bytes(b"\x89PNG\r\n\x1a\n\0\0\r\n")
    w.log("edit", w.work, (w.work / png).read_bytes(), path=png)
    shas, lf = mc.screen_shas(w.data()), mcr.screen_shas_lf(w.data())
    assert png in shas and png not in lf and REL in lf
