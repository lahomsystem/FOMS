"""PC 출고표 '준비' 칸 · 줄 왼쪽 띠 · 오른쪽 세부 창 '준비' 칸 — 설계서 2026-12-03-mobile-shipment-my-schedule §4.4 · §6 ② · §7.

- 스위치 FOMS_SHIP_PHONE_V2(사람 번호)를 끄면 화면 · 쿼리 모두 지금 그대로(칸 · 링크 · 띠 · colspan 10).
- 켜면 11칸: '시공시간' 뒤에 '준비'(나머지 순서 그대로), colspan 11, AS 줄 · 외주 시공 줄은 빈칸(지방 상차 · 협력사 시공은 배지).
- 칸 너비: dashboard-columns.js 에 ready 열쇠(저장 폭은 열쇠로 읽어 옛 값이 산다).
- [이미지 저장] 그림에는 '준비' 칸이 없다(사용자 원문 "이미지 저장 시 에는 이 내용은 필요없어") — image-export.js 칸 목록.
- 세부 창 '준비' 칸은 face=pc(pc-ship-sheet.js 가 붙인다) · 스위치 켠 사람만, 태블릿 서랍은 그대로.
- CSS 색은 목업 색 계열 + 사장님 상태 배지 기준(11-13: 쌍마다 ΔE ≥ 10 · 색약 흉내 ≥ 6) · 무채색 없음 · PC 띠는 PC 문지기 안 · 글자 calc(Npx * var(--foms-fs, 1)) 13px 이상.
- 쿼리: 줄 3 → 9 에도 PC 표 쿼리 수 그대로(켬 = 끔), 세부 창은 제작 중 주문만 +2.
"""
from __future__ import annotations

import re
from itertools import combinations
from pathlib import Path

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import Order, OrderScheduleDate, SystemSetting, User
from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances

ROOT = Path(__file__).resolve().parents[2]
URL = "/erp/shipment"
MOUSE_PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
PC_GATE = "@media (min-width: 992px) and (pointer: fine)"
SETTINGS = {
    "construction_workers": [{"name": "가짜기사A", "capacity": 30, "off_dates": []}],
    "as_technicians": ["가짜AS기사"],
    "separate_installers": [{"name": "가짜부산지사", "kind": "partner"}, {"name": "가짜행거외주", "kind": "outsource"}],
}
OLD_KEYS = ["detail", "customer", "orderer", "product", "spec", "address", "construction_time", "drawing_managers",
            "construction_workers", "manager"]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _login(client, monkeypatch, *, on: bool, username: str = "ready_col_admin", team: str = "CS", role: str = "ADMIN"):
    user = User(username=username, password=generate_password_hash("x"), role=role, team=team, name=username, is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    for name, value in MOUSE_PC.items():
        client.set_cookie(name, value, domain="localhost")
    if on:
        monkeypatch.setenv("FOMS_SHIP_PHONE_V2_ENABLED", "true")
        monkeypatch.setenv("FOMS_SHIP_PHONE_V2_COHORT", str(user.id))
    else:
        monkeypatch.delenv("FOMS_SHIP_PHONE_V2_ENABLED", raising=False)
        monkeypatch.delenv("FOMS_SHIP_PHONE_V2_COHORT", raising=False)
    return user


def _order(name: str, stage: str, *, workers=("가짜기사A",), status: str | None = None, as_visit: bool = False) -> int:
    day = get_today_kst().isoformat()
    schedule = {"as_visit": {"date": day, "type": "AS"}} if as_visit else {"construction": {"date": day}}
    sd = {"workflow": {"stage": stage}, "parties": {"customer": {"name": name}, "manager": {"name": "가짜영업"}},
          "schedule": schedule, "shipment": {"construction_workers": list(workers)},
          "items": [{"product_name": "가짜장", "spec_width": "1200"}], "drawing_assignees": [{"name": "가짜도면"}]}
    o = Order(received_date=day, customer_name=name, phone="010-0000-0000", address="가짜시 가짜로 1", product="가짜장",
              status=status or stage, manager_name="가짜영업", is_erp_order=True, structured_data=sd, erp_stage_code=stage,
              scheduled_date=day)
    db_session.add(o)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=o.id, kind="as_visit" if as_visit else "construction", date=day,
                                     source="beta_schedule"))
    db_session.commit()
    return o.id


