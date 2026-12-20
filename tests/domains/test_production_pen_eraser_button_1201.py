"""생산 도면 펜 기록 — 펜 옆 '지우개' 단추를 누른 채 문지르면 선이 지워진다(사장님 2026-12-01 답 101: "지우개 단추 = 지우기로").

* 규격 값(W3C Pointer Events 표 — 펜 지우개 단추 button 5 · buttons 32)이 닿은 채 오면, 고른 도구(펜 · 형광펜 · 텍스트 · 화살표)와 상관없이
  그 닿음 동안만 지우개다 — 화면의 지우개 도구와 같은 규칙(댄 것 하나 통째로, 되돌리기도 같은 꼴). 떼면 원래 도구, 도구 단추 고른 꼴은 그대로.
* 뜬 채 지우개 값(buttons 0 인 button 5 · 필압이 문턱 아래인 buttons 32)은 아무 일 없음. 닿음 문 문턱(P_ON · P_KEEP · P_PART)은 그대로.
* 대조군: 보통 닿음(buttons 1)은 지금처럼 쓴다 · 옆 단추(buttons 2 · 3) · 마우스 오른쪽 · 손가락은 지금 그대로.
* 진단 띠(?pendebug=1) 사건 줄은 지우개로 받은 닿음을 '지우개'로 적는다.
크롬은 안드로이드 MotionEvent TOOL_TYPE_ERASER 를 pointerType 'pen' · 닿은 동안 buttons 32 · pointerdown button 5 로 넘긴다
(크로미움 pointer_event_factory.cc). 도우미(_page · _run)는 test_production_pen_record_screen 것을 쓴다.
"""
from __future__ import annotations

import re

from tests.domains.test_production_pen_record_screen import JS, _page, _run, cohort  # noqa: F401 — cohort 는 fixture

OPEN = [{"do": "open", "no": 2}, {"do": "write"}]


def _e(t, x, y, b=1, p=0.5, btn=None, k="pen", pid=7):
    o = {"t": "pointer" + t, "k": k, "x": x, "y": y, "b": b, "p": p, "id": pid}
    if btn is not None:
        o["btn"] = btn
    return o


def ev(*items):
    return {"do": "ev", "list": list(items)}


def line(y, pid=7, b=1):
    """펜 끝으로 그은 선 하나(필압을 주는 펜) — 100 · 200 · 300, y."""
    return ev(_e("down", 100, y, b=b, pid=pid), _e("move", 200, y, b=b, pid=pid), _e("move", 300, y, b=b, pid=pid), _e("up", 300, y, b=0, p=0, pid=pid))


def rub(x, y, x2=None, pid=7):
    """지우개 단추를 누른 채 닿아 문지름 — 크롬이 주는 꼴(down button 5 · buttons 32, move buttons 32, up button 5 · buttons 0)."""
    x2 = x + 40 if x2 is None else x2
    return ev(_e("down", x, y, b=32, btn=5, pid=pid), _e("move", x2, y, b=32, pid=pid), _e("up", x2, y, b=0, p=0, btn=5, pid=pid))


def _pts(snap) -> list[str]:
    return [o["points"] for o in snap["objs"]]


A = "100,100 200,100 300,100"
B = "100,400 200,400 300,400"
C = "100,700 200,700 300,700"


def test_지우개_단추로_닿으면_펜_도구여도_댄_선_하나가_지워지고_떼면_다시_펜(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [line(100), line(400), rub(200, 105), line(700), {"do": "btn", "v": "undo"}, {"do": "btn", "v": "undo"}])
    _a, _b, rubbed, after, undo1, undo2 = out[2:]
    assert _pts(rubbed) == [B] and rubbed["inking"] is False  # 댄 선 하나만 통째로
    assert rubbed["tool"] == "pen" and rubbed["colors_off"] is False and rubbed["widths_off"] is False  # 도구 단추 고른 꼴은 그대로
    assert rubbed["save"]["disabled"] is False and rubbed["undo"] is False
    assert _pts(after) == [B, C] and after["objs"][-1]["stroke"] == "#e11d1d"  # 떼면 원래 도구(펜 · 빨강)
    assert _pts(undo1) == [B] and _pts(undo2) == [A, B]  # 되돌리기 한 번 = 지운 획 하나 통째로 되살림


