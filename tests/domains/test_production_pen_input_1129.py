"""생산 도면 펜 기록 — 펜 입력 결함 둘(사장님 2026-11-29 운영 태블릿에서 써 보신 뒤: "화면에 닿지않아도 그려짐" ·
"손 날이 화면에 닿고도 펜 필기가 가능해야돼").

* 닿음 문(foms-production-pen-touch.js · pen-ink.js down / move 맨 앞): 펜 끝이 닿아 있을 때만 선이 는다 — 펜 = buttons & 1 과 필압 > 0
  (필압을 한 번이라도 준 펜만 — 늘 0 을 주는 펜은 단추만 본다), 마우스 = buttons & 1. pointerup 을 놓쳐도 떠서 온 사건(buttons 0)에서 선을
  끝내고, pointerdown 없이 다시 닿으면 새 선. lostpointercapture 도 선을 끝낸다.
* 손날 문(같은 파일 · parts-zoom.js usable): 쓰는 화면에서 펜이 쓰는 중 · 펜 사건(뜸 포함)이 0.6초 안에 왔음 · 닿은 반지름 40px 넘음 —
  셋 중 하나면 그 손(손 사건 묶음 전체, 다 뗄 때까지)은 손짓으로 받지 않는다. 펜이 멀어진 뒤 손가락 끌기 · 두 손가락 키우기는 지금처럼.
  보기 화면(쓰기 아님) 손짓은 지금 그대로.
* 진단 띠(?pendebug=1): 쓰기 화면에서만 사건 줄 · 세는 수. 같은 주소에서만 획 요약을 펜 진단 로그(POST /api/production/pen-log)로 보낸다
  (12-10 사장님 "서버에서 실시간 확인" — pen-touch.js 는 모으기만, 보내기는 pen.js). 주소에 없으면 요청 0 — 단 2026-12-10 ~ 12-24(KST)
  동안은 주소 없이도 로그만 보낸다(사장님 "주소쓰기 너무 힘들어 그냥 니가 주소에 박아 줘"; 띠는 여전히 주소에서만, 날짜 지나면 저절로 꺼짐).
* 펜이 닿을 때 다시 쓰는 것(사장님 11-29 "펜으로 쓸때 딜레이가 있다"): 값이 같은 단추는 그대로 두고 그림 칸은 번쩍이지 않는다.
  선을 그리는 몫은 test_production_pen_live.py.
도우미(_page · _run)는 test_production_pen_record_screen 것을 쓴다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from tests.domains.test_production_pen_record_screen import JS, LINE_A, LINE_B, ROOT, _page, _run, cohort  # noqa: F401 — cohort 는 fixture
from tests.support.node_check_runners import run_node_check
from tests.support.production_css import value

OPEN = [{"do": "open", "no": 2}, {"do": "write"}]
BAR_CHECK = ROOT / "tests/support/production_pen_bar_write_node_checks.js"


def _p(t, x, y, b=1, p=0.5, k="pen", pid=7):
    return {"t": "pointer" + t, "k": k, "x": x, "y": y, "b": b, "p": p, "id": pid}


def _t(t, all_, ch):
    return {"t": "touch" + t, "all": all_, "ch": ch}


def ev(*items):
    return {"do": "ev", "list": list(items)}


def wait(ms=1000):
    return {"do": "wait", "ms": ms}


# 두 손가락 벌리기 — 1배 → 2배(가운데 400, 300)
PINCH = ev(_t("start", [[1, 340, 300, 8], [2, 460, 300, 8]], [[1, 340, 300, 8], [2, 460, 300, 8]]),
           _t("move", [[1, 280, 300, 8], [2, 520, 300, 8]], [[1, 280, 300, 8], [2, 520, 300, 8]]),
           _t("end", [], [[1, 280, 300, 8], [2, 520, 300, 8]]))


def _drag(tid, r, x0=400, y0=300, steps=((-30, -10), (-60, -20))):
    out = [_t("start", [[tid, x0, y0, r]], [[tid, x0, y0, r]])]
    out += [_t("move", [[tid, x0 + dx, y0 + dy, r]], [[tid, x0 + dx, y0 + dy, r]]) for dx, dy in steps]
    last = [tid, x0 + steps[-1][0], y0 + steps[-1][1], r]
    return out + [_t("end", [], [last])]


def _pts(snap) -> list[str]:
    return [o["points"] for o in snap["objs"]]


def test_펜을_떼고_pointerup_을_놓쳐도_뜬_사건에서_선이_끝나고_다시_닿으면_새_선(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [
        ev(_p("down", 100, 100), _p("move", 150, 100), _p("move", 200, 100),
           _p("move", 250, 100, b=0, p=0), _p("move", 300, 150, b=0, p=0), _p("move", 350, 200, b=0, p=0)),  # 떴는데 pointerup 이 안 옴
        ev(_p("move", 400, 300), _p("move", 450, 300), _p("up", 450, 300, b=0, p=0)),  # 다시 닿음(pointerdown 없이) → 새 선
        {"do": "tool", "v": "arrow"},
        ev(_p("down", 100, 600), _p("move", 300, 600), _p("move", 500, 600, b=0, p=0), _p("move", 700, 700, b=0, p=0)),  # 화살표도 같은 문
        {"do": "tool", "v": "erase"},
        ev(_p("down", 900, 900, b=0, p=0), _p("move", 150, 100, b=0, p=0)),  # 뜬 지우개는 안 지운다
    ])
    lifted, again, _tool, arrow, _tool2, erase = out[2:]
    assert _pts(lifted) == ["100,100 150,100 200,100"] and lifted["inking"] is False  # 뜬 세 점은 안 붙는다
    assert _pts(again) == ["100,100 150,100 200,100", "400,300 450,300"] and again["inking"] is False
    assert _pts(arrow)[-1] == "100,600 300,600" and arrow["inking"] is False  # 뜬 끝점으로 화살표가 안 늘어난다
    assert len(erase["objs"]) == 3


def test_뜬_펜만_오면_선_0_필압_0_누름도_안_쓴다_늘_0_인_펜은_쓴다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [
        ev(_p("move", 100, 100, b=0, p=0), _p("move", 200, 100, b=0, p=0), _p("move", 300, 100, b=0, p=0)),  # 뜬 펜만
        ev(_p("down", 100, 100, p=0.6), _p("move", 200, 100, p=0.7), _p("up", 200, 100, b=0, p=0)),  # 필압을 주는 펜 한 선
        ev(_p("down", 100, 400, p=0), _p("move", 200, 400, p=0), _p("move", 300, 400, p=0), _p("up", 300, 400, b=0, p=0)),  # 닿기 전 필압 0 누름
        ev(_p("down", 100, 450, b=0, p=0), _p("move", 200, 450, b=0, p=0)),  # 뜬 채 온 pointerdown 꼴
    ])
    hover, real, zero, ghost = out[2:]
    assert hover["objs"] == [] and hover["save"]["disabled"] is True
    assert _pts(real) == ["100,100 200,100"]
    assert _pts(zero) == ["100,100 200,100"] and _pts(ghost) == ["100,100 200,100"]
    # 필압을 늘 0 으로 주는 펜(필압 없는 기기) — 단추만 보고 쓴다(지금처럼)
    out = _run(page, OPEN + [ev(_p("down", 100, 100, p=0), _p("move", 200, 100, p=0), _p("up", 200, 100, b=0, p=0))])
    assert _pts(out[2]) == ["100,100 200,100"]


def test_손날이_먼저_닿은_채_펜으로_그어도_선이_온전하고_그림이_안_움직인다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    palm = [[5, 700, 500, 60]]  # 넓게 닿은 손날(반지름 60px)
    out = _run(page, OPEN + [PINCH, wait(),
        ev(_t("start", palm, palm), _t("move", [[5, 680, 480, 60]], [[5, 680, 480, 60]])),
        ev(_p("down", 100, 100), _t("move", [[5, 660, 470, 60]], [[5, 660, 470, 60]]), _p("move", 150, 100),
           _t("move", [[5, 640, 460, 60]], [[5, 640, 460, 60]]), _p("move", 200, 100), _p("up", 200, 100, b=0, p=0)),
        ev(_t("move", [[5, 600, 430, 60]], [[5, 600, 430, 60]]), _t("move", [[5, 560, 400, 60]], [[5, 560, 400, 60]]),
           _t("end", [], [[5, 560, 400, 60]])),
        wait(),
        ev(_p("move", 300, 300, b=0, p=0)),  # 펜이 떠 있다(뜸 사건) — 좁게 닿은 손(반지름 8)도 손짓 아님
        ev(*_drag(6, 8)),
    ])
    zoomed, _w, palm_down, inked, palm_off, _w2, _hover, small = out[2:]
    z = zoomed["zoom"]
    assert z["scale"] == 2 and (z["tx"], z["ty"]) == (0, 0)
    for snap in (palm_down, inked, palm_off, small):
        assert snap["zoom"] == z, snap["do"]
    assert _pts(inked) == ["100,100 150,100 200,100"]


def test_쓰는_중_손날이_닿고_움직이고_떼도_선이_안_끊기고_그림이_그대로(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [PINCH, wait(),
        # 안드로이드 크롬처럼 펜 닿음도 touch 로 같이 온다(id 50, 반지름 1) — 손(id 7, 반지름 10)은 쓰는 중에 닿는다
        ev(_p("down", 100, 100), _t("start", [[50, 100, 100, 1]], [[50, 100, 100, 1]]), _p("move", 150, 100),
           _t("start", [[50, 150, 100, 1], [7, 700, 500, 10]], [[7, 700, 500, 10]]), _p("move", 200, 100),
           _t("move", [[50, 200, 100, 1], [7, 680, 490, 10]], [[50, 200, 100, 1], [7, 680, 490, 10]]), _p("move", 250, 100),
           _p("up", 250, 100, b=0, p=0), _t("end", [[7, 680, 490, 10]], [[50, 250, 100, 1]])),
        ev(_t("move", [[7, 640, 460, 10]], [[7, 640, 460, 10]]), _t("move", [[7, 600, 430, 10]], [[7, 600, 430, 10]])),  # 펜 뗀 뒤 손만 움직임
        ev(_t("end", [], [[7, 600, 430, 10]])),
        # 대조군 — 펜이 멀어진 뒤(1초) 손가락 끌기 · 두 손가락 키우기는 지금처럼
        wait(), ev(*_drag(8, 8)), PINCH,
    ])
    zoomed, _w, inked, moved, lifted, _w2, dragged, pinched = out[2:]
    z = zoomed["zoom"]
    assert _pts(inked) == ["100,100 150,100 200,100 250,100"] and inked["zoom"] == z
    assert moved["zoom"] == z and lifted["zoom"] == z
    assert dragged["zoom"]["scale"] == z["scale"] and (dragged["zoom"]["tx"], dragged["zoom"]["ty"]) == (-60, -20)
    assert pinched["zoom"]["scale"] == 4


def test_태블릿_마우스는_지금처럼_쓰고_뗀_뒤_맨_움직임은_안_쓴다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [
        ev(_p("down", 100, 100, k="mouse", pid=1), _p("move", 200, 100, k="mouse", pid=1), _p("up", 200, 100, b=0, p=0, k="mouse", pid=1),
           _p("move", 300, 300, b=0, p=0, k="mouse", pid=1)),
        ev(_p("down", 100, 300, k="mouse", pid=1), _p("move", 200, 300, k="mouse", pid=1),
           _p("move", 300, 300, b=0, p=0, k="mouse", pid=1)),  # mouseup 을 놓침(창 밖에서 뗌)
        wait(), ev(*_drag(8, 8)),  # 1배 한 손가락 = 아무 일 없음(지금처럼)
    ])
    drawn, lost, _w, drag = out[2:]
    assert _pts(drawn) == ["100,100 200,100"]
    assert _pts(lost) == ["100,100 200,100", "100,300 200,300"]
    assert drag["zoom"] == {"scale": 1, "tx": 0, "ty": 0}


def test_보기_화면_손짓은_펜_뜸_넓은_손에도_지금처럼(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, [{"do": "open", "no": 2}, PINCH, ev(_p("move", 300, 300, b=0, p=0)), ev(*_drag(9, 60)),
                      {"do": "write"}, {"do": "btn", "v": "cancel"},  # 쓰기 JS 를 받은 뒤 보기로 돌아와도
                      PINCH, ev(_p("move", 300, 300, b=0, p=0)), ev(*_drag(9, 60))])
    _open, zoomed, _hover, dragged, _write, back, zoomed2, _hover2, dragged2 = out
    assert zoomed["zoom"]["scale"] == 2 and (dragged["zoom"]["tx"], dragged["zoom"]["ty"]) == (-60, -20)
    assert back["editing"] is False and back["zoom"] == {"scale": 1, "tx": 0, "ty": 0}
    assert zoomed2["zoom"]["scale"] == 2 and (dragged2["zoom"]["tx"], dragged2["zoom"]["ty"]) == (-60, -20)


def test_진단_띠는_pendebug_주소에서_쓰기_화면만_획_요약만_로그로_보낸다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    steps = OPEN + [ev(_p("move", 300, 300, b=0, p=0), _p("down", 100, 100, p=0.4), _p("move", 200, 100, p=0.4), _p("up", 200, 100, b=0, p=0),
                       _t("start", [[5, 700, 500, 60]], [[5, 700, 500, 60]]), _t("end", [], [[5, 700, 500, 60]]))]
    plain = _run(page, steps)
    assert all(s["dbg"] is None for s in plain)  # 주소에 없으면 글자 하나 안 그린다
    assert all(s["writes"] == [] for s in plain)  # 주소에 없으면 진단 로그도 안 보낸다
    out = _run(page, steps + [{"do": "btn", "v": "cancel"}, {"do": "btn", "v": "drop"}], search="?day=2026-12-01&pendebug=1")
    edit, inked, asked, left = out[1:]
    assert edit["dbg"] is not None and edit["dbg"]["hidden"] is False
    text = inked["dbg"]["text"]
    for word in ("pointerdown pen", "b1", "p0.40", "닿음", "touchstart", "손바닥", "버림", "펜 닿음 2", "펜 뜸", "손 받음 0 · 버림 1"):
        assert word in text, (word, text)
    assert left["editing"] is False and left["dbg"]["hidden"] is True
    assert [(w["method"], w["url"]) for w in left["writes"]] == [("POST", "/api/production/pen-log")] and len(left["gets"]) == 1
    log = left["writes"][0]["json"]
    assert set(log) == {"dev", "strokes"} and len(log["strokes"]) == 1 and log["dev"]["pon"] == 50
    one = log["strokes"][0]  # 눌러(0.40) 100px 긋고 뗌 — 처음 표본은 닿은 자리 0,0 · 마지막 표본은 뗀 사건(필압 0 · 안 닿음)
    assert (one["st"], one["end"], one["n"], one["plo"], one["phi"], one["len"]) == ("down", "up", 2, 400, 400, 100)
    assert one["hd"][:6] == [0, 400, 1, 0, 0, 1] and one["tl"][-5:] == [0, 0, 0, 0, 0]



def test_펜_진단_로그는_12월_10일부터_24일까지_주소_없이도_보내고_띠는_안_그린다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    steps = OPEN + [ev(_p("down", 100, 100, p=0.4), _p("move", 200, 100, p=0.4), _p("up", 200, 100, b=0, p=0)),
                    {"do": "btn", "v": "cancel"}, {"do": "btn", "v": "drop"}]
    for clock, sent in ((1796828400000 - 1, False), (1796828400000, True), (1798038000000 - 1, True), (1798038000000, False)):
        out = _run(page, steps, clock=clock)  # 12-10 00:00 KST 직전 · 그 순간 · 12-24 00:00 KST 직전 · 그 순간
        assert all(s["dbg"] is None for s in out), clock
        urls = [w["url"] for w in out[-1]["writes"]]
        assert urls == (["/api/production/pen-log"] if sent else []), (clock, urls)


def test_펜_진단_로그는_뜬_채_눌린_펜이_선을_끊고_다시_닿은_새_선을_가른다(client, cohort, monkeypatch, tmp_path) -> None:
    """12-10 사장님 "닿지도 않았는데 그려져" · "끝 부분에 달라 붙고" — 획 끝 까닭(lift = 필압 문턱 아래로 떠서 끊김) · 새 선 시작 까닭(late =
    pointerdown 없이 다시 닿음) · 그 사이 뜬 채 눌린 사건 수(hv)가 로그에 남아야 서버에서 가른다."""
    page = _page(client, monkeypatch, tmp_path)
    steps = OPEN + [ev(_p("down", 100, 100, p=0.4), _p("move", 200, 100, p=0.4), _p("move", 250, 100, p=0.02), _p("move", 300, 100, p=0.02),
                       _p("move", 400, 100, p=0.4), _p("move", 450, 100, p=0.4), _p("up", 450, 100, b=0, p=0)),
                    {"do": "btn", "v": "cancel"}, {"do": "btn", "v": "drop"}]
    out = _run(page, steps, search="?day=2026-12-01&pendebug=1")
    strokes = [one for w in out[-1]["writes"] for one in w["json"]["strokes"]]
    assert [(one["st"], one["end"]) for one in strokes] == [("down", "lift"), ("late", "up")]
    first, second = strokes
    assert (first["n"], first["phi"], first["len"]) == (2, 400, 100) and first["gon"] == 50 and first["gkeep"] == 35
    assert second["hv"] >= 1 and second["gap"] >= 0 and second["dist"] > 0  # 끊긴 자리에서 다시 닿은 자리까지(틈 · 거리)
    assert len(first["tl"]) % 6 == 0 and len(first["tl"]) <= 48 and len(second["hd"]) <= 24


def test_원문_계약_새_파일() -> None:
    src = (JS / "foms-production-pen-touch.js").read_text(encoding="utf-8")
    assert len(src.splitlines()) < 300
    assert "innerHTML" not in src and "=>" not in src and not re.search(r"(?<![\w.])(const|let)\s", src)  # ES5 꼴
    assert "style=\"" not in src and ".style." not in src  # 띠 꼴은 pen-record.css
    for word in ("fetch", "XMLHttpRequest", "sendBeacon", "WebSocket"):
        assert word not in src, word  # 이 파일은 서버로 안 보낸다(획 요약은 drain() 으로 내주고 pen.js 가 보낸다)
    assert "pendebug" in src and "NEAR_MS = 600" in src and "PALM_R = 40" in src
    ink = (JS / "foms-production-pen-ink.js").read_text(encoding="utf-8")
    assert "lostpointercapture: up" in ink and "gate('down', e) !== 'ok'" in ink and "gate('move', e, a)" in ink
    zoom = (JS / "foms-production-parts-zoom.js").read_text(encoding="utf-8")
    assert "t.refuse(e)" in zoom and "!held" in zoom


def test_살짝_뜬_펜의_약한_필압은_선이_안_되고_눌러_쓰면_된다(client, cohort, monkeypatch, tmp_path) -> None:
    """11-29 공장 태블릿 진단 사진: 펜이 떠 있어도 buttons 1 · 필압 0.02 ~ 0.03 이 온다("펜 떨어진 상태에서도 그려져")."""
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [
        ev(_p("down", 100, 100, p=0.5), _p("move", 200, 100, p=0.5), _p("up", 200, 100, b=0, p=0)),  # 눌러 쓴 선 하나(필압을 주는 펜)
        ev(_p("down", 300, 300, p=0.03, pid=8), _p("move", 350, 300, p=0.02, pid=8), _p("move", 400, 300, p=0.03, pid=8),
           _p("up", 400, 300, b=0, p=0, pid=8)),  # 뜬 채 온 약한 필압 — 선 없음
        ev(_p("down", 300, 400, p=0.03, pid=9), _p("move", 320, 400, p=0.2, pid=9), _p("move", 360, 400, p=0.3, pid=9),
           _p("move", 400, 400, p=0.05, pid=9),  # 쓰는 중 살짝 약해짐 — 이어 간다
           _p("move", 440, 400, p=0.02, pid=9), _p("move", 480, 400, p=0.02, pid=9), _p("up", 480, 400, b=0, p=0, pid=9)),  # 떠오름 — 선 끝
    ])
    _one, hover, pressed = out[2:]
    assert _pts(hover) == ["100,100 200,100"]  # 뜬 펜은 선을 안 만든다
    assert _pts(pressed) == ["100,100 200,100", "320,400 360,400 400,400"] and pressed["inking"] is False  # 눌린 세 점만 — 떠오른 0.02 둘은 안 들어간다


def test_필압_폭이_좁은_펜도_써진다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [ev(_p("down", 100, 100, p=0.05), _p("move", 150, 100, p=0.05), _p("move", 200, 100, p=0.04), _p("up", 200, 100, b=0, p=0))])
    assert _pts(out[2]) == ["100,100 150,100 200,100"]  # 최대 필압이 0.05 뿐인 펜 — 문턱이 그 몫(30%)으로 내려가 써진다


def test_쓰는_화면_두_손가락은_넓게_닿아도_키우고_한_손가락_넓음은_버린다(client, cohort, monkeypatch, tmp_path) -> None:
    """12-17 공장 태블릿 실측 — 손끝도 반지름 19 ~ 61px 로 잡혀 손짓 40번 중 37번이 손바닥으로 버려졌다(사장님 "두 손가락이면 받기")."""
    page = _page(client, monkeypatch, tmp_path)
    a0, b0, a1, b1 = [1, 340, 300, 50], [2, 460, 300, 50], [1, 280, 300, 50], [2, 520, 300, 50]
    out = _run(page, OPEN + [
        wait(),
        ev(_t("start", [a0], [a0]), _t("start", [a0, b0], [b0]),  # 첫 손가락이 먼저(넓음) · 둘째가 뒤따름
           _t("move", [a1, b1], [a1, b1]), _t("end", [b1], [a1]), _t("end", [], [b1])),
        wait(), ev(*_drag(9, 50)),  # 넓은 한 손가락 = 손날처럼 버림
    ])
    _w0, pinched, _w, dragged = out[2:]
    assert pinched["zoom"]["scale"] == 2
    assert dragged["zoom"] == pinched["zoom"]


def test_펜을_댈_때마다_값이_같은_단추는_다시_쓰지_않고_그림_칸은_번쩍이지_않는다(client, cohort, monkeypatch, tmp_path) -> None:
    """같은 값을 다시 써도 태블릿은 화면을 다시 그려 펜이 늦어진다 — 둘째 획부터는 쓰는 줄 단추가 달라질 것이 없다."""
    page = _page(client, monkeypatch, tmp_path)
    out = run_node_check(BAR_CHECK, page, OPEN + [{"do": "pointer", "path": LINE_A}, {"do": "pointer", "path": LINE_B}])
    assert len(out[-1]["objs"]) == 2
    _, first, second = "|".join(out[-1]["bar_writes"]).split("down")
    assert "save disabled" in first and second.strip("|") == "", (first, second)  # 첫 획은 [저장]을 풀고, 둘째 획은 아무것도 안 쓴다
    assert value("pen-record.css", ".pp-vimg", "-webkit-tap-highlight-color") == "transparent"  # 안드로이드 크롬 누름 빛