def _seed() -> dict[str, int]:
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    return {
        "late": _order("가짜늦음", "DRAWING"),
        "make": _order("가짜제작", "PRODUCTION"),
        "made": _order("가짜완료", "CONSTRUCTION"),
        "outsource": _order("가짜외주", "CONSTRUCTION", workers=("가짜행거외주",)),
        "partner": _order("가짜협력", "CONSTRUCTION", workers=("가짜부산지사",)),
        "as": _order("가짜AS", "COMPLETED", workers=("가짜AS기사",), status="AS", as_visit=True),
    }


def _table(html: str) -> str:
    start = html.index('id="shipment-dashboard-table"')
    return html[start:html.index("</table>", start)]


def _row(table: str, oid: int) -> str:
    start = table.index(f'<tr id="shipment-row-{oid}"')
    end = table.find('<tr id="shipment-row-', start + 10)
    return table[start:end if end > 0 else len(table)]


def _ready_cell(row: str) -> str:
    m = re.search(r'<td class="shipment-ready-cell" data-col-key="ready" data-label="준비">(.*?)</td>', row, re.S)
    assert m, "준비 칸이 없다"
    return m.group(1)


# --------------------------------------------------------------------------- #
# 표
# --------------------------------------------------------------------------- #
def test_스위치_끄면_지금_표_그대로(client, monkeypatch):
    _login(client, monkeypatch, on=False)
    _seed()
    html = client.get(f"{URL}?date={get_today_kst().isoformat()}").get_data(as_text=True)
    table = _table(html)
    assert re.findall(r'<th[^>]*data-col-key="(\w+)"', table) == OLD_KEYS
    assert re.findall(r'<col data-col-key="(\w+)"', table) == OLD_KEYS
    assert 'data-col-key="ready"' not in html and "data-ready=" not in html and "ship-rb" not in html
    assert "ready-badge.css" not in html and "준비" not in table
    assert set(re.findall(r'colspan="(\d+)"', table)) == {"10"}


def test_스위치_켜면_시공시간_뒤_준비_칸(client, monkeypatch):
    _login(client, monkeypatch, on=True)
    ids = _seed()
    html = client.get(f"{URL}?date={get_today_kst().isoformat()}").get_data(as_text=True)
    table = _table(html)
    new_keys = OLD_KEYS[:7] + ["ready"] + OLD_KEYS[7:]
    assert re.findall(r'<th[^>]*data-col-key="(\w+)"', table) == new_keys  # 나머지 순서 그대로
    assert re.findall(r'<col data-col-key="(\w+)"', table) == new_keys
    assert '<th data-col-key="ready">준비<button class="col-resize-handle"' in table
    assert set(re.findall(r'colspan="(\d+)"', table)) == {"11"}
    assert "css/contexts/shipment/ready-badge.css?v=20261203b" in html  # 12-03 b: 사장님 기준(11-13)으로 다시 고른 색
    expect = {"late": "도면 늦음", "make": "제작 중", "made": "제작 완료", "partner": "제작 완료"}
    for name, label in expect.items():
        row = _row(table, ids[name])
        key = {"도면 늦음": "late", "제작 중": "make", "제작 완료": "made"}[label]
        assert f'data-ready="{key}"' in row.split(">", 1)[0], name
        assert _ready_cell(row) == f'<span class="ship-rb ship-rb--{key}">{label}</span>', name
    # 외주 시공 줄 · AS 방문 줄은 빈칸 · 띠 없음(협력사 시공은 우리가 만들어 배지가 붙는다 — 위 partner)
    for name in ("outsource", "as"):
        row = _row(table, ids[name])
        assert "data-ready=" not in row.split(">", 1)[0], name
        assert _ready_cell(row) == "", name


