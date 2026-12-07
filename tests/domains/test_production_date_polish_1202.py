"""날짜 줄 다듬기 셋(사장님 2026-12-02 답 201, 셋 다 고름 — "PC에도 '수정 제작' 표, 상차일 오늘도 '내일' 칩, '실측 전'만 있는 날 막대").

* PC 날짜 줄에도 태블릿 · 폰과 같은 '수정 제작' 표(답 108 — 품목 칸 맨 앞 빨간 작은 표, 같은 판정 ``rework_active`` · 같은 빨강 값).
* 상차일이 지난 지방 주문에만 붙던 시공 칩 '내일'(답 109)을 상차일이 **오늘**인 지방 주문에도("시공 내일 12/3 (목)").
* '실측 전' 줄만 있는 날의 띠 막대가 비어 있었다(답 110 에서 빨강 조각을 뺌) → 연한 조각 하나(기다림 칸 '실측 전' 줄 바탕과 같은
  막힘 옅은 주황 ``--fph-wait-50`` — 새 색 없음 · 무채색 아님)로 주문이 있는 날임을 보인다. 마감 경고 · 빨강에는 여전히 안 든다.

대조군: 새 주문 PC 줄(표 없음) · 상차일이 아직인 지방 주문(시공 칩은 날만) · 만들 주문이 섞인 날(막대는 지금 조각 그대로).
이름은 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from foms.services.datetime_kst import get_today_kst
from foms.services.production_home_days import production_home_days
from tests.domains.test_production_polish_days_1201 import (
    _bucket_row,
    _due,
    _iso,
    _login,
    _order,
    _pane,
    _plain,
    _rule,
    _row,
)
from tests.support.color_contrast import hex_rgb, pair_distances

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "static/css/contexts/production"
TPL = ROOT / "templates/production"
HOME = "/erp/production/home"
PIN = "20261207asc"  # pc.css — 12-03 q: 영어 보기 고침 넷(답 264 · 265) · 12-03 p: 영어 보기 PC 위 줄 칸 사이(영어만) · 12-02 w: 엣지 창 색 이름표(test_production_pc_edge_color_1202) · 12-02 p
#: home.css 는 그 뒤 품목 취소 표(사장님 답 204 — 남은 공정 · 찾기 줄 표 꼴 · 답 218 — 작은 칸 표 꼴)가 두 번 더 올렸다(pc.css 는 그대로).
HOME_PIN = "20261207asc"  # 12-03 q: 영어 보기 고침 넷(답 264 · 265) · 12-03 sp: 별도 시공 ④ 생산 탭(종류 배지 · '별도 n' 청록) · 12-03 k: 영어 보기 도면 판(위 줄 한 줄 · 글 조각 바꾸기) · 12-03 e: 영어 보기([한 | EN] 단추 · 영어 탭 단위 빼기 · 글 바꾸기)


def _pc_pane(client, key: str) -> str:
    client.set_cookie("foms_ptr", "fine")
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _pc_pr(pane: str, oid: int) -> str:
    row = pane.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('data-foms-home-dayrow=', 1)[0]
    return re.search(r'<span class="fpc-pr">(.*?)</span>', row, re.S).group(1)


# ── ① PC 날짜 줄 '수정 제작' 표 ────────────────────────────────────────────────────────────────


def test_pc_date_row_has_rework_tag(client):
    _login(client, lead=True)
    rework = _order("수정가짜", _iso(2), production={"rework": {"active": True, "count": 1, "reason": "문짝 흠", "by_name": "반장가짜"}})
    new = _order("새주문가짜", _iso(2))
    pane = _pc_pane(client, _iso(2))
    assert _pc_pr(pane, rework).startswith('<em class="fph-rwk">수정 제작</em> 붙박이장')  # 옛: '붙박이장 · 1800' (표 없음)
    assert "수정 제작" not in _pc_pr(pane, new)  # 대조군: 새 주문은 표 없음
    pc = (CSS / "pc.css").read_text(encoding="utf-8")
    body = _rule(pc, ".fpc-pr em.fph-rwk")
    assert "background: var(--fpc-danger-50)" in body and "color: var(--fpc-danger-ink)" in body  # 태블릿 표와 같은 값(#fef2f2 · #b91c1c)
    assert "font-size" not in body  # 글자 크기 그대로(PC 80% 배율 — 줄이지 않음)
    for tpl in ("partials/home_styles.html", "sheet.html"):
        assert f"css/contexts/production/pc.css') }}}}?v={PIN}" in (TPL / tpl).read_text(encoding="utf-8"), tpl


# ── ② 상차일 오늘 지방 주문 시공 칩 '내일' ──────────────────────────────────────────────────────


def test_loading_today_row_build_chip_says_tomorrow(client):
    _login(client, lead=True)
    oid = _order("지방오늘가짜", _iso(1), regional=True, loading=_iso(0))  # 상차 오늘 → 지난 7일 장, 시공 내일
    row = _row(_pane(client, "recent"), oid)
    assert f"<i>시공</i><b>내일 {_plain(1)}</b>" in _due(row)  # 옛: "<b>12/3 (목)</b>"('내일' 빠짐)
    assert "data-foms-home-ship><i>상차</i>" in row  # 상차 표 그대로


def test_control_future_loading_keeps_plain_build_chip(client):
    """대조군: 상차일이 아직(내일)인 지방 주문은 지금처럼 시공 칩은 날만(남은 날은 상차 표)."""
    _login(client, lead=True)
    oid = _order("지방내일가짜", _iso(2), regional=True, loading=_iso(1))
    assert f"<i>시공</i><b>{_plain(2)}</b>" in _due(_row(_pane(client, _iso(1)), oid))


# ── ③ '실측 전'만 있는 날 막대 연한 조각 ────────────────────────────────────────────────────────


def test_pre_measure_only_day_gets_one_light_piece_not_red():
    today = get_today_kst()
    pre_only = production_home_days([], today, pre_rows=[_bucket_row(2, "wait", pre=True), _bucket_row(3, "wait", pre=True)])
    day = pre_only["strip"][1]
    assert day["segs"] == [{"k": "m", "x": 0, "w": 100}] and day["total"] == 2  # 옛: [] (빈 막대)
    assert day["arrival"]["state"] == "calm" and day["wait_head"] is None  # 마감 경고 · 빨강 없음(답 110 그대로)
    mixed = production_home_days([_bucket_row(1, "prod")], today, pre_rows=[_bucket_row(2, "wait", pre=True)])["strip"][1]
    assert [s["k"] for s in mixed["segs"]] == ["w"]  # 대조군: 만들 주문이 있는 날은 지금 조각 그대로('실측 전' 조각 없음)
    empty = production_home_days([], today)["strip"][1]
    assert empty["segs"] == []  # 대조군: 주문이 없는 날은 빈 막대 그대로


def test_light_piece_color_is_existing_wait_tint():
    home = (CSS / "home.css").read_text(encoding="utf-8")
    assert _rule(home, ".fph-sd__bar rect.is-m").strip() == "fill: var(--fph-wait-50);"  # '실측 전' 줄 바탕과 같은 값(새 색 없음)
    light = re.search(r"--fph-hold-50:\s*(#[0-9a-f]{6})", home).group(1)
    for other in ("#f7f8fa", "#f3f4ff", "#f59e0b", "#b91c1c", "#7c2d12"):  # 막대 바탕 · 고른 줄 바탕 · 미정 · 빨강 · 막힘 짙은 주황
        normal, deu, pro = pair_distances(hex_rgb(light), hex_rgb(other))
        assert normal >= 10 and deu >= 6 and pro >= 6, (other, round(normal, 1), round(deu, 1), round(pro, 1))
    assert f"css/contexts/production/home.css') }}}}?v={HOME_PIN}" in (TPL / "partials/home_styles.html").read_text(encoding="utf-8")


def test_tablet_strip_draws_light_piece(client, monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    from tests.support.production_factory_seed import TABLET, set_cookies

    _login(client, lead=True)
    _order("실측가짜일", _iso(3), stage="MEASURE")
    set_cookies(client, TABLET)
    html = client.get(HOME + f"?day={_iso(3)}").get_data(as_text=True)
    strip = html.split(f'data-foms-home-daybtn="{_iso(3)}"', 1)[1].split("</a>", 1)[0]
    assert '<rect class="is-m" x="0" y="0" width="100" height="10"/>' in strip  # 옛: 막대 없음(빈 가운데 칸)