def test_지우개_단추_획은_화면의_지우개_도구로_지운_것과_값_되돌리기가_같다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    tail = [line(700), {"do": "btn", "v": "undo"}, {"do": "btn", "v": "undo"}, {"do": "btn", "v": "redo"}]
    by_button = _run(page, OPEN + [line(100), line(400), rub(200, 105, x2=200)] + tail)
    plain = ev(_e("down", 200, 105), _e("move", 200, 105), _e("up", 200, 105, b=0, p=0))
    by_tool = _run(page, OPEN + [line(100), line(400), {"do": "tool", "v": "erase"}, plain, {"do": "tool", "v": "pen"}] + tail)
    keys = ("objs", "undo", "redo", "save")

    def pick(snaps):
        return [{k: s[k] for k in keys} for s in snaps]

    # 지우개 단추: 선 · 선 · 지움 · 선 · 되돌리기 둘 · 다시 하기 ↔ 지우개 도구: 선 · 선 · (도구) · 지움 · (도구) · 선 · 되돌리기 둘 · 다시 하기
    assert pick(by_button[2:]) == pick(by_tool[2:4] + [by_tool[5]] + by_tool[7:])
    assert by_button[4]["tool"] == "pen" and by_tool[5]["tool"] == "erase"


def test_형광펜_텍스트_화살표를_골라도_지우개_단추면_지우고_고른_도구는_그대로(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [line(100), line(400), line(700),
                             {"do": "tool", "v": "text"}, rub(200, 105),
                             {"do": "tool", "v": "arrow"}, rub(200, 405),
                             {"do": "tool", "v": "marker"}, rub(200, 705)])
    _a, _b, _c, _t, by_text, _r, by_arrow, _m, by_marker = out[2:]
    assert _pts(by_text) == [B, C] and by_text["text_open"] is False and by_text["tool"] == "text"  # 글 칸이 안 열린다
    assert _pts(by_arrow) == [C] and by_arrow["tool"] == "arrow"  # 화살표가 안 생긴다
    assert by_marker["objs"] == [] and by_marker["tool"] == "marker" and by_marker["colors_off"] is False  # 12-20 형광펜도 색을 고른다


def test_뜬_채_지우개_값은_아무_일_없고_pointerdown_없이_지우개로_닿으면_그때부터_지운다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [line(100), line(400),
                             ev(_e("down", 200, 105, b=0, p=0, btn=5), _e("move", 250, 105, b=32, p=0), _e("move", 200, 100, b=32, p=0.02),
                                _e("up", 200, 100, b=0, p=0, btn=5)),  # 뜬 지우개 — button 5 · buttons 0 / buttons 32 인데 필압 0 · 문턱 아래
                             ev(_e("down", 200, 105, b=32, p=0.03, btn=5), _e("up", 200, 105, b=0, p=0, btn=5)),  # 문턱(0.05) 아래 누름
                             {"do": "btn", "v": "undo"}])
    _a, _b, hover, weak, undo = out[2:]
    assert _pts(hover) == [A, B] and hover["inking"] is False
    assert _pts(weak) == [A, B] and weak["inking"] is False
    assert _pts(undo) == [A]  # 되돌리기 한 번 = 마지막 선 — 뜬 지우개는 빈 획을 안 쌓는다
    out = _run(page, OPEN + [line(100), line(400),
                             ev(_e("down", 150, 405, b=0, p=0, btn=5), _e("move", 200, 405, b=32, p=0.5), _e("move", 250, 405, b=32, p=0.5),
                                _e("up", 250, 405, b=0, p=0, btn=5)),  # 뜬 채 내려왔다가 pointerdown 없이 닿음 → 그때부터 지움
                             ev(_e("down", 100, 700), _e("move", 200, 700), _e("move", 250, 750, b=0, p=0)),  # 펜 선 — 떴는데 pointerup 이 안 옴
                             ev(_e("move", 200, 105, b=32), _e("move", 250, 105, b=32), _e("up", 250, 105, b=0, p=0, btn=5)),  # pointerdown 없이 지우개로 닿음
                             line(900)])
    _a, _b, late, lifted, late2, after = out[2:]
    assert _pts(late) == [A] and late["inking"] is False and late["tool"] == "pen"
    assert _pts(lifted) == [A, "100,700 200,700"] and _pts(late2) == ["100,700 200,700"] and late2["inking"] is False
    assert _pts(after) == ["100,700 200,700", "100,900 200,900 300,900"]  # 떼면 원래 도구