def test_영업팀도_보기만_칸은_같다(client, monkeypatch):
    """준비 칸은 읽기 칸 — 출고 편집 권한(D31)과 상관없이 같은 배지."""
    _login(client, monkeypatch, on=True, username="ready_col_sales", team="SALES", role="STAFF")
    ids = _seed()
    html = client.get(f"{URL}?date={get_today_kst().isoformat()}&mine=0").get_data(as_text=True)
    table = _table(html)
    assert _ready_cell(_row(table, ids["make"])) == '<span class="ship-rb ship-rb--make">제작 중</span>'
    assert "data-ship-worker-cell" not in table  # 대조 — 보기만 하는 계정(이름판 안 열림)


def test_칸_너비_열쇠와_초기화():
    cols = _read("static/js/shipment/dashboard-columns.js")
    m = re.search(r"ready:\s*\{ defaultWidth: (\d+), minWidth: (\d+), resizable: true \}", cols)
    assert m and int(m.group(1)) > int(m.group(2)) >= 96
    assert "var STORAGE_KEY = 'foms.shipmentDashboard.columnWidths.v2';" in cols  # 열쇠를 안 바꿔 옛 저장 폭이 산다
    assert "applyWidthsToCols(table, {});" in cols  # [컬럼 폭 초기화] = 기본 폭(준비 칸 포함)
    assert len(cols.splitlines()) < 300


def test_이미지_저장_그림에는_준비_칸이_없다():
    """그림은 자기 칸 목록으로 새 표를 만들고 칸 이름(data-label · data-col-key)으로 골라 읽는다 — 준비 칸 · 띠는 저절로 빠진다."""
    js = _read("static/js/shipment/image-export.js")
    block = js[js.index("var COLUMNS = ["):js.index("];", js.index("var COLUMNS = ["))]
    keys = re.findall(r"key: '(\w+)'", block)
    assert keys == ["no", "customer", "orderer", "product", "spec", "address", "construction_time", "drawing_managers",
                    "construction_workers", "manager"]
    assert "준비" not in block and not re.search(r"""['"]ready['"]|col-key="ready"|data-ready""", js)
    extract = js[js.index("function extractRow(tr)"):js.index("function collectRows(")]
    assert "준비" not in extract and "data-ready" not in extract


# --------------------------------------------------------------------------- #
# 세부 창
# --------------------------------------------------------------------------- #
def test_세부_창_준비_칸은_face_pc_와_스위치_켠_사람만(client, monkeypatch):
    day = get_today_kst().isoformat()
    user = _login(client, monkeypatch, on=True)
    ids = _seed()
    sheet = f"{URL}/tablet-sheet/{ids['make']}?date={day}"
    pc = client.get(sheet + "&face=pc").get_data(as_text=True)
    assert 'data-ship-ready="make"' in pc and '<div class="foms-ship-sheet__card-title">준비</div>' in pc
    assert pc.count('class="ship-steps__i') == 5 and pc.count('class="ship-proc__i') == 4
    assert re.search(r'<span class="ship-rd__k">생산</span><span class="ship-rd__v">제작 대기</span>', pc)  # 회차 없음
    tablet_on = client.get(sheet).get_data(as_text=True)
    assert "ship-rd" not in tablet_on  # 태블릿 서랍(face 없음)은 그대로
    for name in ("outsource", "as"):
        assert "ship-rd" not in client.get(f"{URL}/tablet-sheet/{ids[name]}?date={day}&face=pc").get_data(as_text=True)
    monkeypatch.delenv("FOMS_SHIP_PHONE_V2_COHORT")
    off = client.get(sheet + "&face=pc").get_data(as_text=True)
    assert off == tablet_on == client.get(sheet).get_data(as_text=True)  # 끈 사람 = 지금 서랍 그대로
    assert user.id


