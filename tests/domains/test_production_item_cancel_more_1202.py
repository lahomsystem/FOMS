"""품목 취소 표를 더 붙일 곳(사장님 2026-12-02 답 218, 글자 그대로 "PC 날짜 줄, 인쇄 시트, 제작 완료 · 기다림 작은 칸" — '불량' 탭은 안 고르심).

- PC 날짜 줄: '수정 제작' 표 자리(답 201)에 같은 꼴 '화장대 취소' — 확인 뒤에도 남는다. 그 줄 바뀐 글에서는 "품목 취소 화장대"를 뺀다(같은 말
  두 번 금지 · 태블릿 줄과 같은 규칙). PC 찾기 · PC 내 공정 줄은 고르지 않아 지금처럼 표 없이 바뀐 글.
- 제작 완료 · 기다림 작은 칸: 태블릿 날짜 장 · 도면 카드 판 작은 칸, PC 날짜 탭 작은 줄 — 표만(기다림은 '바뀐 것'이 원래 안 뜬다). 태블릿 작은
  칸 표 글은 뒤에 짧게 "취소 1"로 바뀌었다(사장님 2026-12-02 답 230 ② — PC 작은 줄은 긴 글 그대로).
- 인쇄 시트: '만들 것' 표 맨 뒤에 치수 그대로 줄 그은 줄 + 확인 칸 '취소' 글(흑백 인쇄에서도 읽힌다). 총 자수는 뺀 값.
- 쿼리 수 그대로(이미 읽은 주문 값).

품목 취소는 진짜 API 로 한다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order, ProductionRun
from tests.domains.test_production_item_cancel_tag_1202 import (  # noqa: F401  _cohort = 준비물(새 흐름 셸)
    HOME, PC, TABLET, TAG, _ack, _cancel, _cohort, _count, _get, _iso, _login, _order, _qrow, _user,
)

ROOT = Path(__file__).resolve().parents[2]
PRINT = "/erp/production/print/{}"
PIN = "20261222asr"  # 12-22 as: 띠 아래 'AS n' 보라 · 12-03 q: 영어 보기 고침 넷(답 264 · 265) · home.css(12-03 sp: 별도 시공 ④ 생산 탭(종류 배지 · '별도 n' 청록) · 12-03 k: 영어 보기 도면 판(위 줄 한 줄 · 글 조각 바꾸기) · 12-03 e: 영어 보기([한 | EN] 단추 · 영어 탭 단위 빼기 · 글 바꾸기) · 12-02 s: 띠 아래 색 설명 '실측 전' — 답 219)
PRINT_PIN = "20261222asl"  # print.css


def _stage(oid: int, stage: str) -> None:
    """주문 단계를 옮긴다(준비물) — 시공 = 제작 완료 작은 칸, 고객컨펌 = 기다림 칸."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["workflow"]["stage"] = stage
    order.structured_data, order.erp_stage_code, order.status = sd, stage, stage
    flag_modified(order, "structured_data")
    if stage != "PRODUCTION":
        db_session.query(ProductionRun).filter_by(order_id=oid).delete()
    db_session.commit()


def _people():
    return _user("반장가짜", lead=True), _user("영업서가짜", team="SALES", role="MANAGER")


def _pc_row(html: str, oid: int) -> str:
    return html.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]


def _chip(html: str, oid: int) -> str:
    found = re.search(rf'<(a|span) class="fph-wi[^"]*"[^>]*/sheet/{oid}"[^>]*>(.*?)</\1>', html, re.S)
    assert found, f"작은 칸 #{oid} 없음"
    return found.group(2)


# --------------------------------------------------------------------------- #
# PC 날짜 줄
# --------------------------------------------------------------------------- #
def test_PC_날짜_줄_표는_확인_뒤에도_바뀐_글은_한_번(client) -> None:
    lead, sales = _people()
    oid, _keys = _order("PC표가짜")
    other, _ok = _order("PC대조가짜")
    _cancel(client, sales, oid)
    day = HOME + f"?day={_iso(2)}&view=day"
    row = _pc_row(_get(client, lead, day, PC), oid)
    assert '<span class="fpc-pr"><em class="fph-rwk">화장대 취소</em> 붙박이장, 드레스룸' in row  # 옛: 표 없음
    assert "품목 취소" not in row  # 옛: <span class="fpc-cl">품목 취소 화장대</span> — 표가 같은 말을 한다
    _ack(client, lead, oid)
    row = _pc_row(_get(client, lead, day, PC), oid)
    assert '<em class="fph-rwk">화장대 취소</em>' in row  # 확인 뒤에도 남는다
    assert "fph-rwk" not in _pc_row(_get(client, lead, day, PC), other)  # 대조군


def test_PC_찾기_내_공정_줄은_지금대로_바뀐_글(client) -> None:
    """고르지 않은 PC 찾기 · PC 내 공정 줄은 표 없이 바뀐 글 "품목 취소 화장대"(확인 전만) 그대로."""
    lead, sales = _people()
    oid, _keys = _order("PC찾기가짜")
    _cancel(client, sales, oid)
    found = _pc_row(_get(client, lead, HOME + "?tab=all", PC), oid)
    assert "<span class=\"fpc-cl\">품목 취소 화장대 · " in found and "fph-rwk" not in found
    steps = _get(client, lead, HOME + "?tab=steps", PC)
    qrow = steps.split(f'data-foms-home-qrow="{oid}"', 1)[1].split("data-foms-home-qrow=", 1)[0]
    assert '<span class="fpc-cl">품목 취소 화장대</span>' in qrow and "fph-rwk" not in qrow


