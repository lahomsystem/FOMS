"""공장 태블릿 앱 다리(proto 1 · 약속 정본 android/foms-tablet/BRIDGE.md) — 웹 쪽 foms-production-pen-native.js.

서버가 그린 진짜 생산 판 위에서 보기 JS · 쓰기 JS 를 node 로 돌린다(tests/support/production_pen_node_checks.js).
- 크롬(FomsTabletApp 없음)은 다리 파일을 안 받고 앱에 한 마디도 안 보낸다.
- 같은 점 목록이면 웹 펜 길로 그은 기록과 앱 stroke 로 넣은 기록이 똑같다(펜 · 형광펜) — 저장 payload 까지.
- 앱 진단 요약(diag)은 쓰기 화면을 안 열어도 pen-log 규칙대로 20획씩 보낸다(앱 진단 화면 요약 꼴은 그대로).
- 저장 중(lock)에 온 stroke 는 넣지 않고 ack 도 안 한다.
"""

from __future__ import annotations

import re

from tests.domains.test_production_pen_record_screen import JS, _page, _payload, _run, cohort  # noqa: F401 — cohort 는 fixture

OPEN = [{"do": "open", "no": 2}, {"do": "write"}]
READY = {"do": "native", "msg": {"t": "ready", "proto": 1, "app": "0.2.0"}}
PTS = [[100, 100], [150, 120], [200, 160], [260, 200], [320, 230]]
APP = {"native": True, "app": {"proto": 1}}
KEY = re.compile(r"^[a-z]{1,8}$")
STR = re.compile(r"^[a-z0-9_.-]{1,24}$")


def _stroke(i: int, pts=PTS) -> dict:
    return {"do": "native", "msg": {"t": "stroke", "id": i, "pts": pts}}


def _saved(out: list[dict]) -> list[dict]:
    write = next(w for w in out[-1]["writes"] if w["form"])
    return _payload(write)["objects"]


def test_크롬은_다리_파일을_안_받고_앱에_보내는_말이_없다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "pointer", "type": "pen", "path": PTS}], native=True)
    assert not any("pen-native" in src for src in out[-1]["loaded"])
    assert out[-1]["native"] == {"sent": [], "state": None}
    assert len(out[-1]["objs"]) == 1  # 웹 펜은 그대로


def test_앱이면_화면을_열_때_받고_hello_뒤_ready_전에는_웹_펜_그대로(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "pointer", "type": "pen", "path": PTS}, READY], **APP)
    first, _write, drawn, ready = out
    assert [s for s in first["loaded"] if "pen-native" in s] and "pen-native" in first["loaded"][0]  # 쓰기 화면 전에 받는다
    assert first["native"]["sent"] == [{"t": "hello", "proto": 1}]
    assert drawn["native"]["sent"] == [{"t": "hello", "proto": 1}] and len(drawn["objs"]) == 1  # ready 전 — 웹 펜이 긋는다
    opened = ready["native"]["sent"][1]
    assert opened["t"] == "open" and opened["tool"] == "pen" and opened["dpr"] == 2 and opened["alpha"] == 1
    assert set(opened["rect"]) == {"x", "y", "w", "h"} and opened["base_w"] > 0 and opened["base_h"] > 0
    # 12-17 앱 0.3.8+ 펜 문턱 — 웹 한 곳(GATE)에서 보낸다. revive_px 10(12-19) = 다시 누른 자리가 10칸 안이면 잇는다
    # 12-19 앱 0.4.0 이어 붙이기 — 올도큐브에서 잰 숫자로 켬 — 기기가 끊은 조각 100ms·55px 안, 따로 쓴 획 145ms 이상
    assert opened["gate"] == {"on": 0.09, "off": 0.09, "confirm": 0.2, "revive_px": 10, "stitch_ms": 100, "stitch_px": 60}
    # 12-16 확대해도 위 메뉴는 펜이 안 먹게 — 보이는 그림 칸(svg ∩ 칸)을 따로 보낸다(앱 0.3.7+)
    assert set(opened["clip"]) == {"x", "y", "w", "h"} and opened["clip"]["w"] <= opened["rect"]["w"] + 0.1
    assert ready["native"]["state"]["open"] is True and ready["native"]["state"]["lock"] is False