def test_pc_세부_창_js_가_face_pc_를_붙인다():
    js = _read("static/js/shipment/pc-ship-sheet.js")
    assert "'face=pc'" in js and "url.indexOf('face=') === -1" in js
    assert len(js.splitlines()) < 300 and "jQuery" not in js
    entry = _read("static/js/shipment/shipment-entry.js")
    pin = re.search(r"'/static/js/shipment/pc-ship-sheet\.js\?v=(\d{8}[a-z])'", entry).group(1)
    assert pin == "20261204a"  # 12-04 세부 창 [별도 시공] 켜기 걷어냄(제품별 시공자 §8.4)
    assert "SHIP_JS_V = '20261204a'" in entry  # 12-04 image-export.js(제품별 시공자 그림)로 올랐다
    assert "shipment-entry.js') }}?v=20261203z" in _read("templates/shipment/partials/dashboard_scripts.html")


def test_템플릿은_조각_매크로를_쓰고_인라인_스타일이_없다():
    marks = _read("templates/shipment/partials/ready_marks.html")
    assert "style=" not in re.sub(r"\{#.*?#\}", "", marks, flags=re.S)
    assert "{% macro ready_badge(ready)" in marks and "{% macro ready_section(view)" in marks
    main = _read("templates/shipment/partials/dashboard_main.html")
    assert "{{ ready_badge(r.ship_ready) }}" in main and 'colspan="10"' not in main
    assert "{{ ready_section(ready_view) }}" in _read("templates/shipment/partials/tablet_sheet.html")


# --------------------------------------------------------------------------- #
# CSS — 문지기 · 글자 · 색
# --------------------------------------------------------------------------- #
def _css() -> str:
    return re.sub(r"/\*.*?\*/", "", _read("static/css/contexts/shipment/ready-badge.css"), flags=re.S)


def _tokens(text: str, prefix: str) -> dict[str, str]:
    return dict(re.findall(rf"--{prefix}(\w+-(?:bg|fg|band)):\s*(#[0-9a-f]{{6}});", text))


def test_css_pc_띠와_칸은_문지기_안():
    css = _css()
    gate = css.index(PC_GATE)
    head, tail = css[:gate], css[gate:]
    assert tail.rstrip().endswith("}") and css.count("@media") == 1
    for sel in ("#shipment-dashboard-table", ".foms-pc-ship-drawer", "td.shipment-ready-cell"):
        assert sel not in head, sel  # PC 표 · PC 창 규칙은 문지기 밖에 없다(태블릿 · 폰 무영향)
        assert sel in tail, sel
    assert "box-shadow: inset 6px 0 0 var(--ship-rd-band);" in tail
    assert ":not(:target):not(.erp-ship-change-flash)" in tail  # 시공일 바뀜 점프 반짝임은 그대로
    assert "style=" not in css


def test_css_글자_크기는_배율_따라_13px_이상():
    css = _css()
    sizes = re.findall(r"font-size:\s*([^;]+);", css)
    assert sizes
    for val in sizes:
        m = re.fullmatch(r"calc\((\d+)px \* var\(--foms-fs, 1\)\)", val.strip())
        assert m and int(m.group(1)) >= 13, val


STATES = ("draw", "make", "made", "ready", "go", "late")
#: 사장님 상태 배지 기준(2026-11-13)으로 재서 고른 값 — 목업 색 계열(보라 · 주황 · 파랑 · 초록 · 청록 · 빨강)은 지킨다.
PALETTE = {
    "draw-bg": "#e9d9ff", "draw-fg": "#5b21b6", "draw-band": "#782efc",
    "make-bg": "#ffe1c9", "make-fg": "#9a3412", "make-band": "#e75616",
    "made-bg": "#aac3e4", "made-fg": "#1e3a8a", "made-band": "#456ed1",
    "ready-bg": "#aee2a2", "ready-fg": "#065f46", "ready-band": "#1c9765",
    "go-bg": "#b2e7e6", "go-fg": "#155e75", "go-band": "#258ea4",
    "late-bg": "#efc1bd", "late-fg": "#991b1b", "late-band": "#d43b2e",
}
#: 색 계열(HSL 색상 각도) — 뜻이 바뀌지 않게. 빨강은 0도 언저리.
FAMILY = {"draw": (250, 285), "make": (10, 40), "made": (200, 230), "ready": (100, 165), "go": (170, 200), "late": (0, 12)}


