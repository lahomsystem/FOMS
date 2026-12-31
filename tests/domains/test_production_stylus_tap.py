"""생산 화면 펜으로 찍기(사장님 2026-11-29 "펜으로 찍었을 때 선택이 잘 안되고 늦어") — static/js/production/foms-production-stylus-tap.js.

안드로이드 크롬에서 닿은 펜은 터치 길로 가고 click 은 GestureTap 이 만든다: 닿은 채 펜 slop(12dp) 넘게 움직이거나(펜 끝 떨림 · 떠 있다 닿는 사이)
500ms 넘게 대면 click 이 안 나고, 끌기 허용 칸이면 pointercancel 로 끝난다. 펜 끝이 단추 사이 틈에 떨어지면 아무것도 안 눌린다.
고침 = 펜이면 뗀 때(pointerup · 끌기로 끝났으면 touchend) 같은 단추 안이면 바로 그 단추를 누르고, 뒤따라 오는 브라우저 click 은 한 번 막는다.
마우스와 목록의 한 손가락은 지금 그대로(대조군). 창 안 단추와 손이 둘 이상 닿은 때는 손가락도 뗀 때 바로 누른다(2026-12-31). Node 작은 가짜 화면(tests/support/production_stylus_tap_checks.js) — 브라우저 click 이 오는지는 case 마다 정한다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from foms.services.production import pen_record
from tests.support.asset_urls import hashed_asset_ref
from tests.support.production_factory_seed import HOME_NONE, TABLET, set_cookies
from tests.support.production_part_claim_seed import login, make_order, make_user

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production/foms-production-stylus-tap.js"
CHECK = ROOT / "tests/support/production_stylus_tap_checks.js"
TAG = f'<script src="/static/{hashed_asset_ref("js/production/foms-production-stylus-tap.js")}" defer></script>'
LANG_TAG = f'<script src="/static/{hashed_asset_ref("js/production/foms-production-lang.js")}" defer></script>'  # 영어 보기 글 바꾸기 — 펜 파일 · home.js 보다 먼저


def _run(cases: list[dict], *, load: bool = True, search: str = "") -> dict:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(CHECK), json.dumps({"load": load, "search": search, "cases": cases}, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return {o["name"]: o for o in json.loads(proc.stdout)["out"]}


# 브라우저 click 이 안 오는 펜 찍기(떨림 5 · 16px · 끌기로 끝남 · 700ms) — 옛 코드는 0번, 고친 뒤 꼭 1번
NO_CLICK = [
    {"name": "tool_j5", "scene": "edit", "target": "marker", "jitter": 5},
    {"name": "tool_j16", "scene": "edit", "target": "marker", "jitter": 16},
    {"name": "color_j5", "scene": "edit", "target": "blue", "jitter": 5},
    {"name": "save_j5", "scene": "edit", "target": "save", "jitter": 5},
    {"name": "save_cancel_j10", "scene": "edit", "target": "save", "jitter": 10, "cancel": True},
    {"name": "card_take_j5", "scene": "cards", "target": "take", "jitter": 5},
    {"name": "card_open_j16", "scene": "cards", "target": "open", "jitter": 16, "cancel": True},
    {"name": "day_link_j5", "scene": "cards", "target": "day", "jitter": 5},
    {"name": "tool_long700", "scene": "edit", "target": "marker", "jitter": 2, "dur": 700},
    {"name": "gap_between_tools", "scene": "edit", "target": "pen", "at": [59, 26]},  # 펜 · 형광펜 사이 2px 틈 → 가까운 단추
    {"name": "gap_below_color", "scene": "edit", "target": "blue", "at": [190, 50]},  # 머리 줄 아래 4px 틈(무대 위가 아니다)
]


def test_재시공_AS_카드는_빈_곳을_펜으로_찍어도_열리고_도면_링크는_따로다():
    """사장님 2026-12-22 "각 주문건 list가 테블릿에서 한번에 잘 눌러지지가 않아" — 링크 상자가 0 이라 펜 찍기를 버렸다."""
    out = _run([{"name": "blank", "scene": "revisit", "target": "goCover", "at": [60, 170], "jitter": 5},
                {"name": "drawing", "scene": "revisit", "target": "dw", "jitter": 5}])
    assert out["blank"]["fired"] == {"go": 1}
    assert out["drawing"]["fired"] == {"dw": 1}
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert ".fph-dr[data-foms-home-revisit] { position: relative; }" in css
    assert '.fph-rv__go::after { content: ""; position: absolute; inset: 0;' in css
    assert ".fph-dr .fph-rvdw > a, .fph-dr .fph-asdone-cell > * { position: relative; z-index: 1; }" in css


def test_떨림_펜_찍기는_click_없이도_한_번_먹힌다():
    out = _run(NO_CLICK)
    want = {"tool_j5": "marker", "tool_j16": "marker", "color_j5": "blue", "save_j5": "save", "save_cancel_j10": "save", "card_take_j5": "take",
            "card_open_j16": "open", "day_link_j5": "day", "tool_long700": "marker", "gap_between_tools": None, "gap_below_color": "blue"}
    for name, target in want.items():
        fired = out[name]["fired"]
        assert sum(fired.values()) == 1, (name, fired)
        if target:
            assert fired == {target: 1}, (name, fired)
    assert set(out["gap_between_tools"]["fired"]) <= {"pen", "marker"}
    for name in want:
        assert out[name]["strokes"] == 0 and not out[name]["pressed"], name  # 머리 줄 찍기는 선을 긋지 않는다 · 뗀 뒤 누른 꼴은 걷힌다


def test_옛_코드는_같은_찍기가_먹히지_않는다_회귀_기준():
    out = _run(NO_CLICK, load=False)
    assert all(sum(o["fired"].values()) == 0 for o in out.values()), {k: v["fired"] for k, v in out.items()}


def test_브라우저_click_이_와도_두_번_실행되지_않는다():
    cases = [{"name": n, "scene": s, "target": t, "jitter": j, "click": True}
             for n, s, t, j in (("tool", "edit", "marker", 0), ("color", "edit", "blue", 5), ("save", "edit", "save", 2),
                                ("take", "cards", "take", 5), ("day", "cards", "day", 0))]
    cases.append({"name": "early_lift", "scene": "edit", "target": "save", "jitter": 3, "pressure0": True, "click": True})  # 필압 0 에서 뗌 → up · click 뒤에도 한 번
    out = _run(cases)
    for c in cases:
        assert out[c["name"]]["fired"] == {c["target"]: 1}, (c["name"], out[c["name"]]["fired"])
    assert out["early_lift"]["before_up"] == {"save": 1}  # 기기가 up 을 늦게 줘도 필압 0 이 온 때 바로


def test_손날이_닿아도_펜_찍기는_먹히고_바로_뒤_손가락_누름은_막지_않는다():
    cases = [{"name": "palm", "scene": "edit", "target": "save", "jitter": 5, "palm": True},
             {"name": "palm_click", "scene": "edit", "target": "marker", "jitter": 2, "palm": True, "click": True},
             {"name": "then_finger", "scene": "edit", "target": "marker", "jitter": 16, "after": "red"},
             {"name": "then_finger_same", "scene": "cards", "target": "take", "jitter": 5, "after": "open"}]
    out = _run(cases)
    assert out["palm"]["fired"] == {"save": 1} and out["palm_click"]["fired"] == {"marker": 1}
    assert out["then_finger"]["fired"] == {"marker": 1, "red": 1} and out["then_finger_same"]["fired"] == {"take": 1, "open": 1}


def test_손가락_마우스는_지금_그대로_대조군():
    cases = []
    for way in ("touch", "mouse"):
        for target, scene in (("marker", "edit"), ("save", "edit"), ("take", "cards")):
            cases.append({"name": f"{way}_{target}_click", "scene": scene, "target": target, "jitter": 5, "way": way, "click": True})
            cases.append({"name": f"{way}_{target}_none", "scene": scene, "target": target, "jitter": 16, "way": way})
    out = _run(cases)
    for c in cases:
        want = {c["target"]: 1} if c.get("click") else {}
        assert out[c["name"]]["fired"] == want, (c["name"], out[c["name"]]["fired"])
        assert out[c["name"]]["counts"] is None  # 평소엔 세지 않는다


def test_끌기_오래_댐_잠긴_단추_무대는_손대지_않는다():
    cases = [
        {"name": "drag30", "scene": "edit", "target": "marker", "jitter": 30},  # 끌기(24px 넘음) — 찍기 아님
        {"name": "hold1500", "scene": "edit", "target": "marker", "dur": 1500},
        {"name": "disabled_save", "scene": "edit", "target": "saveOff"},  # 잠긴 [저장] — 옆 단추로 옮기지 않는다
        {"name": "stage", "scene": "edit", "target": "img", "jitter": 5},  # 무대 = 펜 선(pen-ink 몫)
        {"name": "stage_near_bar", "scene": "edit", "target": "img", "at": [190, 54]},  # 머리 줄 바로 아래 무대 — 선이 된다(옮기지 않음)
    ]
    out = _run(cases, search="?pendebug=1")
    for c in cases:
        assert sum(out[c["name"]]["fired"].values()) == 0, (c["name"], out[c["name"]]["fired"])
    assert out["stage"]["strokes"] == 1 and out["stage_near_bar"]["strokes"] == 1
    assert out["drag30"]["counts"]["move"] == 1 and out["hold1500"]["counts"]["long"] == 1
    assert out["stage_near_bar"]["counts"]["stage"] == 1 and out["stage"]["counts"]["stage"] == 0


def test_진단_숫자는_pendebug_일_때만():
    case = [{"name": "a", "scene": "edit", "target": "marker", "jitter": 5, "click": True}]
    assert _run(case)["a"]["line"] == ""
    on = _run(case, search="?foo=1&pendebug=1")["a"]
    assert on["line"].startswith("펜 찍기 1 · 됨 1(브라우저 click 도 옴 1 · 필압 약해져 뗌 0) · 안 됨 0(")
    assert re.search(r"반응 평균 \d+ms 최대 \d+ms$", on["line"])


def test_원문_계약():
    src = JS.read_text(encoding="utf-8")
    assert len(src.splitlines()) < 300
    assert "innerHTML" not in src and "=>" not in src and not re.search(r"(?<![\w.])(const|let)\s", src)  # ES5 꼴
    assert "fetch(" not in src and "XMLHttpRequest" not in src  # 요청 0
    assert "e.pointerType !== 'pen'" in src and "[data-pp-v-zoom]" in src and "e.defaultPrevented" in src
    assert "window.addEventListener('click', onClick, true)" in src  # 잡기 단계 — 다른 click 듣는 곳보다 먼저 막는다
    assert "FomsProdLang" not in src  # 영어 보기 글 바꾸기는 foms-production-lang.js 몫(펜 파일은 펜만)


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


@pytest.mark.parametrize("pen_on", [False, True])
def test_생산_첫_화면은_펜_기록_스위치와_무관하게_같은_줄(client, cohort, monkeypatch, pen_on) -> None:
    if pen_on:
        monkeypatch.setenv(pen_record.SWITCH_ENV, "1")
    else:
        monkeypatch.delenv(pen_record.SWITCH_ENV, raising=False)
    make_order(2)
    login(client, make_user("김재단", part="cut"))
    set_cookies(client, TABLET)
    html = client.get(HOME_NONE).get_data(as_text=True)
    assert html.count(TAG) == 1 and html.count(LANG_TAG) == 1
    assert html.index(LANG_TAG) < html.index(TAG) < html.index("foms-production-home.js")


def test_작업_시트도_같은_줄(client, cohort, monkeypatch, app) -> None:
    from flask import url_for
    seed = make_order(2)
    login(client, make_user("김재단", part="cut"))
    set_cookies(client, TABLET)
    with app.test_request_context():
        url = url_for("erp_production_page.erp_production_sheet_page", order_id=seed.id)
    html = client.get(url).get_data(as_text=True)
    assert html.count(TAG) == 1 and html.count(LANG_TAG) == 1 and html.index(LANG_TAG) < html.index(TAG)


def test_공장_태블릿_펜_꼴_뗀_뒤_약한_필압으로_멀어져도_찍힌다():
    """11-29 진단 사진: 찍는 순간 필압 0.07, 그 뒤 pointerup 까지 0.01 이 17번(펜이 떠서 멀어지는 동안도 '닿음'으로 온다)."""
    cases = [
        {"name": "drift", "scene": "edit", "target": "marker", "down": 0.07, "drift": 90},  # 뗀 뒤 90px 멀어짐 — 끌기로 세지 않는다
        {"name": "drift_click", "scene": "edit", "target": "blue", "down": 0.07, "drift": 60, "click": True},
        {"name": "float_then_press", "scene": "edit", "target": "marker", "float": [40, 6], "down": 0.07, "drift": 50},  # 뜬 채 옆에서 누름이 먼저 옴
    ]
    out = _run(cases, search="?pendebug=1")
    for c in cases:
        assert out[c["name"]]["fired"] == {c["target"]: 1}, (c["name"], out[c["name"]]["fired"], out[c["name"]]["counts"])
        assert out[c["name"]]["before_up"] == {c["target"]: 1}  # 필압이 약해진 때 바로(up 을 기다리지 않는다)
        assert out[c["name"]]["counts"]["move"] == 0 and out[c["name"]]["counts"]["early"] == 1
    assert _run(cases, load=False)["drift"]["fired"] == {}  # 옛 코드(브라우저 click 없음)는 안 찍힌다


def test_저장_뒤_보기_칸_단추도_공장_펜으로_눌린다_끌기로_뺏기지_않는다_1221():
    """12-21 사장님 "도면 펜으로 수정 후 이 버튼이 바로 안 눌러 져" · "펜으로 안 눌러지네" — 보기 칸([도면팀에 수정 요청] ·
    [도면 수정 요청])은 끌기가 되는 자리라, 떠서 온 펜이 흔들리면 브라우저가 끌기로 가져갔다(pointercancel 뒤 pointermove 없음)."""
    cases = [
        {"name": "view_take", "scene": "cards", "target": "take", "slop": True, "down": 0.07, "drift": 60},
        {"name": "view_open_float", "scene": "cards", "target": "open", "slop": True, "float": [20, 6], "down": 0.07, "drift": 50},
    ]
    out = _run(cases, search="?pendebug=1")
    for c in cases:
        assert out[c["name"]]["fired"] == {c["target"]: 1}, (c["name"], out[c["name"]]["fired"], out[c["name"]]["counts"])
    old = _run(cases, load=False)
    assert all(old[c["name"]]["fired"] == {} for c in cases)  # 옛 코드는 끌기로 뺏겨 안 눌렸다(회귀 기준)
    finger = _run([{"name": "finger", "scene": "cards", "target": "take", "way": "touch", "slop": True, "jitter": 30}])
    assert finger["finger"]["fired"] == {}  # 손가락 끌기는 막지 않는다(손가락은 그대로 밀린다)


def test_목록_줄이나_단추_위에서_펜으로_밀면_화면이_굴러간다_1223():
    """12-23 사장님 "갑자기 펜으로 스와이핑, 스크롤이 잘 안 돼" — 12-21 고침이 touchstart 를 막아, 링크 · 단추 위에서 시작한 펜 끌기를 브라우저가
    하나도 못 받았다(생산 목록은 줄마다 링크). 찍기로 보는 24px 까지만 막고, 그보다 밀면 브라우저에 넘긴다. 민 것은 누름이 아니다."""
    out = _run([{"name": "row", "scene": "cards", "target": "day", "slop": True, "jitter": 40},
                {"name": "button", "scene": "cards", "target": "take", "slop": True, "jitter": 40},
                {"name": "shaky_tap", "scene": "cards", "target": "take", "slop": True, "jitter": 16}])
    for name in ("row", "button"):
        assert out[name]["scrolled"] and out[name]["fired"] == {}, (name, out[name])
    assert not out["shaky_tap"]["scrolled"] and out["shaky_tap"]["fired"] == {"take": 1}


def test_크게_보기_수정_요청은_뜬_채_멀리서_온_펜도_눌리고_넘치는_칸은_굴러간다_1223():
    """12-23 사장님 "수정 요청 버튼이 또 펜으로 안 눌리네" — 스크롤을 살리며 touchstart 막기를 뺐더니, 뜬 채 24px 넘게 다가온 펜을 브라우저가
    끌기로 가져갔다. 굴러갈 것이 없는 고정 창에서는 닿을 때부터 막고, 창 안이라도 넘치는 칸이면 펜으로 밀 수 있어야 한다."""
    out = _run([{"name": "req", "scene": "viewer", "target": "req", "slop": True, "float": [40, 10], "hover": [[25, 6], [12, 2]], "down": 0.07, "drift": 60},
                {"name": "finger", "scene": "viewer", "target": "req", "way": "touch", "slop": True, "jitter": 40},
                {"name": "inner", "scene": "viewer", "target": "inner", "slop": True, "jitter": 40}])
    assert out["req"]["fired"] == {"req": 1} and not out["req"]["scrolled"], out["req"]
    assert not out["finger"]["scrolled"] and out["finger"]["fired"] == {}  # 굴러갈 것이 없는 창 단추 — 40px 민 손가락은 누름도 아니다
    assert out["inner"]["scrolled"] and out["inner"]["fired"] == {}


def test_창_안_단추는_손가락이_미끄러지거나_오래_대거나_손바닥이_닿아_있어도_눌린다_1231():
    """12-31 사장님 "펜이나 손가락으로 내 기록 쓰기, 닫기 등 버튼이 눌려지질 않아. 간헐적으로" — 이럴 때 브라우저가 click 을 안 낸다."""
    base = {"scene": "viewer", "target": "req", "way": "touch"}
    cases = [{**base, "name": "slip20", "jitter": 20}, {**base, "name": "hold700", "dur": 700}, {**base, "name": "palm", "palm": True},
             {**base, "name": "with_click", "jitter": 5, "click": True},
             {"name": "palm_card", "scene": "cards", "target": "take", "way": "touch", "palm": True}]
    out = _run(cases)
    for c in cases:
        assert out[c["name"]]["fired"] == {c["target"]: 1}, (c["name"], out[c["name"]]["fired"])  # 브라우저 click 이 또 와도 한 번
    old = _run(cases, load=False)
    assert [old[c["name"]]["fired"] for c in cases] == [{}, {}, {}, {"req": 1}, {}]  # 옛 코드는 안 눌렸다
    idle = _run([{**base, "name": "hold1500", "dur": 1500}, {**base, "name": "swipe", "jitter": 30},
                 {**base, "name": "inner_roll", "target": "inner", "slop": True, "jitter": 40}])
    assert all(o["fired"] == {} for o in idle.values()) and idle["inner_roll"]["scrolled"]  # 대조군: 오래 댐 · 밀기 · 넘치는 칸 굴리기