def test_PC_날짜_탭_작은_줄_제작_완료_기다림(client) -> None:
    lead, sales = _people()
    done, _k1 = _order("PC완료가짜")
    wait, _k2 = _order("PC기다림가짜")
    _stage(wait, "CONFIRM")
    for oid in (done, wait):
        _cancel(client, sales, oid)
    _stage(done, "CONSTRUCTION")
    html = _get(client, lead, HOME + f"?day={_iso(2)}&view=day", PC)
    for oid in (done, wait):
        mini = _pc_row(html, oid)
        assert '<span class="fpc-pr"><em class="fph-rwk">화장대 취소</em> 붙박이장, 드레스룸</span>' in mini, mini
        assert "fpc-cl" not in mini  # 기다림 · 제작 완료는 '바뀐 것'이 원래 안 뜬다(D20) — 표만


# --------------------------------------------------------------------------- #
# 태블릿 작은 칸(날짜 장 · 도면 카드 판)
# --------------------------------------------------------------------------- #
def test_태블릿_작은_칸_제작_완료_기다림(client) -> None:
    lead, sales = _people()
    done, _k1 = _order("완료칸가짜")
    wait, _k2 = _order("기다림칸가짜")
    plain, _k3 = _order("보통칸가짜")
    _stage(wait, "CONFIRM")
    for oid in (done, wait):
        _cancel(client, sales, oid)
    for oid in (done, plain):
        _stage(oid, "CONSTRUCTION")
    pane = _get(client, lead, HOME + f"?day={_iso(2)}&view=day")
    short = '<em class="fph-rwk">취소 1</em>'  # 작은 칸은 짧은 글(답 230 ② — test_production_item_cancel_short_1202.py)
    assert f'<b class="fph-wi__nm">완료칸가짜</b>{short}<small>#{done} · 붙박이장, 드레스룸</small>' in _chip(pane, done)  # 옛: 표 없음
    assert f'<b class="fph-wi__nm">기다림칸가짜</b>{short}<small>#{wait} · 붙박이장, 드레스룸</small>' in _chip(pane, wait)
    assert "fph-rwk" not in _chip(pane, plain)  # 대조군
    board = _get(client, lead, HOME + f"?tab=parts&part=cut&day={_iso(2)}", TABLET)  # 도면 카드 판의 작은 칸도 같은 조각
    assert short in _chip(board, done) and short in _chip(board, wait) and "fph-rwk" not in _chip(board, plain)


def test_작은_칸_표_꼴() -> None:
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    body = re.search(r"\.fph-wi > em\.fph-rwk \{([^}]*)\}", css).group(1)
    assert "flex-shrink: 0" in body and "color: var(--fph-danger)" in body and "background: var(--fph-danger-50)" in body
    assert "font-size: calc(13px * var(--foms-fs, 1))" in body  # 새 글자 크기는 배율을 따른다
    styles = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
    assert f"css/contexts/production/home.css') }}}}?v={PIN}" in styles


# --------------------------------------------------------------------------- #
# 인쇄 시트
# --------------------------------------------------------------------------- #
def test_인쇄_시트_취소_품목_줄_긋기와_취소_글(client) -> None:
    lead, sales = _people()
    oid, _keys = _order("인쇄가짜")
    _cancel(client, sales, oid)
    html = _get(client, lead, PRINT.format(oid))
    spec = html.split('<table class="foms-print__spec">', 1)[1].split("</table>", 1)[0]
    assert "총 자수 18.0" in html  # 2400 + 3000 = 5400 ÷ 300 — 취소한 화장대는 빼고 센다(작업 시트와 같다)
    assert spec.index("드레스룸") < spec.index('<tr class="is-x">')  # 맨 뒤
    assert ('<tr class="is-x"><td>화장대</td><td class="is-num">1200</td><td class="is-num">1</td>'
            '<td class="foms-print__box-cell"><b>취소</b></td></tr>') in spec  # 옛: 화장대 줄 없음
    css = (ROOT / "static/css/contexts/production/print.css").read_text(encoding="utf-8")
    assert ".foms-print__spec tr.is-x td:not(.foms-print__box-cell) { color: #4b525d; text-decoration: line-through 2px #111; }" in css
    assert f"css/contexts/production/print.css') }}}}?v={PRINT_PIN}" in (ROOT / "templates/production/print_sheet.html").read_text(encoding="utf-8")
    plain, _k = _order("인쇄대조가짜")
    assert 'class="is-x"' not in _get(client, lead, PRINT.format(plain))  # 대조군


# --------------------------------------------------------------------------- #
# 쿼리 수
# --------------------------------------------------------------------------- #
def test_쿼리_수_그대로(client) -> None:
    lead, sales = _people()
    oid, _keys = _order("쿼리가짜")
    done, _k = _order("쿼리완료가짜")
    _stage(done, "CONSTRUCTION")
    screens = {"PC 날짜": (HOME, PC), "PC 날짜 장": (HOME + f"?day={_iso(2)}&view=day", PC),
               "태블릿 날짜 장": (HOME + f"?day={_iso(2)}&view=day", None), "인쇄": (PRINT.format(oid), None)}

    def measure() -> dict[str, int]:
        out = {}
        for name, (url, cookies) in screens.items():
            _login(client, lead, cookies)
            client.get(url)
            out[name] = _count(lambda u=url: client.get(u))
        return out

    before = measure()
    _cancel(client, sales, oid)
    _stage(done, "PRODUCTION")
    _cancel(client, sales, done)
    _stage(done, "CONSTRUCTION")
    after = measure()
    assert after == before, (before, after)
