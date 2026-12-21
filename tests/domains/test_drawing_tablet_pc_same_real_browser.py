"""도면팀 · 관리자가 태블릿으로 여는 도면 작업실이 PC 화면 그대로인지 진짜 크롬으로 잰다(작업 카드 w-1219-8d79ff11 #43).

사장님 원문: "+ 테블릿 도면 화면을 PC 와 맞춰" · "도면 테블릿에 PC nav 바도 다 보이는데 다른 탭과 마찬 가지로 pC bar는 빼".
질문 창 답: 태블릿 PC 화면은 "도면팀에게만" · "관리자도 PC 화면".

글자 시험(test_drawing_tablet_pc_same.py · test_drawing_tablet_review_rows.py)은 HTML 에 `dw-pc-same` 표식이 있는지,
CSS 파일에 숨김 선택자 글이 있는지만 본다. 미디어 조건이나 레일 조건이 어긋나 머리 줄 메뉴가 다시 보여도 통과한다.
여기서는 태블릿(1280×800, 터치) · PC(1280×800, 마우스) 크롬에서 실제로 그려진 모양을 잰다.

- 도면팀 · 관리자 태블릿: 목록 · 상세에서 PC 머리 줄 메뉴(.layout-header · .layout-global-nav · .erp-pro-nav)가
  안 보이고(계산된 display · visibility · 크기), 왼쪽 레일은 보인다.
- 영업 태블릿(음성 대조): PC 화면 표식이 없고 도면 썸네일이 태블릿 크기 그대로다.
- 도면팀 PC: 같은 머리 줄 메뉴가 실제로 보인다(태블릿에서 숨은 것이 진짜 그 칸이라는 대조) · 상세의 최종 도면 목록 줄
  카드(다섯 칸이 한 줄 · 단추 크기 · 글자 크기)와 도면 썸네일 크기가 태블릿과 같다.

로컬 준비물 서버(파일 SQLite)를 띄운다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

CHROME = (".layout-header", ".layout-global-nav", ".erp-pro-nav")
SHOWN = """(sel) => [...document.querySelectorAll(sel)].map(e => { const b = e.getBoundingClientRect(), s = getComputedStyle(e);
  return s.display !== 'none' && s.visibility !== 'hidden' && b.width > 0 && b.height > 0; })"""
LAYOUT = """() => { const box = e => { const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; };
  const card = document.querySelector('[data-handover-card]');
  return {
    cols: card ? [...card.querySelectorAll('.dw-fh-col')].map(e => Math.round(e.getBoundingClientRect().top)) : [],
    colFont: card ? [...card.querySelectorAll('.dw-fh-col__v')].map(e => getComputedStyle(e).fontSize) : [],
    buttons: card ? [...card.querySelectorAll('.dw-fh-btn')].filter(e => e.checkVisibility()).map(e => [e.innerText.trim(), ...box(e)]) : [],
    thumbs: [...document.querySelectorAll('.drawing-gateway-thumb')].filter(e => e.checkVisibility()).map(box),
  }; }"""


def _order_id(srv) -> int:
    return int(re.search(r"SEEDED drawing_final_pen order=(\d+)", Path(srv.log_path).read_text(encoding="utf-8")).group(1))


def _open(page, url: str) -> None:
    page.goto(url)
    page.wait_for_load_state("networkidle")


def _chrome_shown(page) -> dict[str, list[bool]]:
    """머리 줄 메뉴 칸마다 보이는지(칸이 하나도 없으면 빈 목록 — 시험이 헛돌지 않게 부른 쪽이 따로 본다)."""
    return {sel: page.evaluate(SHOWN, sel) for sel in CHROME}


def _session(pw, mx, srv, outside, login, viewport: str, who: str):
    ctx = mx.make_context(pw, viewport)
    ctx.route(outside[0], outside[1])
    page = ctx.new_page()
    page.set_viewport_size({"width": 1280, "height": 800})
    login(page, srv.base_url, *srv.login_for(who))
    return ctx, page


def _check_tablet_pc_same(page, urls: list[str], who: str) -> None:
    assert page.evaluate("matchMedia('(pointer: coarse) and (orientation: landscape)').matches"), "태블릿 가로 조건에서 재야 한다"
    for url in urls:
        _open(page, url)
        assert page.locator(".dw-pc-same").count() == 1, f"{who} 태블릿 {url}: PC 화면 표식이 있어야 한다"
        shown = _chrome_shown(page)
        assert all(shown.values()), f"{who} 태블릿 {url}: 머리 줄 메뉴 칸이 문서에 있어야 잴 수 있다 {shown}"
        assert not any(any(v) for v in shown.values()), f"{who} 태블릿 {url}: PC 머리 줄 메뉴가 보인다 {shown}"
        rail = page.evaluate(SHOWN, ".foms-tablet-rail")
        assert rail == [True], f"{who} 태블릿 {url}: 왼쪽 레일이 보여야 한다 {rail}"


def test_drawing_team_and_admin_tablet_hide_pc_header_and_match_pc_layout() -> None:
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    with sync_api.sync_playwright() as pw:
        try:
            mx.make_context(pw, "tablet").browser.close()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("drawing_final_pen").start()
        opened = []
        try:
            oid = _order_id(srv)
            listing, detail = f"{srv.base_url}/erp/drawing-workbench", f"{srv.base_url}/erp/drawing-workbench/{oid}"

            def session(viewport: str, who: str):
                ctx, page = _session(pw, mx, srv, (OUTSIDE, _outside), login, viewport, who)
                opened.append(ctx)
                return page

            # 도면팀 · 관리자 태블릿 — 머리 줄 메뉴 숨김 · 레일 보임
            tablet = session("tablet", "drafter")
            _check_tablet_pc_same(tablet, [listing, detail], "도면팀")
            tablet_layout = tablet.evaluate(LAYOUT)
            _check_tablet_pc_same(session("tablet", "admin"), [listing, detail], "관리자")

            # 영업 태블릿(음성 대조) — PC 화면 표식 없음 · 태블릿 모양 썸네일 그대로
            sales = session("tablet", "sales")
            for url in (listing, detail):
                _open(sales, url)
                assert sales.locator(".dw-pc-same").count() == 0, f"영업 태블릿 {url}: PC 화면 표식이 없어야 한다"
            sales_thumbs = sales.evaluate(LAYOUT)["thumbs"]

            # 도면팀 PC — 머리 줄 메뉴가 실제로 보이고, 상세 배치가 태블릿과 같다
            pc = session("pc", "drafter")
            assert not pc.evaluate("matchMedia('(pointer: coarse)').matches"), "PC 는 마우스 조건에서 재야 한다"
            _open(pc, detail)
            shown = _chrome_shown(pc)
            assert all(shown.values()) and all(all(v) for v in shown.values()), f"PC 에서는 머리 줄 메뉴가 보여야 한다 {shown}"
            pc_layout = pc.evaluate(LAYOUT)

            assert len(tablet_layout["cols"]) == 5 and len(set(tablet_layout["cols"])) == 1, \
                f"태블릿 최종 도면 목록 줄: 다섯 칸이 한 줄이어야 한다 {tablet_layout['cols']}"
            assert len(pc_layout["cols"]) == 5 and len(set(pc_layout["cols"])) == 1, pc_layout["cols"]
            assert tablet_layout["colFont"] == pc_layout["colFont"], (tablet_layout["colFont"], pc_layout["colFont"])
            assert [b[0] for b in tablet_layout["buttons"]] == ["펜으로 확인하고 저장", "최종 도면 올리기", "생산으로 넘기기"]
            assert tablet_layout["buttons"] == pc_layout["buttons"], (tablet_layout["buttons"], pc_layout["buttons"])
            assert tablet_layout["thumbs"] and tablet_layout["thumbs"] == pc_layout["thumbs"], \
                (tablet_layout["thumbs"], pc_layout["thumbs"])
            assert sales_thumbs and sales_thumbs != pc_layout["thumbs"], \
                f"대조: 영업 태블릿 썸네일은 태블릿 크기라 PC 와 달라야 잰 값이 뜻이 있다 {sales_thumbs}"
            assert srv.egress_requests() == []
        finally:
            srv.stop()
            for ctx in opened:
                ctx.browser.close()
