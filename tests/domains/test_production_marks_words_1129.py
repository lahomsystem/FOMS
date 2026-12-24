"""생산 화면 말 · 표시 어긋남 고침(2026-11-29 사장님 답 62 · 65 · 66 · 67 — UI 다시 평가 R2 · R4 · R5 · R6 · R7 · D7 · 시뮬 다듬기 ④).

- R7 + 공장 바뀜(답 66 "바뀐 장에만"): 카드 빨간 표 '도면 수정 중'은 영업 요청이 고른 장에만, '공장 바뀜'은 옮긴 장에만. 대조군: 어느 장인지
  모르는 바뀜(시공일 · 대상 안 고른 요청 · 지금 장에 없는 옛 열쇠)은 모든 장.
- R5(답 67 "막대를 줄과 같게 셈"): 띠 막대 = 줄 큰 글과 같은 판정 — 만드는 중이라도 지금 공정 담당이 없으면 미정. 대조군: 완료 · 안 온 도면 그대로,
  담당 있는 줄은 작업 중. 태블릿(새 흐름) · PC 띠 둘 다, 같은 한 번의 표시 줄 읽기로(쿼리 수 그대로).
- R6(답 65 "열 맞추고 머리에 한 번"): 네 칸 폭 같게(--fph-step-w) · '만들 것 N' 머리에 공정 이름 한 번. 폰은 넷으로 똑같이 나눔.
- R4: 바뀐 것 · 찾기 줄 큰 글도 담당 없으면 '재단 미정'(날짜 줄과 같은 stage_none).
- R2: 누른 카드가 판에서 빠지면(그 자리 · 나중에 화면을 다시 받아 빠짐 모두) 알림은 화면 아래 가운데.
- '외 1': 같이 작업 창 "→ … 작업 중" 줄에 새로 들어오는 사람 이름이 보인다.
- D7: 줄 큰 글이 '미정'이면 미정 글 색(is-w) — PC 상태 칸도.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production import change_tag as ct
from foms.services.production.change_tag import REVISION_TAG, change_tag
from foms.services.production.part_card_crew import crew_view
from foms.services.production_change_alerts import _build_change_lists, _factory_change_item
from foms.services import production_home_days as phd
from models import Order, OrderEvent, ProductionPartMark, ProductionRun
from tests.domains.test_production_multi_holder_board import cohort  # noqa: F401
from tests.domains.test_production_part_board import _board, _files, _order, _today
from tests.domains.test_production_part_board import _user as _board_user
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_home_step_panel_seed import get_html as _get
from tests.support.production_open_home import open_home
from tests.support.production_orders import worker
from tests.support.production_part_claim_seed import login

ROOT = Path(__file__).resolve().parents[2]
HOME = "/erp/production/home"
CSS = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8").replace("\r\n", "\n")
NEAR_JS = (ROOT / "static/js/production/foms-production-parts-near.js").read_text(encoding="utf-8").replace("\r\n", "\n")
PC_COOKIES = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}


def _later(minutes: int = 60 * 12) -> datetime.datetime:
    """창 시작(주문 만든 때) 뒤 — 만든 때 칸이 KST 로 찍혀도 뒤가 되게 넉넉히."""
    return now_utc_naive().replace(microsecond=0) + datetime.timedelta(minutes=minutes)


# --------------------------------------------------------------------------- #
# R7 + 공장 바뀜 — 바뀐 장에만
# --------------------------------------------------------------------------- #
def test_card_alerts_keeps_targeted_lines_on_their_sheet_only() -> None:
    entries = [{"key": "k0", "sheet_id": "s0"}, {"key": "k1", "sheet_id": "s1"}, {"key": "k2"}]
    request = {"kind": "drawing", "label": "도면 수정 요청", "targets": ["sheet:s1"]}
    moved = {"kind": "factory", "label": "공장 바뀜", "targets": ["file:k2"]}
    date = {"kind": "construction_date", "label": "시공일 변경"}
    got = {e["key"]: change_tag(ct.card_alerts([request, moved, date], e, entries)) for e in entries}
    assert got == {"k0": "시공일 바뀜", "k1": "도면 · 시공일 바뀜", "k2": "공장 · 시공일 바뀜"}  # 이름을 다 적는다(D6 ②)
    only = {e["key"]: change_tag(ct.card_alerts([request], e, entries)) for e in entries}
    assert only == {"k0": "", "k1": REVISION_TAG, "k2": ""}  # 요청 안 받은 장은 표 없음(R7)
    # 대조: 대상이 지금 장에 없는 옛 열쇠 · 대상 없는 줄 = 주문 전체
    stale = {"kind": "drawing", "label": "도면 수정 요청", "targets": ["sheet:gone"]}
    assert all(change_tag(ct.card_alerts([stale], e, entries)) == REVISION_TAG for e in entries)
    assert all(change_tag(ct.card_alerts([date], e, entries)) == "시공일 바뀜" for e in entries)


def test_alert_lines_carry_the_sheets_they_name() -> None:
    at = (_later()).strftime("%Y-%m-%d %H:%M:%S")
    sd = {"drawing_current_files": [{"key": "k0", "sheet_id": "s0"}, {"key": "k1", "sheet_id": "s1"}]}
    new = {"action": "REQUEST_REVISION", "at": at, "target_idents": ["sheet:s1"], "target_drawing_keys": ["k1"]}
    old = {"action": "REQUEST_REVISION", "at": at, "target_drawing_keys": ["k0"]}  # 옛 줄 — key 를 지금 도면으로 푼다
    whole = {"action": "REQUEST_REVISION", "at": at}
    alerts, _ = _build_change_lists([], {**sd, "drawing_transfer_history": [new, old, whole]}, None, None)
    assert [a.get("targets") for a in alerts] == [["sheet:s1"], ["sheet:s0"], []]
    resend, _ = _build_change_lists([], {**sd, "drawing_transfer_history": [{"action": "TRANSFER", "transferred_at": at}]}, None, None)
    assert "targets" not in resend[0]  # 대조: 앞 목록이 없는 옛 재전달 줄은 장을 모른다(모든 장 — 12-01 답 99 뒤에도)
    event = OrderEvent(order_id=1, event_type="DRAWING_SHEET_FACTORY_CHANGED", payload={
        "changes": [{"sheet_id": "s1", "key": "k1", "index": 2, "total": 2, "from": 1, "to": 2},
                    {"sheet_id": None, "key": "up.pdf", "index": 3, "total": 3, "from": 1, "to": 2}]})
    assert _factory_change_item(event)["targets"] == ["sheet:s1", "file:up.pdf"]


def test_board_tag_only_on_requested_and_moved_sheets(app) -> None:
    files = _files("r7", 3, sheet=True)
    order = _order("도가을", files)
    sd = dict(order.structured_data)
    at = _later().strftime("%Y-%m-%d %H:%M:%S")
    sd["drawing_transfer_history"] = [{"action": "REQUEST_REVISION", "at": at, "by_user_name": "이시영",
                                       "target_idents": [f"sheet:{files[1]['sheet_id']}"], "target_drawing_keys": [files[1]["key"]]}]
    order.structured_data = sd
    moved = _order("한여름", _files("fm", 3, sheet=True))
    db_session.add(OrderEvent(order_id=moved.id, event_type="DRAWING_SHEET_FACTORY_CHANGED", created_at=_later(), payload={
        "changes": [{"sheet_id": "fm-s0", "key": "fm/d0.png", "index": 1, "total": 3, "from": 1, "to": 2}], "by_name": "박반장"}))
    db_session.commit()
    pane = _today(_board(_board_user("관리", role="ADMIN"), "cut", keep_mine=True))
    tags = {(c["customer_name"], c["no"]): (c["has_changes"], c["chg_text"]) for c in pane["cards"]}
    assert tags[("도가을", 2)] == (True, REVISION_TAG) and tags[("도가을", 1)] == tags[("도가을", 3)] == (False, "")
    assert tags[("한여름", 1)] == (True, "공장 바뀜") and tags[("한여름", 2)] == tags[("한여름", 3)] == (False, "")


# --------------------------------------------------------------------------- #
# R5 — 띠 막대 = 줄과 같은 판정
# --------------------------------------------------------------------------- #
def test_bar_counts_rows_like_the_row_text() -> None:
    rows = [{"home_view": "prod", "home_stage": "재단 작업 중", "stage_none": ""},  # 담당 있음 = 작업 중
            {"home_view": "prod", "home_stage": "재단 작업 중", "stage_none": "재단 미정"},  # 담당 없음 = 미정(옛 작업 중)
            {"home_view": "prod", "home_stage": "제작 대기"},  # 미정
            {"home_view": "done", "home_stage": "제작 완료"}, {"home_view": "wait", "home_stage": "도면 기다림"}]
    assert [(s["k"], s["w"]) for s in phd._bar_segs(rows)] == [("f", 20.0), ("p", 20.0), ("w", 40.0), ("x", 20.0)]


def _run_order(name: str, day: int) -> Order:
    order = _order(name, _files(f"b{name}", 1, sheet=True), day=day)
    db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return order


def _strip_rows(html: str) -> dict[str, str]:
    strip = html[html.index('<aside class="fph-strip"'):html.index("</aside>")]
    return {m.group(1): m.group(2) for m in re.finditer(r'data-foms-home-daybtn="([^"]+)".*?(<svg.*?</svg>|</a>)', strip, re.S)}


def _bars_seed() -> tuple[str, str]:
    held = _run_order("윤봄", 1)
    _run_order("정하늘", 1)  # 내일 — 재단 작업 중 · 담당 없음
    _run_order("라온", 4)  # D+4 — 담당 없음만
    who = _board_user("김재단", part="cut")
    db_session.add(ProductionPartMark(order_id=held.id, drawing_key=held.structured_data["drawing_current_files"][0]["key"],
                                      part="cut", state="NEED", picked_by_user_id=who.id, picked_by_name="김재단",
                                      picked_at=now_utc_naive(), updated_at=now_utc_naive()))
    db_session.commit()
    today = get_today_kst()
    return (today + datetime.timedelta(days=1)).isoformat(), (today + datetime.timedelta(days=4)).isoformat()


def test_tablet_and_pc_strip_bars_follow_holders(client, cohort) -> None:
    tomorrow, d4 = _bars_seed()
    bars = _strip_rows(open_home(client, worker(None, name="최보기"), tab=None))  # 읽기 전용 = 새 흐름 문 안(막대 띠)
    assert '<rect class="is-p"' in bars[tomorrow] and '<rect class="is-w"' in bars[tomorrow]  # 윤봄 작업 중 · 정하늘 미정
    assert '<rect class="is-w"' in bars[d4] and 'is-p' not in bars[d4]  # 옛 막대: 작업 중(보라) 하나
    login(client, worker(None, name="정관리", role="ADMIN", team="CS"))
    for name, value in PC_COOKIES.items():
        client.set_cookie(name, value, domain="localhost")
    pc = _strip_rows(_get(client, HOME))
    assert pc[tomorrow] == bars[tomorrow] and '<rect class="is-w"' in pc[d4] and "is-p" not in pc[d4]  # PC 띠도 같은 셈
    # 날 조각(띠 없음)은 넓게 읽지 않는다 — 고른 장 줄 이름은 그대로
    pane = _get(client, f"{HOME}?view=day&day={d4}")
    assert "라온" in pane and "fph-strip" not in pane


def test_bar_recount_adds_no_query(client, cohort) -> None:
    from tests.domains.test_production_home_query_count import _count_queries
    _bars_seed()
    login(client, worker(None, name="최보기"))
    set_cookies(client, TABLET)
    assert client.get(HOME).status_code == 200
    _resp, q_small = _count_queries(lambda: client.get(HOME))
    for j in range(6):
        _run_order(f"더{j}", 2 + j)
    _resp, q_big = _count_queries(lambda: client.get(HOME))
    assert q_big == q_small, (q_small, q_big)


# --------------------------------------------------------------------------- #
# R6 — 열 맞춤 · 머리에 공정 이름 한 번
# --------------------------------------------------------------------------- #
def test_step_cells_share_one_width_and_head_names_steps_once(client, cohort) -> None:
    assert "--fph-step-w: calc(48px * var(--foms-fs, 1));" in CSS
    assert ".fph-dr__steps.has-hd .fph-dr__st { flex-shrink: 0; width: var(--fph-step-w); }" in CSS  # 옛: 이름 길이 따라 34 ~ 76
    assert ".fph-pane__sl span { width: var(--fph-step-w);" in CSS
    phone = CSS[CSS.index("@media (max-width: 991.98px) {"):]
    assert ".fph-dr__steps.has-hd, .fph-pane__sl { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }" in phone
    assert ".fph-dr__steps.has-hd { grid-column: 1 / 3; padding-left: 10px; }" in phone  # 140 · 150% 펴기 = 모든 줄(열이 맞게)
    _bars_seed()
    html = open_home(client, worker(None, name="최보기"), tab=None)
    head = re.search(r'<h3 class="fph-pane__g has-sl">(.*?)</h3>', html, re.S)
    assert head and head.group(1) == ('<span class="fph-pane__sl" aria-hidden="true"><span>재단</span>'
                                      '<span>조립</span><span>검수</span></span>만들 것 2')  # 엣지는 보기만 — 칸 셋(2026-12-10)


# --------------------------------------------------------------------------- #
# R4 · D7 — 바뀐 것 · 찾기 · 줄 색이 날짜 줄과 같은 판정
# --------------------------------------------------------------------------- #
def test_changes_and_search_say_none_when_nobody_holds(client, cohort) -> None:
    _bars_seed()
    nobody = db_session.query(Order).filter_by(customer_name="라온").one()
    db_session.add(OrderEvent(order_id=nobody.id, event_type="CONSTRUCTION_DATE_CHANGED", created_at=_later(),
                              payload={"from": "2026-12-01", "to": "2026-12-03"}))
    db_session.commit()
    changes = open_home(client, worker(None, name="최보기"), tab="changes")
    meta = re.search(rf'data-foms-home-inbox="{nobody.id}".*?<div class="fph-al__meta">(.*?)</div>', changes, re.S).group(1)
    assert meta.startswith("재단 미정")  # 옛: "재단 작업 중"
    search = _get(client, f"{HOME}?tab=all")
    stages = dict(re.findall(r'/production/sheet/(\d+)".*?<span class="foms-prod-home__stage"><b>(.*?)</b>', search, re.S))
    assert stages[str(nobody.id)] == "재단 미정"
    held = db_session.query(Order).filter_by(customer_name="윤봄").one()
    assert stages[str(held.id)] == "재단 작업 중"  # 대조: 담당 있는 줄
    date = _get(client, HOME)
    rows = dict((m.group(2), m.group(1)) for m in re.finditer(r'<a class="fph-dr ([^"]*)"\s+href="[^"]*" data-foms-home-dayrow="(\d+)"', date))
    assert rows[str(held.id)].startswith("is-p")
    jung = db_session.query(Order).filter_by(customer_name="정하늘").one()
    assert rows[str(jung.id)].startswith("is-w")  # D7: '재단 미정' 큰 글 = 미정 색(옛 is-p 남색)


# --------------------------------------------------------------------------- #
# '외 1' · R2
# --------------------------------------------------------------------------- #
def test_join_line_names_the_newcomer() -> None:
    rows = [{"user_id": 1, "name": "김재단"}, {"user_id": 2, "name": "오재단"}]
    assert crew_view(rows, 9, "박반장")["join"] == "김재단 · 오재단 · 박반장"  # 옛: "김재단 · 오재단 외 1"
    three = rows + [{"user_id": 3, "name": "최재단"}]
    assert crew_view(three, 9, "박반장")["join"] == "김재단 · 오재단 외 1 · 박반장"
    assert crew_view(rows[:1], 9, "박반장")["join"] == "김재단 · 박반장" and crew_view([], 9, "박반장")["join"] == "박반장"
    assert crew_view(rows, 1, "김재단")["join"] == "김재단 · 오재단"  # 대조: 이미 작업자면 지금 줄 그대로


def test_note_leaves_a_card_that_left_the_board() -> None:
    # 아래 가운데로 가도 6초 숨김은 그대로(12-01 답 97 — 동작 시험은 test_production_note_hides_1201)
    assert "if (last && last.card && !live) { reset(box); said = box.textContent; later(box); return; }" in NEAR_JS  # 누른 때 이미 빠짐(시작 → 내 공정)
    assert "if (!document.contains(last.el) || last.el.offsetParent === null) { unwatch(); box.classList.remove('is-near', 'is-below'); }" in NEAR_JS
    assert "watch.observe(root, { childList: true, subtree: true });" in NEAR_JS and "follow(box);" in NEAR_JS  # 나중에 빠짐(화면 다시 받기)
    tpl = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    assert "foms-production-parts-near.js') }}" in tpl