def test_대조군_보통_닿음_옆_단추_마우스_오른쪽_손가락은_지금_그대로(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [line(100),
                             line(400, b=3),  # 닿은 채 옆 단추(buttons 1 + 2) — 지금처럼 쓴다
                             ev(_e("down", 200, 105, b=2, p=0, btn=2), _e("move", 250, 105, b=2, p=0), _e("up", 250, 105, b=0, p=0, btn=2)),  # 뜬 채 옆 단추
                             ev(_e("down", 200, 105, b=2, p=0.5, btn=2, k="mouse", pid=1), _e("move", 250, 105, b=2, k="mouse", pid=1),
                                _e("up", 250, 105, b=0, p=0, btn=2, k="mouse", pid=1)),  # 마우스 오른쪽
                             {"do": "pointer", "type": "touch", "path": [[200, 100], [250, 100]]},  # 손가락 = 안 씀 · 안 지움
                             ev(*[dict(o, k="mouse") for o in line(700, pid=1)["list"]])])  # 마우스 왼쪽 = 쓴다
    one, barrel, hover2, right, finger, mouse = out[2:]
    assert _pts(one) == [A] and _pts(barrel) == [A, B]
    for snap in (hover2, right, finger):
        assert _pts(snap) == [A, B], snap["do"]
    assert _pts(mouse) == [A, B, C] and mouse["tool"] == "pen"


def test_진단_띠는_지우개로_받은_닿음을_지우개로_적는다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    search = "?day=2026-12-01&pendebug=1"
    plain = _run(page, OPEN + [line(100)], search=search)
    assert "지우개" not in plain[-1]["dbg"]["text"]  # 보통 닿음 줄은 '닿음' 그대로
    out = _run(page, OPEN + [line(100), rub(200, 105)], search=search)
    text = out[-1]["dbg"]["text"]
    for word in ("pointerdown pen b32", "pointermove pen b32", "지우개", "pointerdown pen b1", "닿음"):
        assert word in text, (word, text)
    assert re.search(r"pointerdown pen b32 p0\.50 \S+ id7 지우개", text), text


def test_원문_계약_문턱_그대로_줄_수() -> None:
    touch = (JS / "foms-production-pen-touch.js").read_text(encoding="utf-8")
    ink = (JS / "foms-production-pen-ink.js").read_text(encoding="utf-8")
    live = (JS / "foms-production-pen-live.js").read_text(encoding="utf-8")
    for word in ("P_ON = 0.05;", "P_KEEP = 0.035;", "P_PART = 0.3;", "NEAR_MS = 600;", "PALM_R = 40;"):
        assert word in touch, word  # 닿음 문 필압 문턱 · 손날 문 숫자는 안 바꾼다
    for name, src in (("touch", touch), ("ink", ink), ("live", live)):
        assert len(src.splitlines()) < 300, name
        assert "=>" not in src and not re.search(r"(?<![\w.])(const|let)\s", src), name  # ES5 꼴
    assert "rub: rub" in touch and "t.rub(e)" in ink and "t.rub(e)" in live
