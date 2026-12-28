"""출고 일정판의 틀: 옛 템플릿과 새 템플릿을 같은 값으로 그려 견준다.

값은 주소를 진짜로 불러, 서버가 템플릿에 넘긴 것을 그대로 받아 쓴다. 온 화면과 갈아 끼우는 조각을 저마다 통째로 견준다.
싣는 파일과 태그에 바로 적던 모양은 일부러 바꿨으니 떼어 놓고 견주고, 무엇을 어떤 차례로 싣는지는 화면마다 글자로 적어 둔다.
장면마다 그 장면에서만 나오는 글도 함께 본다. 둘 다 빈 화면이면 견준 것이 아니기 때문이다.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
import time_machine
from flask import render_template, template_rendered

from db import db_session
from foms.services.erp_shipment_settings import save_erp_shipment_settings
from tests.areas.ship_assign.both_ways import NOW
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — 시험이 이름으로 받는다
from tests.areas.ship_assign.seeds import DAY, OURS, SETTINGS, add_user
from tests.areas.ship_board.test_page_same import _crowd, _hire_freelancer
from tests.areas.ship_board.test_phone_parts import SHELL
from tests.contracts.test_shell_fragment_script_parity import collect_scripts, full_only_scripts
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 (저절로 도는 준비)

ROOT = Path(__file__).resolve().parents[3]
STYLES = ROOT / "frontend/ship_board/styles"
WHOLE = ("shipment/dashboard.html", "ship_board/page.html")
PIECE = ("shipment/partials/dashboard_fragment.html", "ship_board/fragment.html")

DESK = ("가짜출고담당", "STAFF", "SHIPMENT")
CREW = (OURS, "STAFF", "CONSTRUCTION")
VIEWER = ("가짜손님만봄", "VIEWER", "CS")
SALES = ("가짜영업", "STAFF", "SALES")
#: 화면이 스스로 알리는 쿠키(누르는 법 · 너비 · 긴 변).
PC, TABLET, PHONE = ("fine", "wide", "1920"), ("coarse", "wide", "1280"), ("coarse", "narrow", "844")

LINK = re.compile(r'<link rel="stylesheet" href="[^"]*?/static/([^"?]+)[^"]*">')
SCRIPT = re.compile(r'<script\b([^>]*?)\bsrc="[^"]*?/static/([^"?]+)[^"]*"([^>]*)></script>')
#: 옛 출고 스크립트가 차례로 불러오던 파일 목록.
CHAIN = re.compile(r'<span hidden id="foms-chain-shipment-entry" data-urls="[^"]*"></span>')
OLD_BAR = re.compile(r'<span class="foms-ship-cap-card__bar-fill" style="--cap-fill: (\d+)%"></span>')
NEW_BAR = re.compile(r'<svg class="foms-ship-cap-card__bar-fill" width="(\d+)%" aria-hidden="true"></svg>')
#: 옛 휴대폰 고치는 창이 태그 안에 적어 두던 스크립트. 새 화면에서는 묶음에 들어 있다.
PHONE_EDIT = re.compile(r"<script>(?:(?!</script>).)*data-shipment-mobile-edit(?:(?!</script>).)*</script>", re.S)
OLD_PROGRESS = ('mb-3 d-none" style="height: 6px;"', 'role="progressbar" style="width: 0%;"')


@pytest.fixture
def screens(client, modes, monkeypatch):  # noqa: F811 — 위에서 불러온 준비를 받는다
    """주소를 불러 옛 틀과 새 틀을 함께 그린다. ``(옛것, 새것, 겉 틀이 싣는 파일)`` 을 준다."""
    def open_page(query: str = f"date={DAY}", *, who=DESK, screen=PC, piece: bool = False, seed=_crowd, dayoff: str = "old",
                  shell: bool = True, freelancer: bool = False, change=dict) -> SimpleNamespace:
        monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true" if shell else "false")
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "1" if shell else "0")
        modes.update(ship_board="old", dayoff=dayoff)
        names = PIECE if piece else WHOLE
        got: list[SimpleNamespace] = []

        def draw(_app, template, context, **_more) -> None:
            if template.name != names[0] or got:
                return
            with db_session.no_autoflush:
                values = change(dict(context))
                got.append(SimpleNamespace())
                frame = "" if piece else render_template("cs/layout.html", **values)
                got[0] = SimpleNamespace(old=render_template(names[0], **values), new=render_template(names[1], **values),
                                         frame=frame, values=values)

        with time_machine.travel(NOW, tick=False):
            save_erp_shipment_settings({**SETTINGS, "construction_workers": [
                {"name": OURS, "capacity": 30, "off_dates": [DAY]}, {"name": "가짜우리B", "capacity": 25, "off_dates": []}]})
            ids = seed()
            user_id = add_user(who[0], role=who[1], team=who[2])
            if freelancer:
                _hire_freelancer(user_id, ids[:4])
            with client.session_transaction() as sess:
                sess.update(user_id=user_id, username=who[0], role=who[1])
            for name, value in zip(("foms_ptr", "foms_vw", "foms_scr"), screen, strict=True):
                client.set_cookie(name, value)
            with template_rendered.connected_to(draw, client.application):
                address = f"/erp/shipment?{query}" + ("&foms_shell=fragment" if piece else "")
                assert client.get(address, headers=SHELL if piece else {}).status_code == 200
        db_session.rollback()
        return got[0]

    return open_page


def _text(html: str) -> str:
    """싣는 줄과 묶음에 든 스크립트를 떼고, 바꾼 모양 세 곳을 한 꼴로 맞추고, 이어진 빈칸을 한 칸으로 줄인다."""
    for pattern in (LINK, SCRIPT, CHAIN, PHONE_EDIT):
        html = pattern.sub("", html)
    for before in (*OLD_PROGRESS, ' style="min-width: 80px;"', ' style="width: 70px; flex-shrink: 0;"'):
        html = html.replace(before, before.split(" style=")[0])
    html = NEW_BAR.sub(r"[막대 \1]", OLD_BAR.sub(r"[막대 \1]", html))
    return re.sub(r"\s+", " ", re.sub(r">\s+<", "><", html)).strip()


def _same(drawn: SimpleNamespace) -> str:
    """옛 틀과 새 틀이 같은지 보고 새 화면을 돌려준다."""
    assert not PHONE_EDIT.search(drawn.new)
    if (old := _text(drawn.old)) != (new := _text(drawn.new)):
        at = next((i for i, (a, b) in enumerate(zip(old, new)) if a != b), min(len(old), len(new)))
        pytest.fail(f"옛것: {old[max(at - 80, 0):at + 160]}\n새것: {new[max(at - 80, 0):at + 160]}")
    return new


def _loads(html: str, frame: str = "") -> list[str]:
    """싣는 파일을 차례대로. 겉 틀이 싣는 것은 뺀다. 문서에 한 번만 도는 것은 앞에 '한번', 모듈은 '모듈' 을 붙인다."""
    def found(page: str) -> list[str]:
        tags = sorted([*LINK.finditer(page), *SCRIPT.finditer(page)], key=lambda tag: tag.start())
        return [_load_name(tag) for tag in tags]

    outside, mine = Counter(found(frame)), []
    for name in found(html):
        if outside[name]:
            outside[name] -= 1
        else:
            mine.append(name)
    return mine


def _load_name(tag: re.Match[str]) -> str:
    if tag.re is LINK:
        return tag[1]
    marks = tag[1] + tag[3]
    assert "defer" in marks or 'type="module"' in marks, tag[0]
    return ("한번 " if "data-foms-run-once" in marks else "") + ("모듈 " if "module" in marks else "") + tag[2]


# ── 화면마다 옛것과 같다 ───────────────────────────────────────

#: 장면 → (여는 법, 있어야 할 글, 없어야 할 글)
SCENES = {
    "PC": ({}, ["btn-export-xlsx", "data-fdo-admin-open", "shipmentAsRecommendModal", "날짜별 잔여 시공", "data-foms-mobile-surface-omitted",
               "erp-scheduler-off", "별도 ", "가짜손님"], ["data-ship-datebar", "foms-ship-cap-strip", "ship-ph-row"]),
    "태블릿_가로": ({"screen": TABLET}, ["data-ship-datebar", "[막대 ", "foms-tablet-ship-grid", "시공자 없음", "data-ship-cap-toggle"],
              ["ship-ph-row"]),
    "휴대폰": ({"screen": PHONE}, ["ship-ph-row", "data-foms-wide-surface-omitted", "data-ship-pc-table-deferred", "data-ship-as-rec-rows"],
            ["data-ship-datebar", "shipment-dashboard-table\"", "날짜별 잔여 시공"]),
    "휴대폰_표만": ({"screen": PHONE, "query": f"date={DAY}&ship_pc_table=1"}, ["shipment-dashboard-table"], ["ship-ph-row"]),
    "검색": ({"query": "q=가짜손님"}, ['value="가짜손님"'], []),
    "태블릿_검색": ({"query": f"q=가짜손님&date={DAY}&mine=1", "screen": TABLET}, ["foms-ship-find__q", "&mine=1"], []),
    "휴대폰_검색": ({"query": "q=가짜손님", "screen": PHONE}, ["ship-ph-row--find"], []),
    "휴대폰_내_주문": ({"query": "mine=1", "screen": PHONE, "who": CREW}, ["ship-ph"], ["data-fdo-admin-open"]),
    "기간": ({"query": f"date_from={DAY}&date_to=2026-12-20"}, [f"{DAY} ~ 2026-12-20"], []),
    "패널_밖의_날": ({"query": "date=2027-01-05", "screen": TABLET}, ["is-outside"], []),
    "읽기만": ({"who": VIEWER}, ['data-can-edit="false"'], ["shipmentAsRecommendModal", "data-fdo-admin-open", "data-as-seq-fast"]),
    "읽기만_태블릿": ({"who": VIEWER, "screen": TABLET}, ["data-ship-datebar"], ["data-shipment-as-recommend-open"]),
    "시공팀": ({"who": CREW}, ["날짜별 시공"], ["날짜별 잔여 시공", "data-fdo-admin-open", "shipment/settings"]),
    "프리랜서": ({"who": SALES, "freelancer": True}, ["shipment-row"], ["날짜별 잔여 시공", "shipmentAsRecommendModal"]),
    "프리랜서_태블릿": ({"who": SALES, "freelancer": True, "screen": TABLET}, ["data-ship-datebar"], ["[막대 ", "data-ship-cap-toggle"]),
    "프리랜서_휴대폰": ({"who": SALES, "freelancer": True, "screen": PHONE}, ["ship-ph"], ["data-ship-as-rec-rows"]),
    "협력사만": ({"query": f"partner_org=all&date={DAY}"}, ["data-prb"], []),
    "줄_없는_날": ({"seed": list}, ["데이터가 없습니다."], ["data-prb-order"]),
    "줄_없는_날_태블릿": ({"seed": list, "screen": TABLET}, ["data-ship-datebar"], []),
    "줄_없는_날_휴대폰": ({"seed": list, "screen": PHONE}, ["ship-ph"], ["ship-ph-row"]),
    "옛_껍데기": ({"shell": False}, ["erp-shipment-mobile-summary__title", 'data-erp-mobile-v2="false"'], ["surface-omitted"]),
    "옛_껍데기_태블릿": ({"shell": False, "screen": TABLET, "query": f"date={DAY}&q=가짜손님"},
                  ["data-ship-datebar", "검색 가짜손님", "[막대 "], []),
    "휴무_새_스위치": ({"dayoff": "all"}, ["data-fdo-admin-open"], []),
}


@pytest.mark.parametrize("piece", [False, True], ids=["온_화면", "조각"])
@pytest.mark.parametrize("scene", SCENES)
def test_틀이_옛것과_같다(screens, scene, piece) -> None:
    how, words, never = SCENES[scene]
    html = _same(screens(**how, piece=piece))
    assert [word for word in words if word not in html] == []
    assert [word for word in never if word in html] == []
    assert ("<html" in html) is not piece


# ── 드문 값 ────────────────────────────────────────────────────

@pytest.mark.parametrize("cap, used, state, fill", [
    (30, 0, "ok", 0), (30, 10, "ok", 33), (30, 29.9, "warn", 99), (30, 45, "warn", 100), (0, 0, "off", 0), (None, None, "off", 0),
])
def test_남은_자수_막대의_폭은_옛것과_같다(screens, cap, used, state, fill) -> None:
    def change(values: dict) -> dict:
        first = {**values["remaining_panel_dates"][0], "total_capacity": cap, "used_capacity": used, "is_weekend": False,
                 "is_holiday": False, "alert_capacity": state == "warn", "alert_workers": True}
        # 날짜 목록이 남은 자수보다 짧으면 요일을 적지 않는다.
        return {**values, "remaining_panel_dates": [first, *values["remaining_panel_dates"][1:]],
                "construction_panel_dates": values["construction_panel_dates"][:1]}

    drawn = screens(screen=TABLET, change=change)
    strip = _same(drawn).split('id="foms-ship-cap-strip"')[1].split("</aside>")[0]
    assert re.findall(r"is-(ok|warn|off)", strip)[0] == state
    assert re.findall(r"\[막대 (\d+)\]", strip)[0] == str(fill)
    assert f'width="{fill}%"' in drawn.new


@pytest.mark.parametrize("missing", ["ship_xlsx_url", "ship_off_names", "ship_ready_col", "ship_omit_pc_table", "kakao_js_key"])
def test_빠져도_되는_값이_없어도_옛것과_같다(screens, missing) -> None:
    _same(screens(change=lambda values: {name: value for name, value in values.items() if name != missing}))


def test_휴일과_여러_사람의_휴무도_옛것과_같다(screens) -> None:
    def change(values: dict) -> dict:
        days = [{**day, "is_holiday": True, "as_count": 2, "separate_count": 1} for day in values["construction_panel_dates"]]
        left = [{**day, "is_holiday": True, "alert_workers": True} for day in values["remaining_panel_dates"]]
        return {**values, "construction_panel_dates": days, "remaining_panel_dates": left,
                "ship_off_names": {DAY: ["홍길동", "김철수", "이영희"]}}

    html = _same(screens(screen=TABLET, change=change))
    assert "휴무 홍길동 외 2명" in html and 'title="휴무 홍길동, 김철수, 이영희"' in html
    assert "has-as has-sep" in html and "table-danger" in html


# ── 싣는 파일 ──────────────────────────────────────────────────

STRIP, BOARD, TABLE = "css/components/foms-tablet-day-strip.css", "dist/ship-board.css", "dist/ship-board-table.css"
PARTNER, READY, PHONE_CSS = "dist/ship-board-partner.css", "dist/ship-board-ready.css", "dist/ship-board-phone.css"
LOAD = ["css/components/foms-factory-chip.css", "dist/ship-board-load.css"]
VIEWER_CSS, OFF = "css/components/foms-inspect-viewer.css", "css/components/foms-dayoff.css"
PACKING, TIMELINE = "css/components/foms-packing.css", "css/components/foms-as-timeline.css"
MAP = "js/common/foms-schedule-map.js"
PHOTOS = ["한번 js/common/inspect-photo-viewer.js", "한번 js/common/inspect-photo-open.js"]
REASON = ["한번 js/foms/foms-reason-sheet.js", "한번 js/foms/foms-admin-override.js"]
OFF_JS = ["한번 js/shipment/dayoff-admin-views.js", "한번 js/shipment/dayoff-admin.js"]
SHARED = ["한번 js/runtime/save-image.js", "한번 js/foms/tablet-domain-sheets.js", "한번 js/shipment/foms-packing.js"]
MAIN = "dist/ship-board.js"
#: 이 화면이 스스로 싣는 것 모두. 여기 없는 것은 공용 조각(휴대폰 껍데기 · 사유 창 · 사진 창)이 싣는다.
OURS_ALL = {STRIP, BOARD, TABLE, PARTNER, READY, PHONE_CSS, *LOAD, VIEWER_CSS, OFF, "dist/dayoff-admin.css", PACKING, TIMELINE, MAP, *PHOTOS,
            *REASON, *OFF_JS, "한번 모듈 dist/dayoff-admin.js", *SHARED, MAIN}
#: 옛 틀이 싣던 것 가운데 새 묶음에 들어간 것.
GONE = re.compile(r"css/contexts/shipment/|(?:한번 )?js/shipment/|css/components/foms-(?:load-pick|load-split|shipment-mobile)\.css")


def _two_factories(values: dict) -> dict:
    """두 공장 장이 섞인 줄이 하나 있는 날."""
    values["rows"][0].shipment_load_text = "1공장 3자"
    return values


LOADS = {
    "PC": ({}, [STRIP, BOARD, READY, OFF, PARTNER, TABLE, MAP, *REASON, *OFF_JS, *SHARED, MAIN]),
    "태블릿_가로": ({"screen": TABLET}, [STRIP, BOARD, READY, OFF, PARTNER, TABLE, MAP, *REASON, *OFF_JS, *SHARED, MAIN]),
    "휴대폰": ({"screen": PHONE}, [STRIP, BOARD, READY, PHONE_CSS, VIEWER_CSS, OFF, MAP, *PHOTOS, *REASON, *OFF_JS, *SHARED, MAIN]),
    "두_공장_상차": ({"change": _two_factories}, [STRIP, BOARD, *LOAD, READY, OFF, PARTNER, TABLE, MAP, *REASON, *OFF_JS, *SHARED, MAIN]),
    "읽기만": ({"who": VIEWER}, [STRIP, BOARD, READY, OFF, PARTNER, TABLE, MAP, *REASON, *SHARED, MAIN]),
    "줄_없는_날": ({"seed": list}, [STRIP, BOARD, READY, OFF, TABLE, MAP, *REASON, *OFF_JS, *SHARED, MAIN]),
    "휴무_새_스위치": ({"dayoff": "all"}, [STRIP, BOARD, READY, "dist/dayoff-admin.css", PARTNER, TABLE, MAP, *REASON,
                                   "한번 모듈 dist/dayoff-admin.js", *SHARED, MAIN]),
    "옛_껍데기": ({"shell": False}, [STRIP, BOARD, READY, OFF, PARTNER, TABLE, MAP, *REASON, *OFF_JS, *SHARED, MAIN]),
}


@pytest.mark.parametrize("piece", [False, True], ids=["온_화면", "조각"])
@pytest.mark.parametrize("scene", LOADS)
def test_싣는_파일은_정해_둔_차례대로다(screens, scene, piece) -> None:
    how, wanted = LOADS[scene]
    drawn = screens(**how, piece=piece)
    packing = [PACKING] if how.get("shell", True) else []
    first = [TIMELINE, *packing] if piece else [*packing, TIMELINE]
    loads = _loads(drawn.new, drawn.frame)
    assert [name for name in loads if name in OURS_ALL] == [*first, *wanted]
    before = [name for name in _loads(drawn.old, drawn.frame) if name not in OURS_ALL and not GONE.match(name)]
    assert [name for name in loads if name not in OURS_ALL] == before


def test_옛_출고_파일을_하나도_부르지_않는다(screens) -> None:
    """휴무 스크립트와 패킹 서랍은 다른 화면도 함께 쓰는 파일이라 남는다."""
    shared = {name.removeprefix("한번 ") for name in (*OFF_JS, *SHARED)}
    for how in ({}, {"screen": TABLET}, {"screen": PHONE}):
        drawn = screens(**how, piece=True, seed=list, who=(f"가짜담당{len(how)}{how.get('screen', PC)[2]}", "STAFF", "SHIPMENT"))
        old = set(re.findall(r"js/shipment/[\w-]+\.js", drawn.old)) - shared
        assert len(old) > 10
        assert set(re.findall(r"js/shipment/[\w-]+\.js", drawn.new)) <= shared
        assert "css/contexts/shipment/" not in drawn.new and "foms-chain-shipment-entry" not in drawn.new


# ── 태그에 적던 모양 ───────────────────────────────────────────

def test_태그에_모양을_적지_않는다() -> None:
    names = ("page", "fragment", "body", "head_pc", "head_tablet", "as_modal", "days_left", "spare_strip")
    for name in names:
        source = (ROOT / f"templates/ship_board/{name}.html").read_text(encoding="utf-8")
        assert not re.search(r"\sstyle=|\son\w+=|<style|<script(?![^>]*\bsrc=)", source), name


def test_진행_막대의_모양은_CSS_파일에_같은_값으로_있다() -> None:
    old = (ROOT / "templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    assert all(text in old for text in OLD_PROGRESS)
    css = (STYLES / "pc-columns.css").read_text(encoding="utf-8")
    assert re.search(r"#shipment-as-rec-progress \{\s*height: 6px;\s*\}", css)
    assert re.search(r"#shipment-as-rec-progress \.progress-bar \{\s*width: 0;\s*\}", css)


def test_남은_자수_막대의_폭은_CSS_가_이기지_않는다() -> None:
    """CSS 에 width 가 있으면 태그에 적은 폭이 듣지 않아 막대가 모두 비거나 꽉 찬다."""
    css = "\n".join(path.read_text(encoding="utf-8") for path in STYLES.glob("*.css"))
    rules = re.findall(r"foms-ship-cap-card__bar-fill\s*\{([^}]*)\}", css)
    assert rules and not any(re.search(r"(?<![\w-])width:", rule) for rule in rules)


def test_온_화면의_스크립트는_조각에도_모두_있다() -> None:
    """온 화면에만 있으면 다른 탭에서 넘어왔을 때 그 기능이 말없이 죽는다."""
    assert full_only_scripts("ship_board/page.html", "ship_board/fragment.html") == {}
    assert "dist/ship-board.js" in collect_scripts("ship_board/fragment.html")
