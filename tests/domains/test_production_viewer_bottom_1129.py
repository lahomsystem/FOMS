"""생산 도면 '크게 보기' 아래 줄 — [크게] · [도면 수정 요청](2026-11-29 UI 평가 G9 · G5).

* G5: [도면 수정 요청]이 카드마다 주 단추 바로 위 한 줄(121 × 44)을 차지했다 → 사장님 답 "크게 보기 아래 줄". 카드엔 보이지 않는 표
  (``.pp-req`` — 고르기 · 막힘 숨김)만 남고(카드 키 44px 줄음), 단추는 크게 보기 아래 줄 빈 칸. 창이 있는 사람(``part_board.can_request``)만,
  지금 장 카드에 표가 있고 숨지 않은 장에서만 보인다(카드가 그리던 조건 그대로 — 막힌 장 · 막힌 뒤엔 없음). 여는 창 · 고르기 · 글은 그대로
  (보던 장이 미리 골라짐), 창의 Esc 는 창만 닫는다(뒤 크게 보기는 그대로).
* G9: 확대는 손가락 두 개 · 두 번 두드리기뿐이었다(장갑 손은 벌리기가 안 된다) → 아래 줄 [크게] = 2.5배, 한 번 더 = 원래대로. 손가락 확대와
  같은 상태(손가락으로 키운 뒤 누르면 1배 · aria-pressed 가 따라감), 장을 넘기면 1배, 그림이 아닌 장 · 못 받은 그림엔 없음(CSS).

서버가 그린 진짜 판 위에서 보기 JS(viewer → zoom → 창 drawing-request)를 Node 로 돌린다(tests/support/production_viewer_zoom_node_checks.js).
되돌리면 실패: 카드에 요청 단추가 다시 보임 · 아래 줄 단추 없음 · [크게]가 손가락 확대와 따로 놂 · 막힌 장에도 요청 단추 · Esc 가 크게 보기까지 닫음.
이름은 지어낸 값이다(최엣지 · 남생산 · 가짜고객).
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from tests.support.production_factory_seed import PART_NONE, TABLET, factory_user, mixed_order, set_cookies
from tests.support.production_part_claim_seed import login, make_user

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "tests/support/production_viewer_zoom_node_checks.js"
PARTS_CSS = ROOT / "static/css/contexts/production/parts.css"
PIN = "20261129v"  # 11-29 v: 펜 입력 손날 문(확대 usable(e)) · 쓰기 JS 셋 사슬
CARRIER = '<span class="pp-req" data-pp-req data-pp-req-opts="'
BOTTOM = re.compile(r'data-pp-v-by></span>\s*'
                    r'<button type="button" class="foms-prod-home__btn pp-vbig" data-pp-v-big aria-pressed="false">크게</button>\s*'
                    r'(<button type="button" class="foms-prod-home__btn pp-vreq" data-pp-v-req hidden>도면 수정 요청</button>\s*)?'
                    r'<span class="pp-vsp"></span>')


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _cards(html: str, oid: int) -> dict[int, str]:
    out = {}
    for card in re.findall(r"<article class=\"pp-card[^>]*>.*?</article>", html, flags=re.S):
        head = card.split(">", 1)[0]
        if "data-pp-card" in head and f'data-order-id="{oid}"' in head:
            out[int(re.search(r'data-no="(\d+)"', head).group(1))] = card
    return out


def _page(client, tmp_path: Path) -> tuple[Path, int]:
    """그림 셋(1공장) 주문 · 파트 계정(최엣지) 판. 확정 도면 칸은 실데이터처럼 원본 주소."""
    seed = mixed_order(3, f2=())
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    for f in sd["drawing_current_files"]:
        f["view_url"] = "/api/files/view/" + f["key"]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    login(client, factory_user("최엣지", part="edge"))
    set_cookies(client, TABLET)
    html = client.get(PART_NONE).get_data(as_text=True)
    page = tmp_path / "board.html"
    page.write_text(html, encoding="utf-8")
    return page, seed.id


def _strip(page: Path, oid: int, no: int) -> Path:
    """그 장 카드의 표를 뺀 판 — 판이 표를 안 그리는 장(보낸 · 도면 고치는 중 장) 흉내."""
    html = page.read_text(encoding="utf-8")
    card = _cards(html, oid)[no]
    assert card.count(CARRIER) == 1
    out = page.with_name("board_stripped.html")
    out.write_text(html.replace(card, re.sub(r'<span class="pp-req" data-pp-req data-pp-req-opts="[^"]*"></span>', "", card)), encoding="utf-8")
    return out


def _run(page: Path, steps: list[dict], **want) -> list[dict]:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(CHECK), str(page), json.dumps({"steps": steps, **want}, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["out"]


# --------------------------------------------------------------------------- #
# 서버가 그린 판 — 카드엔 표만, 아래 줄에 [크게] · [도면 수정 요청]
# --------------------------------------------------------------------------- #
def test_카드엔_보이는_요청_단추가_없고_아래_줄에_크게와_요청(client, cohort, tmp_path) -> None:
    page, oid = _page(client, tmp_path)
    html = page.read_text(encoding="utf-8")
    cards = _cards(html, oid)
    assert sorted(cards) == [1, 2, 3]
    for no, card in cards.items():
        assert "도면 수정 요청" not in card and "pp-req\"" not in card.replace(CARRIER, ""), no  # 카드에 단추 없음(G5)
        assert card.count(CARRIER) == 1, no  # 보이지 않는 표 하나(고르기 = 그 사람 몫 장)
    bottom = BOTTOM.search(html)
    assert bottom and bottom.group(1), "아래 줄 = 담당 글 → [크게] → [도면 수정 요청](처음엔 숨김 — 장을 열면 보기 JS 가 켠다) → 빈 칸"
    assert html.count("data-pp-v-big") == 1 and html.count("data-pp-v-req") == 1


def test_창이_없는_읽기_전용은_크게만(client, cohort) -> None:
    seed = mixed_order(2, f2=())
    login(client, make_user("남생산", team="PRODUCTION"))
    set_cookies(client, TABLET)
    html = client.get("/erp/production/home?tab=parts&day=none").get_data(as_text=True)  # 읽기 전용은 '도면 카드' 화면에서 판을 본다
    assert _cards(html, seed.id) and 'id="foms-part-request-modal"' not in html
    bottom = BOTTOM.search(html)
    assert bottom and not bottom.group(1)  # [크게]는 누구나, [도면 수정 요청]은 창이 있는 사람만
    assert "data-pp-v-req" not in html and "data-pp-req" not in html


# --------------------------------------------------------------------------- #
# [크게] — 손가락 확대와 같은 상태(G9)
# --------------------------------------------------------------------------- #
def test_크게는_2_5배_한_번_더는_원래대로_손가락_확대와_어긋나지_않음(client, cohort, tmp_path) -> None:
    page, _ = _page(client, tmp_path)
    pinch = [{"do": "touch", "type": "touchstart", "touches": [[350, 300], [450, 300]], "changed": [[350, 300], [450, 300]]},
             {"do": "touch", "type": "touchmove", "touches": [[250, 300], [550, 300]], "changed": [[250, 300], [550, 300]]},
             {"do": "touch", "type": "touchend", "touches": [], "changed": [[0, 0], [0, 0]]}]
    double = [{"do": "clock", "ms": 1000}, {"do": "tap", "x": 600, "y": 300}, {"do": "tap", "x": 600, "y": 300}]
    out = _run(page, [{"do": "open", "no": 1}, {"do": "big"}, {"do": "big"}] + pinch + [{"do": "big"}]
               + double + [{"do": "big"}, {"do": "big"}, {"do": "step", "by": 1}])
    opened, on, off = out[0], out[1], out[2]
    assert opened["big"] == {"hidden": False, "pressed": "false"} and opened["bigText"] == "크게"
    # 그림 왼쪽 위 기준(UI 평가 D2 — 도면 제목 · 깊이 글 쪽): 칸 800×600 · 그림 800×400(위 100) → 2.5배 그림의 왼쪽 위가 칸 왼쪽 위(경계까지 = tx 600 · ty 200)
    assert on.get("missing") is False and (on["scale"], on["tx"], on["ty"], on["anim"]) == (2.5, 600, 200, True)
    assert on["transform"] == "translate(600px, 200px) scale(2.5)" and on["big"]["pressed"] == "true" and on["zoomed"] is True
    assert on["bigText"] == "원래대로"  # 눌린 동안 단추 글(D2)
    assert (off["scale"], off["transform"], off["big"]["pressed"], off["bigText"]) == (1, "", "false", "크게")
    assert (out[4]["scale"], out[4]["big"]["pressed"]) == (3, "true")  # 손가락으로 3배 — 단추 상태도 따라감
    assert (out[6]["scale"], out[6]["big"]["pressed"]) == (1, "false")  # 손가락으로 키운 뒤 [크게] = 원래대로(2.5배로 안 뜀)
    assert (out[9]["scale"], out[9]["big"]["pressed"]) == (2.5, "true")  # 두 번 두드리기 = 같은 상태
    assert (out[10]["scale"], out[11]["scale"]) == (1, 2.5)
    moved = out[12]
    assert (moved["scale"], moved["page"], moved["big"]["pressed"]) == (1, "2 / 3", "false")  # 장을 넘기면 1배


def test_그림이_아닌_장_못_받은_그림엔_크게가_없고_자리_꼴() -> None:
    css = PARTS_CSS.read_text(encoding="utf-8")
    # 보기 JS 는 파일 장 · 못 받은 그림에서 그림을 숨긴다(img.hidden) — 그때 [크게]도 없다(눌러도 하는 일 없음)
    assert ".pp-view:has([data-pp-v-img][hidden]) .pp-vbig { display: none; }" in css
    assert ".pp-vbig { min-width: 64px; }" in css  # ◀ ▶ 와 같은 폭(누름 칸 56 높이 — 공용 단추)
    req = re.search(r"\.pp-vbot \.pp-vreq \{([^}]*)\}", css).group(1)  # 카드에 있던 꼴(비평 C15 — 할 일 단추보다 앞서 눈에 띄지 않게)
    assert "color: var(--fph-text2)" in req and "font-size: calc(15px * var(--foms-fs, 1))" in req and "var(--fph-brand" not in req
    assert ".pp-card .pp-req { display: none; }" in css  # 카드엔 표만(카드 키 44px 줄음)
    assert not re.search(r"\.pp-card \.pp-req \{[^}]*min-height", css) and "> .pp-req" not in css


# --------------------------------------------------------------------------- #
# [도면 수정 요청] — 지금 장 카드 표 · 같은 창 · Esc 는 창만(G5)
# --------------------------------------------------------------------------- #
def test_아래_줄_요청은_보던_장으로_창을_열고_Esc_는_창만_닫는다(client, cohort, tmp_path) -> None:
    page, oid = _page(client, tmp_path)
    out = _run(page, [{"do": "open", "no": 2}, {"do": "req"}, {"do": "esc"}], request=True)
    opened, asked, esc = out
    assert opened["vreq"] == {"hidden": False, "pressed": None} and opened["rq"]["open"] is False
    assert asked.get("missing") is False and asked["rq"]["open"] is True and asked["rq"]["who"].endswith(f"#{oid}")
    assert asked["rq"]["picks"] == [["도면 1", "false"], ["도면 2", "true"], ["도면 3", "false"]]  # 보던 장이 미리 골라짐(창 그대로)
    assert (esc["stopped"], esc["rq"]["open"], esc["hidden"]) == (True, False, False)  # 창만 닫히고 크게 보기는 그대로
    assert esc["focus"] == "data-pp-v-req"  # 초점은 누른 단추로


def test_막힌_장은_아래_줄에_요청이_없고_그_사이_막히면_열지_않는다(client, cohort, tmp_path) -> None:
    page, oid = _page(client, tmp_path)
    out = _run(page, [{"do": "open", "no": 1}, {"do": "mark_hidden"}, {"do": "req"}, {"do": "updated"}, {"do": "step", "by": 1}],
               request=True)
    assert out[0]["vreq"]["hidden"] is False
    hidden_mark = out[1]
    assert hidden_mark["had_mark"] is True and hidden_mark["vreq"]["hidden"] is False  # 30초 받아 오기 setBlock — 크게 보기는 아직 안 그림
    refused = out[2]
    assert (refused["rq"]["open"], refused["vreq"]["hidden"]) == (False, True)  # 누르면 창 없이 단추만 숨김(서버도 409)
    assert out[3]["vreq"]["hidden"] is True  # 다시 그려도 숨김(카드 표 = 숨김)
    assert (out[4]["page"], out[4]["vreq"]["hidden"]) == ("2 / 3", False)  # 다른 장은 그 장 표대로
    # 표가 없는 장(보낸 · 도면 고치는 중 장 — 판이 표를 안 그린다)은 처음부터 없다
    out = _run(_strip(page, oid, 2), [{"do": "open", "no": 2}, {"do": "req"}, {"do": "step", "by": -1}], request=True)
    assert (out[0]["vreq"]["hidden"], out[1]["rq"]["open"], out[2]["vreq"]["hidden"]) == (True, False, False)


# --------------------------------------------------------------------------- #
# 원문 계약 · 핀
# --------------------------------------------------------------------------- #
def test_원문_계약과_핀() -> None:
    viewer = (ROOT / "static/js/production/foms-production-parts-viewer.js").read_text(encoding="utf-8")
    zoom = (ROOT / "static/js/production/foms-production-parts-zoom.js").read_text(encoding="utf-8")
    request = (ROOT / "static/js/production/foms-production-drawing-request.js").read_text(encoding="utf-8")
    assert "req.hidden = !mark || mark.hidden;" in viewer and "current: function ()" in viewer
    assert "var r = img.getBoundingClientRect();\n    zoomTo(s.scale > 1.05 ? 1 : TAP_ZOOM, r.left, r.top, true);" in zoom  # 그림 왼쪽 위 기준(D2)
    assert "big.textContent = s.scale > 1 ? '원래대로' : '크게';" in zoom
    assert "big.setAttribute('aria-pressed'" in zoom and "big.addEventListener('click', toggle)" in zoom
    assert "t.closest('[data-pp-v-req]')" in request and "e.stopPropagation(); close();" in request
    assert "board.onCardUpdated()" in request  # 보낸 뒤 열린 크게 보기 다시 그림
    for name, src in (("viewer", viewer), ("zoom", zoom), ("request", request)):
        assert len(src.splitlines()) < 300, name
        assert "innerHTML" not in src and "const " not in src and "let " not in src and "=>" not in src, name  # ES5 꼴
    scripts = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    for name, pin in (("parts-viewer", "20261203r"), ("parts-zoom", PIN), ("drawing-request", "20261129q")):  # request 11-29 q: 한 장 주문 안 풀림(시뮬 ⑤)
        assert f"js/production/foms-production-{name}.js') }}}}?v={pin}\" defer></script>" in scripts, name
    assert scripts.count("foms-production-parts-viewer.js") == 1  # 펜 켬 · 꺼짐 같은 파일 · 같은 핀
    styles = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
    assert f"css/contexts/production/parts.css') }}}}?v=20261202f" in styles  # 11-29 g: 카드 · 아래 줄 · 창 셋 합친 parts.css
