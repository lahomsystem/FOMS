"""UI 평가 남은 고침(2026-11-29, 사장님 답 46 · 47) — 작업 시트 단추 · 펜 머리 줄 · 폰 글 · 끊김 · 날 장 오류 글.

* G10 태블릿 작업 시트(파트 직원): 파트 계정에는 [불량 알리기]만 — [보류] · [제작 시작] · [제작 시작 취소] · [제작 완료] · 공장 단추는 반장 ·
  관리자에게만(판정 = [완료 취소] · [수정 제작]과 같은 ``order.can_revert`` = ``part_access.can_revert_completed``). [패킹]은 제 판정
  (패킹을 체크하는 사람)이라 그대로 — 파트 계정 · 반장이 같은 답. 단추가 부르는 API 는 바꾸지 않았다(생산 쓰기 사람이면 지난다).
* G11 펜 켬 도면 보기 머리 줄: 이름 칸 · 쓴 사람 시각은 줄이지 않고(flex-shrink 0) 품목 글부터 줄인다.
* D15 펜 켬 크게 보기: 위 '‹ 닫기' 글 = 아래 '닫기'(parts.css .pp-close)와 같은 크기.
* D11 폰 첫 화면: 폰(화면 긴 변 992 미만 — ``foms_scr``, 템플릿 ``wide_only_surfaces``)은 "도면은 태블릿에서 보여요.", 세로로 든 태블릿 ·
  기기를 모르는 첫 요청은 지금 글.
* D1 끊김: 머리 줄 '방금 받음' 자리에 받은 시각만("20:23" — 빨간 띠와 같은 시각, 태블릿 · 폰 같은 글). D2 날 장 받기: 서버 오류(500) 글과 끊김 글을 가른다.

되돌리면 실패: 파트 계정 시트에 주문 전체 단추가 다시 보임 · 반장 · 관리자 시트에서 단추가 사라짐 · 이름 칸이 다시 줄어듦 · 위 닫기 글이
아래와 다름 · 폰에 '가로로 두면' · 세로 태블릿 글이 바뀜 · 끊김에 '방금 받음' · 500 에 '연결이 끊겼어요'. 이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from foms.services.production.pc_view import EDIT_COOKIE, EDIT_COOKIE_PATH
from tests.support.production_factory_seed import factory_user, mixed_order
from tests.support.production_home_step_panel_seed import TABLET, add_order, get_html, set_cookies
from tests.support.production_part_claim_seed import login, make_user

ROOT = Path(__file__).resolve().parents[2]
HOME = "/erp/production/home"
PIN = "20261203e"  # foms-production-home-days.js — 12-03 e: 영어 보기(날 장 실패 글 T) · 11-29 a
HOME_JS_PIN = "20261203k"  # 12-03 k: 영어 보기 도면 판(위 줄 한 줄 · 글 조각 바꾸기) · 12-03 e: 영어 보기([한 | EN] 단추 · 영어 탭 단위 빼기 · 글 바꾸기) · 12-01 a: 날짜 줄 [그 외 n건] 펼치기(test_production_change_more_1201)
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
PORTRAIT = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "1280"}  # 세로로 든 태블릿(긴 변 1280)
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
DEVICES = (("태블릿", TABLET, False), ("휴대폰", PHONE, False), ("PC 고치기 켬", PC, True))
ALL_STEPS = ("cut", "edge", "assemble", "inspect")
#: 주문 전체를 옮기는 시트 단추(G10 — 반장 · 관리자만)
WHOLE = ('data-tablet-sheet-action="production-hold"', 'data-tablet-sheet-action="production-start"',
         'data-tablet-sheet-action="production-cancel"', 'data-tablet-sheet-action="production-complete"', "data-foms-sheet-factory=")
DEFECT = "data-foms-sheet-defect-toggle"
#: 반장도 관리자도 아닌 생산팀 — (이름, role, 파트)
BLOCKED = (("김재단", "STAFF", "cut"), ("한검수", "STAFF", "inspect"), ("최파트없음", "STAFF", None), ("오매니저", "MANAGER", None),
           ("박엣지매니저", "MANAGER", "edge"))
#: 지금처럼 그리는 사람 — (이름, role, 팀, 파트, 반장 칸)
ALLOWED = (("정관리", "ADMIN", None, None, None), ("박반장", "STAFF", "PRODUCTION", None, True),
           ("박파트반장", "STAFF", "PRODUCTION", "inspect", True))
ROTATE_PHONE = '<p class="pp-rotate">도면은 태블릿에서 보여요.</p>'
ROTATE_TABLET = '<p class="pp-rotate">도면은 태블릿을 가로로 두면 보여요.</p>'
OFFLINE = "연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요."
SERVER = "그날을 받지 못했어요. 잠시 뒤 다시 눌러 주세요."


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _sheet(client, oid: int, device: dict, *, edit: bool = False) -> str:
    set_cookies(client, device)
    client.delete_cookie(EDIT_COOKIE, domain="localhost", path=EDIT_COOKIE_PATH)
    if edit:
        client.set_cookie(EDIT_COOKIE, str(int(time.time())), domain="localhost", path=EDIT_COOKIE_PATH)
    return get_html(client, f"/erp/production/sheet/{oid}")


def _foot(page: str) -> str:
    """바닥 단추 줄(.foms-prod-page__foot) — 시트 밖 같은 열쇠와 섞이지 않게."""
    return page.split('class="foms-prod-page__foot"', 1)[1].split('class="foms-prod-page__statusrow"', 1)[0]


def _orders() -> dict[str, int]:
    """제작 대기 · 제작 중(공정 넷 끝) · 보류 · 섞인 주문(2공장 안 끝남)."""
    return {"wait": add_order("윤봄", 2, run=False).id, "making": add_order("정하늘", 2, done=ALL_STEPS).id,
            "hold": add_order("서가을", 2, hold="자재 기다림").id, "mixed": mixed_order(3, f2=(2,)).id}


# --------------------------------------------------------------------------- #
# G10 — 작업 시트 단추
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name,role,part", BLOCKED)
def test_G10_파트_계정_작업_시트는_불량_알리기만(client, name, role, part) -> None:
    ids = _orders()
    login(client, factory_user(name, factory=2, role=role, part=part))
    for label, device, edit in DEVICES:
        for key, oid in ids.items():
            foot = _foot(_sheet(client, oid, device, edit=edit))
            assert DEFECT in foot, (name, label, key)
            finish = part == "inspect" and key == "making"  # 공정 넷 끝 = 검수 파트 계정만 [제작 완료](답 63 — test_production_finish_path_1129)
            for btn in WHOLE:
                assert (btn in foot) == (finish and btn == WHOLE[3]), (name, label, key, btn)
            assert ">보류<" not in foot and ">보류 해제<" not in foot and ("제작 완료" in foot) == finish, (name, label, key)


@pytest.mark.parametrize("name,role,team,part,lead", ALLOWED)
def test_G10_반장과_관리자는_주문_전체_단추를_그대로_본다(client, name, role, team, part, lead) -> None:
    ids = _orders()
    login(client, factory_user(name, factory=2, role=role, team=team, part=part, lead=lead))
    for label, device, edit in DEVICES:
        pages = {key: _foot(_sheet(client, oid, device, edit=edit)) for key, oid in ids.items()}
        for key, foot in pages.items():
            assert DEFECT in foot and WHOLE[0] in foot, (name, label, key)  # [보류] · [보류 해제]
        assert WHOLE[1] in pages["wait"] or "data-tablet-sheet-muted" in pages["wait"], (name, label)  # [제작 시작](또는 도면 확정 대기 글)
        for key in ("making", "hold"):
            assert WHOLE[2] in pages[key] and WHOLE[3] in pages[key], (name, label, key)
        assert ">보류 해제<" in pages["hold"] or "보류 해제</button>" in pages["hold"], (name, label)
        assert WHOLE[2] in pages["mixed"] and WHOLE[4] in pages["mixed"], (name, label)  # [2공장 제작 완료]


def test_G10_패킹은_제_판정_그대로_파트_계정과_반장이_같다(client) -> None:
    oid = add_order("강단비", 2, done=ALL_STEPS).id
    seen = []
    for person in (make_user("김재단", part="cut"), make_user("박반장", lead=True)):
        login(client, person)
        seen.append("data-foms-packing-trigger" in _foot(_sheet(client, oid, TABLET)))
    assert seen[0] == seen[1], seen


def test_G10_단추가_부르는_API_도_반장_관리자_문을_지난다() -> None:
    """2026-11-29 답 54 "서버도 막기" — 시트에서 뺀 단추 넷의 API 는 생산 쓰기 문 뒤에 반장 · 관리자 문(test_production_lead_gate_1129)."""
    src = _read("foms/api/production/orders.py")
    for path in ("start", "complete", "cancel", "hold"):
        head = src.split(f'route("/<int:order_id>/production/{path}", methods=["POST"])', 1)[1].split("def ", 1)[0]
        assert "@_production_steps_edit_required" in head and "@lead_or_admin_required(" in head, path


# --------------------------------------------------------------------------- #
# G11 · D15 — 펜 켬 도면 보기 머리 줄
# --------------------------------------------------------------------------- #
def _font_px(css: str, selector: str) -> int:
    rule = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert rule, selector
    size = re.search(r"font-size:\s*calc\((\d+)px \* var\(--foms-fs, 1\)\)", rule.group(1))
    assert size, (selector, rule.group(1))
    return int(size.group(1))


def test_G11_보는_줄_이름_칸과_쓴_사람_시각은_줄이지_않고_품목_글부터() -> None:
    css = _read("static/css/contexts/production/pen-record.css")
    assert "[data-pp-pview] > .pp-pttl, [data-pp-pview] > .pp-pmeta { flex-shrink: 0; }" in css
    assert ".pp-psub { flex: 0 100 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis;" in css  # 품목 글은 줄어든다
    assert ".pp-pttl { flex: 0 1 auto;" in css  # 쓰는 줄 제목은 그대로(그 줄엔 품목 글이 없다)
    overlays = _read("templates/production/partials/home_parts_overlays.html")
    view = overlays.split('<div class="pp-pset" data-pp-pview>', 1)[1].split("</div>", 1)[0]
    # 고르개(>)가 닿는 자리 — 이름 칸 · 품목 글 · 쓴 사람 시각이 보는 줄의 바로 아래 자식
    assert '<h2 class="pp-pttl" id="foms-part-view-title" data-pp-v-title>' in view and '<span class="pp-psub" data-pp-v-sub>' in view
    assert '<span class="pp-pmeta" data-pp-pmeta hidden>' in view


def test_D15_위_닫기_글은_아래_닫기와_같은_크기() -> None:
    pen = _read("static/css/contexts/production/pen-record.css")
    parts = _read("static/css/contexts/production/parts.css")
    assert _font_px(pen, ".pp-pbar .pp-pb[data-pp-v-close]") == _font_px(parts, ".pp-close") == 19
    assert '<button type="button" class="pp-pb pp-pb--plain" data-pp-v-close>‹ 닫기</button>' in _read(
        "templates/production/partials/home_parts_overlays.html")
    assert "56px" not in pen  # 머리 줄 큰 단추는 그대로 없다(9번 답) — 키 52px 그대로
    for rel in ("templates/production/partials/home_styles.html", "templates/production/sheet.html"):
        assert f"css/contexts/production/pen-record.css') }}}}?v=20261129x" in _read(rel), rel  # 11-29 x: 펜으로 찍는 동안 누른 꼴(pen-tap)


# --------------------------------------------------------------------------- #
# D11 — 폰 첫 화면 글
# --------------------------------------------------------------------------- #
def test_D11_폰은_태블릿에서_보여요_세로_태블릿과_모르는_기기는_지금_글(client, cohort) -> None:
    add_order("한여름", 1)
    login(client, make_user("김재단", part="cut"))
    set_cookies(client, PHONE)
    phone = get_html(client, HOME)
    assert ROTATE_PHONE in phone and ROTATE_TABLET not in phone
    for label, cookies in (("세로 태블릿", PORTRAIT), ("가로 태블릿", TABLET), ("화면 쿠키 없음", {"foms_ptr": "coarse", "foms_vw": "narrow"})):
        set_cookies(client, cookies)
        page = get_html(client, HOME + "?tab=parts")  # 파트 계정 태블릿 판 = 도면 카드 화면(2026-11-29)
        assert ROTATE_TABLET in page and ROTATE_PHONE not in page, label


# --------------------------------------------------------------------------- #
# D1 · D2 — 끊김 받은 시각 · 날 장 오류 글(Node, 진짜 첫 화면 위)
# --------------------------------------------------------------------------- #
def test_D1_D2_끊김_받은_시각과_날_장_오류_글_Node(client, cohort, tmp_path) -> None:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    for off in (1, 2, 3, 4):
        add_order(f"가람{off}", off)
    login(client, make_user("김재단", part="cut"))
    set_cookies(client, TABLET)
    page = tmp_path / "home.html"
    page.write_text(get_html(client, HOME), encoding="utf-8")
    proc = subprocess.run([node, str(ROOT / "tests/support/production_home_offline_node_checks.js"), str(page),
                           json.dumps({"offline": OFFLINE, "server": SERVER}, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr


def test_D1_D2_원문_계약과_핀() -> None:
    days = _read("static/js/production/foms-production-home-days.js")
    assert f"var SERVER_TEXT = '{SERVER}';" in days and f"var OFFLINE_TEXT = '{OFFLINE}';" in days
    assert "if (answered && navigator.onLine !== false) { setDayBusy(false, SERVER_TEXT); return; }" in days
    home = _read("static/js/production/foms-production-home.js")
    assert "sync.textContent = !navigator.onLine ? hm : (minutes < 1 ? '방금 받음'" in home and "'에 받음'" not in home
    assert "function onlineState() { root.classList.toggle('is-offline', !navigator.onLine); tick(); }" in home
    for rel, src in (("foms-production-home.js", home), ("foms-production-home-days.js", days)):
        assert len(src.splitlines()) < 300, rel
    assert f"foms-production-home.js') }}}}?v={HOME_JS_PIN}" in _read("templates/production/partials/home_scripts.html")
    assert f"foms-production-home-days.js') }}}}?v={PIN}" in _read("templates/production/partials/home_early.html")