def _passes(c1: str, c2: str) -> bool:
    """정상 ΔE2000 ≥ 10 · 녹색약 · 적색약 흉내 뒤 ≥ 6."""
    normal, deu, pro = pair_distances(hex_rgb(c1), hex_rgb(c2))
    return normal >= 10 and deu >= 6 and pro >= 6


def test_색_값_대비_계열_무채색():
    import colorsys

    ours = _tokens(_css(), "ship-rd-")
    assert ours == PALETTE
    for s in STATES:
        bg, fg = hex_rgb(ours[f"{s}-bg"]), hex_rgb(ours[f"{s}-fg"])
        assert contrast_ratio(fg, bg) >= 4.5, s  # 글자는 자기 바탕 위 4.5:1 이상
        assert contrast_ratio(hex_rgb(ours[f"{s}-band"]), hex_rgb("#ffffff")) >= 3, s  # 흰 칸 위 띠
        for part in ("bg", "fg", "band"):
            h, _l, sat = colorsys.rgb_to_hls(*(c / 255 for c in hex_rgb(ours[f"{s}-{part}"])))
            assert sat >= 0.3, (s, part)  # 무채색 배지 금지
            if part != "fg":
                lo, hi = FAMILY[s]
                assert lo <= round(h * 360) <= hi, (s, part, round(h * 360))


def test_상태_쌍은_바탕끼리_띠끼리_모두_기준을_넘는다():
    """사장님 기준(2026-11-13): 15쌍 모두 정상 ΔE2000 ≥ 10 · 적색약 · 녹색약 흉내 뒤 ≥ 6. 세부 창 단계 띠도 같은 값(같은 토큰)."""
    ours = _tokens(_css(), "ship-rd-")
    for part in ("bg", "band"):
        bad = [(a, b) for a, b in combinations(STATES, 2) if not _passes(ours[f"{a}-{part}"], ours[f"{b}-{part}"])]
        assert bad == [], (part, bad)
    # 음성 대조 — 목업 색은 이 기준에 못 미쳤다(이 시험이 그것을 잡는지)
    # (값은 목업 docs/design/mockups/mobile-shipment-schedule-bc.html 의 것을 옮겨 적었다 — 시험이 docs/ 를 읽지 않게)
    mock = {"draw-bg": "#ede9fe", "made-bg": "#dbeafe", "ready-bg": "#d1fae5", "late-bg": "#fee2e2"}
    assert not _passes(mock["draw-bg"], mock["made-bg"]) and not _passes(mock["ready-bg"], mock["late-bg"])
    # 배지 · 줄 띠 · 세부 창 단계 띠는 상태마다 한 줄에서 같은 토큰을 받는다(단계 띠가 따로 색을 두지 않는다)
    css = _css()
    for s in STATES:
        assert (f'[data-ready="{s}"], .ship-rb--{s}, .ship-steps--{s} {{ --ship-rd-bg: var(--ship-rd-{s}-bg); '
                f'--ship-rd-fg: var(--ship-rd-{s}-fg); --ship-rd-band: var(--ship-rd-{s}-band); }}') in css, s
    for sel, body in re.findall(r"(\.ship-steps[^{]*)\{([^}]*)\}", css):
        own = re.sub(r"var\(--foms-[\w-]+, #[0-9a-f]{3,6}\)", "", body)  # 공용 글자 · 판 토큰의 기본값은 뺀다
        literal = re.findall(r"#[0-9a-f]{6}", own)
        assert literal in ([], ["#e3e6eb"]), (sel, literal)  # 고정 값은 아직 안 온 단계의 회색 바닥 줄 하나뿐