def test_같은_점이면_웹_펜과_앱_stroke_기록이_똑같다_펜_형광펜(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    for tool in ([], [{"do": "tool", "v": "marker"}]):
        web = _run(page, OPEN + tool + [{"do": "pointer", "type": "pen", "path": PTS}, {"do": "btn", "v": "save"}])
        app = _run(page, OPEN + tool + [READY, _stroke(1), {"do": "btn", "v": "save"}], **APP)
        drawn = app[-2]
        assert drawn["objs"] == web[-2]["objs"] and len(drawn["objs"]) == 1, tool
        assert drawn["native"]["sent"][-1] == {"t": "ack", "id": 1}
        assert drawn["native"]["state"]["objs"] == _saved(web) == _saved(app), tool
        if tool:
            sent_tool = next(m for m in app[-1]["native"]["sent"] if m["t"] in ("open", "tool") and m["tool"] == "marker")
            obj = _saved(app)[0]
            assert (sent_tool["color"], sent_tool["width"], sent_tool["alpha"]) == (obj["stroke"], obj["strokeWidth"], obj["opacity"])


def test_앱이_펜을_맡으면_웹_펜은_버리고_손가락_마우스_feed_는_받는다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [READY,
                             {"do": "pointer", "type": "pen", "path": PTS},
                             {"do": "pointer", "type": "mouse", "path": [[100, 500], [300, 520]]},
                             _stroke(5), _stroke(5),
                             {"do": "tool", "v": "erase"},
                             {"do": "native", "msg": {"t": "feed", "kind": "down", "x": 300, "y": 520}},
                             {"do": "native", "msg": {"t": "feed", "kind": "up", "x": 300, "y": 520}}], **APP)
    pen, mouse, once, twice, erase_tool, _down, up = out[3:]
    assert pen["objs"] == [] and len(mouse["objs"]) == 1
    assert len(once["objs"]) == 2 and len(twice["objs"]) == 2  # 같은 번호는 다시 안 넣고 ack 만
    assert twice["native"]["sent"][-2:] == [{"t": "ack", "id": 5}, {"t": "ack", "id": 5}]
    assert erase_tool["native"]["sent"][-1]["t"] == "tool" and erase_tool["native"]["sent"][-1]["tool"] == "eraser"
    assert len(up["objs"]) == 1  # feed 지우개가 마우스 선을 지웠다


def test_저장_중_lock_이면_stroke_를_안_넣고_ack_도_안_한다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    refused = {"ok": False, "kind": "network", "status": 0, "data": None, "message": "끊김"}
    out = _run(page, OPEN + [READY, _stroke(1), {"do": "btn", "v": "save"}, _stroke(2), {"do": "release"}, _stroke(3)],
               writes=[{"hold": True}, refused], **APP)
    _r, first, saving, locked_try, released, after = out[2:]
    assert saving["native"]["sent"][-1] == {"t": "lock", "on": True} and saving["native"]["state"]["lock"] is True
    assert len(locked_try["objs"]) == 1 and {"t": "ack", "id": 2} not in locked_try["native"]["sent"]
    assert {"t": "lock", "on": False} in released["native"]["sent"][len(saving["native"]["sent"]):]
    assert len(after["objs"]) == 2 and after["native"]["sent"][-1] == {"t": "ack", "id": 3}


def test_앱_진단_요약은_쓰기_화면_전에도_pen_log_규칙대로_20획씩_보낸다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    shape = {"src": "diag", "dev": "pen", "ph": "draw", "tool": "pen", "n": 42, "ms": 380, "pmax": 0.82, "pmin": 0.05,
             "p": [0.1, 0.5, 0.8], "d": [3, 4, 5], "gate": "ok", "tail": 1, "tailpx": 6.5, "held": 0, "fing": 0, "tmaj": 12}
    bad = {"Bad": 1, "toolongkey": 2, "s": "한글", "big": 2e6, "list": list(range(65)), "ok": True, "n": 3}
    strokes = [shape] + [{"n": i, "src": "app"} for i in range(24)] + [bad]
    out = _run(page, [{"do": "native", "msg": {"t": "diag", "strokes": strokes}},
                      {"do": "native", "msg": {"t": "diag", "strokes": [{"Bad": 1}]}}], **APP)
    logs = [w for w in out[-1]["writes"] if w["url"] == "/api/production/pen-log"]
    assert out[0]["editing"] is False and len(logs) == 2  # 26획 → 20 + 6, 규칙에 하나도 안 맞는 획만 온 diag 는 안 보낸다
    assert [len(w["json"]["strokes"]) for w in logs] == [20, 6]
    assert logs[0]["json"]["strokes"][0] == shape  # 앱 진단 화면 요약 꼴은 그대로
    assert logs[1]["json"]["strokes"][-1] == {"ok": 1, "n": 3}  # 규칙에 안 맞는 칸만 빠진다
    for w in logs:
        assert w["method"] == "POST" and w["headers"]["X-CSRFToken"] == "tok-1"
        assert w["json"]["dev"] == {"src": "app", "app": "0.2.0"} or w["json"]["dev"] == {"src": "app"}
        for s in w["json"]["strokes"]:
            assert 0 < len(s) <= 40
            for k, v in s.items():
                assert KEY.match(k)
                assert not isinstance(v, bool)
                assert (isinstance(v, str) and STR.match(v)) or isinstance(v, (int, float)) or (isinstance(v, list) and len(v) <= 64), (k, v)


def test_다리_JS_는_ES5_300줄_아래_innerHTML_인라인_스타일_없음() -> None:
    text = (JS / "foms-production-pen-native.js").read_text(encoding="utf-8")
    assert len(text.splitlines()) < 300
    assert not re.search(r"\b(const|let)\s|=>|innerHTML|style=\"|onerror|jQuery|\$\(", text)


def test_앱이_보낸_작은_글자_점은_화면_1px_로_거르지_않는다(client, cohort, monkeypatch, tmp_path) -> None:
    """12-15 사장님 "떼고 나서 모양이 바뀜" — 웹이 앱 점을 화면 1px 로 걸러 작은 글자 점이 열에 아홉 빠졌다."""
    page = _page(client, monkeypatch, tmp_path)
    zig = [[round(200 + i * 0.3, 1), 200 + (0.3 if i % 2 else 0)] for i in range(40)]
    app = _run(page, OPEN + [READY, _stroke(1, zig), {"do": "btn", "v": "save"}], **APP)
    pts = _saved(app)[0]["points"]
    assert len(pts) // 2 == len(zig), len(pts) // 2