def _extras_pill(tone: str) -> str:
    """시공시간 알약 바탕(dashboard-table-extras.css — 이 일에서 안 바꾼다)."""
    extras = _read("static/css/contexts/shipment/dashboard-table-extras.css").split("오전 · 오후 배지", 1)[1]
    for body in re.findall(r'\.shipment-text-view\[data-time-tone="%s"\] \{([^}]*)\}' % tone, extras):
        found = re.search(r"background: (#[0-9a-f]{6});", body)
        if found:
            return found.group(1)
    raise AssertionError(tone)


def test_옆_칸_시공시간_알약과도_갈린다():
    """'제작 완료' · '도면 늦음' 배지가 바로 옆 칸 오전(파랑) · 오후(분홍) 알약과 같은 색으로 보이지 않게(알약 색은 그대로)."""
    am, pm = _extras_pill("am"), _extras_pill("pm")
    assert (am, pm) == ("#dbeafe", "#fde2ec")
    for s in ("made", "late"):
        for pill in (am, pm):
            assert _passes(PALETTE[f"{s}-bg"], pill), (s, pill)


def test_별도_시공_종류_배지와_같은_색이_아니다():
    """뜻이 다른 배지라 모양(테두리 · 모서리)으로 갈리지만, 바탕 색 값이 겹치지 않게 — 정상 ΔE2000 6 이상(보고서에 잰 값)."""
    sep = _read("static/css/contexts/shipment/separate-install.css")
    kinds = dict(re.findall(r'\.ship-sep-kb\[data-sep-kind="(\w+)"\] \{ background: (#[0-9a-f]{6});', sep))
    for state, kind in (("draw", "outsource"), ("ready", "partner"), ("make", "load")):
        assert PALETTE[f"{state}-bg"] != kinds[kind]
        assert pair_distances(hex_rgb(PALETTE[f"{state}-bg"]), hex_rgb(kinds[kind]))[0] >= 6, (state, kind)


# --------------------------------------------------------------------------- #
# 쿼리 수
# --------------------------------------------------------------------------- #
def _count(client, url: str) -> int:
    seen: list[str] = []

    def _before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    dc.reset_dashboard_cache_runtime_for_tests()
    event.listen(engine, "before_cursor_execute", _before)
    try:
        assert client.get(url).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return len(seen)


@pytest.mark.parametrize("on", [False, True], ids=["끔", "켬"])
def test_pc_표_쿼리_수는_줄_수와_스위치와_무관(client, monkeypatch, on):
    _login(client, monkeypatch, on=on, username=f"ready_q_{on}")
    day = get_today_kst().isoformat()
    stages = ["DRAWING", "PRODUCTION", "CONSTRUCTION"]
    for i in range(3):
        _order(f"가짜쿼리{i}", stages[i % 3])
    url = f"{URL}?date={day}"
    client.get(url)
    small = _count(client, url)
    for i in range(6):
        _order(f"가짜쿼리{10 + i}", stages[i % 3])
    big = _count(client, url)
    assert big - small <= 0, (on, small, big)
    html = client.get(url).get_data(as_text=True)
    assert html.count('class="shipment-ready-cell"') == (9 if on else 0)
    # 스위치를 켜도 PC 표 쿼리는 늘지 않는다 — 끈 값과 견준다(같은 시험 안에서 다시 잰다)
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_ENABLED", "false")
    assert _count(client, url) == big


def test_세부_창_쿼리는_제작_중만_2개_더(client, monkeypatch):
    _login(client, monkeypatch, on=True, username="ready_sheet_q")
    day = get_today_kst().isoformat()
    ids = {stage: _order(f"가짜창{stage}", stage) for stage in ("DRAWING", "PRODUCTION", "CONSTRUCTION")}
    client.get(f"{URL}/tablet-sheet/{ids['DRAWING']}?date={day}")  # 데우기(첫 요청의 사람 · 설정 읽기)
    for stage, oid in ids.items():
        base = _count(client, f"{URL}/tablet-sheet/{oid}?date={day}")
        pc = _count(client, f"{URL}/tablet-sheet/{oid}?date={day}&face=pc")
        assert pc - base == (2 if stage == "PRODUCTION" else 0), (stage, base, pc)
