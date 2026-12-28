"""도면 카드를 누르면 열리는 옆 창이 옛것과 같은 값 · 같은 SQL 로 그려지는지 견준다."""

from __future__ import annotations

import json
from typing import Any

import pytest

import foms.web.drawing.tablet_sheet as old
from db import db_session
from models import OrderFreelancerLink, PartnerOrg, SystemSetting
from tests.areas.drawing_workbench.board_sides import Screen, changed_order
from tests.areas.drawing_workbench.drawer_world import factory, person, revision
from tests.support.freelancer_designate import designate

import foms.areas.drawing_workbench.routes.tablet_sheet as new  # isort: skip
import foms.areas.drawing_workbench.service.tablet_sheet as rules  # isort: skip

BASE = "/erp/drawing-workbench"
FILES = [{"key": f"orders/1/drawing/{n}.png", "filename": f"{n}.png", "sheet_id": f"s-{n}"} for n in (1, 2)]
PENDING = {"s-1": {"key": "orders/1/drawing_wizard/exports/1.png", "filename": "1.png", "at": "2026-03-09T01:00:00", "sheet_name": "거실"},
           "s-9": {"key": "orders/1/drawing_wizard/exports/옛것", "filename": "9.png"}}
WIZARD = {"v": 1, "sheets": [{"id": "s-1", "name": "거실"}, {"id": "s-2"}, {"id": "s-3"}], "pending": PENDING,
          "versions": [{"v": 1, "sheet_name": "거실", "at": "2026-03-01", "by_name": "홍길동"}, "깨짐", {}]}


@pytest.fixture
def screen(client: Any, monkeypatch: pytest.MonkeyPatch) -> Screen:
    """옆 창의 옛 주소와 새 주소."""
    return Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_tablet_sheet", (old, new))


def _open(screen: Screen, number: int, who: Any) -> dict[str, Any]:
    """템플릿에 넘긴 값. 창이 제대로 열렸는지도 본다."""
    seen = screen.open(f"{BASE}/tablet-sheet/{number}", who)
    assert (seen["status"], seen["template"]) == (200, "drawing/partials/tablet_sheet_body.html")
    return {name: json.loads(value) for name, value in seen["passed"].items()}


# ---- 누가 여는가 -----------------------------------------------------------------------------------------
def test_login_is_needed(screen: Screen) -> None:
    seen = screen.open(f"{BASE}/tablet-sheet/{changed_order()}", None)
    assert seen["status"] in (302, 401) and "template" not in seen


@pytest.mark.parametrize("missing", ["지움", "ERP 아님", "없음"])
def test_no_order(screen: Screen, staff: Any, missing: str) -> None:
    number = {"지움": lambda: changed_order(deleted=True), "ERP 아님": lambda: changed_order(columns={"is_erp_order": False}),
              "없음": lambda: 987654}[missing]()
    passed = _open(screen, number, staff.me)
    assert (passed["sheet_not_found"], passed["order_id"]) == (True, number) and "autofill" not in passed


@pytest.mark.parametrize("held", [True, False])
@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"])
@pytest.mark.parametrize("who", ["me", "other", "admin", "sales", "maker", "viewer"])
def test_who_can_send(screen: Screen, staff: Any, who: str, stage: str, held: bool) -> None:
    staff.viewer = person("이영희", "DRAWING", "VIEWER")
    number = changed_order(5, staff.me if held else None, stage=stage, drawing_status="CONFIRMED", drawing_current_files=FILES,
                           drawing_wizard=WIZARD)
    passed = _open(screen, number, getattr(staff, who))
    late = stage in ("PRODUCTION", "CONSTRUCTION")
    team = who in ("me", "other", "admin")
    can = (held and who in ("me", "admin")) or (stage in ("CONFIRM", "PRODUCTION", "CONSTRUCTION") and team)
    assert passed["can_transfer"] is can
    assert passed["show_transfer_assignee_only_hint"] is (not can and who in ("me", "other", "viewer"))
    assert bool(passed["fix"]) is (can and late)


def test_hint_for_a_team_name_with_spaces(screen: Screen) -> None:
    """팀 이름 앞뒤의 빈칸은 없는 셈 친다. 팀이 없는 사람에게는 보이지 않는다."""
    number = changed_order()
    hints = [_open(screen, number, person("김철수", team, role))["show_transfer_assignee_only_hint"]
             for team, role in ((" DRAWING ", "STAFF"), (None, "STAFF"), ("DRAWING", "ADMIN"))]
    assert hints == [True, False, False]


def test_freelancer(screen: Screen) -> None:
    """프리랜서가 이어진 주문과 남의 주문을 열었을 때."""
    who = person("김철수", "SALES")
    designate(who.id, "김철수")
    mine, other = changed_order(), changed_order()
    db_session.add(OrderFreelancerLink(order_id=mine, user_id=who.id, relation="CREATOR"))
    db_session.commit()
    assert screen.open(f"{BASE}/tablet-sheet/{mine}", who)["status"] == 200
    assert "template" not in screen.open(f"{BASE}/tablet-sheet/{other}", who)


# ---- 무엇이 보이는가 -------------------------------------------------------------------------------------
def test_full_sheet(screen: Screen, staff: Any) -> None:
    number = changed_order(5, staff.me, drawing_wizard=WIZARD, drawing_current_files=FILES,
                           parties={"customer": {"name": "CLAUDE-TEST-손님"}, "manager": {"name": "이영희"}},
                           schedule={"construction": {"date": "2026-03-15, 2026-04-02"}},
                           items=[{"product_name": "붙박이장", "spec_width": "3000"}])
    passed = _open(screen, number, staff.me)
    assert (passed["sheet_not_found"], passed["order_id"], passed["customer_name"]) == (False, number, "CLAUDE-TEST-손님")
    assert (passed["construction_md"], passed["sheet_count"], passed["has_pending"]) == ("3/15, 4/2", 3, True)
    assert [list(entry.items()) for entry in passed["sheet_strip"]] == [
        [("sheet_name", "거실"), ("thumb_url", passed["sheet_strip"][0]["thumb_url"]),
         ("view_url", "/api/files/view/orders/1/drawing_wizard/exports/1.png"), ("at", "2026-03-09T01:00:00")],
        [("sheet_name", "s-9"), ("thumb_url", "/api/files/view/orders/1/drawing_wizard/exports/옛것"),
         ("view_url", "/api/files/view/orders/1/drawing_wizard/exports/옛것"), ("at", "")]]
    assert passed["sheet_strip"][0]["thumb_url"] != passed["sheet_strip"][0]["view_url"]
    assert [event["kind"] for event in passed["timeline"]] == ["autosave", "autosave", "snapshot", "snapshot"]
    assert passed["autofill"]["construction_date"] != "-" and passed["autofill"]["spec_w300"] != "-"
    assert passed["transfer_replaced_count"] == 1
    assert (passed["wizard_url"], passed["detail_url"]) == (f"{BASE}/{number}/wizard", f"{BASE}/{number}?tab=timeline")


@pytest.mark.parametrize("due_in", [-1, 0, 3, None])
def test_due_dates(screen: Screen, staff: Any, due_in: int | None) -> None:
    shown = {-1: "3/9", 0: "3/10", 3: "3/13", None: ""}[due_in]
    assert _open(screen, changed_order(due_in), staff.me)["construction_md"] == shown


@pytest.mark.parametrize("pieces", [
    {}, {"drawing_wizard": "깨짐"}, {"drawing_wizard": {"sheets": "깨짐", "versions": 3, "pending": ["깨짐"]}},
    {"drawing_wizard": {"pending": {"s-1": "깨짐", "s-2": {"key": " "}}}}, {"drawing_wizard": {"pending": PENDING}},
    {"parties": None}, {"parties": {"customer": {"name": ""}}}, {"drawing_current_files": "깨짐"},
])
def test_broken_or_empty_documents(screen: Screen, staff: Any, pieces: dict[str, Any]) -> None:
    passed = _open(screen, changed_order(None, staff.me, **pieces), staff.me)
    kept = pieces.get("drawing_wizard") == {"pending": PENDING}
    assert (passed["sheet_count"], len(passed["sheet_strip"]), passed["has_pending"]) == ((2, 2, True) if kept else (0, 0, False))
    assert passed["customer_name"] == "-" and passed["autofill"]["spec_w300"] == "-"


@pytest.mark.parametrize("saved", [None, []])
def test_no_document(screen: Screen, staff: Any, saved: Any) -> None:
    passed = _open(screen, changed_order(None, columns={"structured_data": saved}), staff.me)
    assert passed["customer_name"] == "-"


@pytest.mark.parametrize(("status", "files", "ask", "blocked"), [
    ("RETURNED", FILES[:1], False, False), ("RETURNED", FILES, False, True), ("RETURNED", FILES[:1], True, True),
    ("TRANSFERRED", FILES, True, False), ("IN_PROGRESS", [], False, False),
])
def test_block_reason(screen: Screen, staff: Any, status: str, files: list[Any], ask: bool, blocked: bool) -> None:
    history = [revision(staff.sales, 10)] if ask else []
    number = changed_order(5, staff.me, drawing_status=status, drawing_current_files=files, drawing_transfer_history=history,
                           drawing_wizard=WIZARD)
    passed = _open(screen, number, staff.me)
    assert bool(passed["transfer_block_reason"]) is blocked and passed["fix"] is None


@pytest.mark.parametrize("asked", [True, False])
def test_fix_after_production(screen: Screen, staff: Any, asked: bool) -> None:
    """생산으로 넘어간 주문은 공장 요청을 처리해야 보낼 수 있고, 바뀔 도면을 미리 적는다."""
    fix = {"requests": [factory("r1", staff.maker, 10, targets=["sheet:s-1"])]} if asked else {}
    number = changed_order(5, None, stage="PRODUCTION", drawing_status="CONFIRMED", drawing_current_files=FILES,
                           drawing_wizard=WIZARD, drawing_fix=fix)
    passed = _open(screen, number, staff.other)
    assert passed["fix"]["sheet_ids"] == ["s-1", "s-9"]
    assert passed["transfer_block_reason"] == passed["fix"]["reason"] and bool(passed["fix"]["reason"]) is asked


def test_logos(screen: Screen, staff: Any) -> None:
    """로고 칸은 협력사 주문이면 협력사라고, 등록한 발주사면 그 이름으로 적는다."""
    partner = PartnerOrg(name="지어낸 협력사")
    db_session.add_all([partner, SystemSetting(setting_key="orderer_logos", version=1, description="지어낸 설명", setting_value={
        "items": [{"id": "a1", "name": "지어낸발주사", "storage_key": "logos/a1.png"}]})])
    db_session.commit()
    made = [changed_order(columns={"partner_org_id": partner.id}), changed_order(parties={"orderer": {"name": "지어낸발주사"}}),
            changed_order()]
    assert [_open(screen, number, staff.me)["autofill"]["logo"] for number in made] == ["-", "지어낸발주사", "HAUD"]


# ---- 작은 규칙 -------------------------------------------------------------------------------------------
def _same_rule(name: str, *given: Any) -> Any:
    was, now = (getattr(code, name)(*given) for code in (old, rules))
    assert was == now
    return now


@pytest.mark.parametrize(("logo", "shown"), [
    ("", "-"), ("none", "-"), ("partner", "협력사"), ("haud", "HAUD"),
    (rules.LOGO_KEY_PREFIX + "a2", "둘째 발주사"), (rules.LOGO_KEY_PREFIX + "a3", "-"), (rules.LOGO_KEY_PREFIX + "없음", "-"),
])
def test_logo_name(monkeypatch: pytest.MonkeyPatch, logo: str, shown: str) -> None:
    """등록한 발주사는 이름으로 적는다. 지운 발주사나 이름 없는 발주사는 줄표만 보인다."""
    saved = [{"id": "a1", "name": "첫째 발주사"}, {"id": "a2", "name": "둘째 발주사"}, {"id": "a3", "name": ""}]
    for code in (old, rules):
        monkeypatch.setattr(code, "load_logo_entries", lambda db: saved)
    assert _same_rule("_logo_label", logo, None) == shown


@pytest.mark.parametrize(("dates", "shown"), [
    (None, ""), ("", ""), ("2026-03-05", "3/5"), ("깨짐, 2026-03-05 ,2026-x-1,2026-4-2-3,2026-12-31", "3/5, 12/31")])
def test_month_and_day(dates: str | None, shown: str) -> None:
    assert _same_rule("_to_month_day", dates) == shown


@pytest.mark.parametrize(("sd", "blocked"), [
    ({}, False), ({"drawing": None, "drawing_status": None}, False), ({"drawing_status": "returned", "drawing_current_files": FILES}, True),
    ({"drawing": {"status": "RETURNED"}, "drawing_status": "CONFIRMED", "drawing_current_files": FILES}, True),
    ({"drawing": {"status": "CONFIRMED"}, "drawing_status": "RETURNED", "drawing_current_files": FILES}, False),
    ({"drawing_status": "RETURNED"}, False), ({"drawing_status": "RETURNED", "drawing_current_files": "깨진 글"}, False),
    ({"drawing_status": "RETURNED", "drawing_current_files": [*FILES, {}]}, True), ({"drawing_current_files": FILES}, False),
])
def test_why_sending_is_blocked(sd: dict[str, Any], blocked: bool) -> None:
    text = "작업실에서 반영 체크/교체할 도면을 고른 뒤 전달하세요."
    assert _same_rule("_sheet_transfer_block_reason", sd) == (text if blocked else "")


@pytest.mark.parametrize(("files", "wizard", "count"), [
    (FILES, WIZARD, 1), (FILES, None, 0), (FILES, "깨짐", 0), (FILES, {"pending": "깨짐"}, 0), (3, WIZARD, 0), ("깨짐", WIZARD, 0), ([], WIZARD, 0),
    (FILES, {"pending": {"s-1": None, "s-2": {"key": ""}}}, 0), (FILES, {"pending": {"s-1": {"key": "가"}, "s-2": {"key": "나"}}}, 2),
])
def test_how_many_are_replaced(files: Any, wizard: Any, count: int) -> None:
    assert _same_rule("_sheet_transfer_replaced_count", {"drawing_current_files": files, "drawing_wizard": wizard}) == count


def test_history_lines() -> None:
    waiting = [{"sheet_name": "거실", "at": "2026-03-09"}, {"sheet_name": "", "at": None}]
    versions = [{"v": 1, "sheet_name": "거실", "at": "2026-03-01", "by_name": "홍길동"}, None, {"v": 0}]
    lines = _same_rule("_build_version_timeline", waiting, versions)
    assert [tuple(line.values()) for line in lines] == [
        ("autosave", "자동 저장 (미전달)", "거실", "2026-03-09", ""), ("autosave", "자동 저장 (미전달)", "도면", "", ""),
        ("snapshot", "전달 스냅샷 v?", "도면", "", ""), ("snapshot", "전달 스냅샷 v1", "거실", "2026-03-01", "홍길동")]
    assert _same_rule("_build_version_timeline", [], "깨짐") == _same_rule("_build_version_timeline", [], 3) == []


@pytest.mark.parametrize("files", [[], FILES[:1], FILES, [{"key": "가", "filename": "가.png"}, {"key": "나", "filename": "나.png"}]])
@pytest.mark.parametrize("pending", [{}, {"s-1": PENDING["s-1"]}, PENDING])
@pytest.mark.parametrize(("status", "ask"), [("RETURNED", True), ("RETURNED", False), ("TRANSFERRED", True), ("CONFIRMED", False), ("", False)])
def test_what_will_change_after_production(screen: Screen, staff: Any, status: str, ask: bool, pending: Any, files: Any) -> None:
    """보내기 전에 적어 보이는 바뀐 도면 · 막는 까닭 · 보내는 방식."""
    number = changed_order(5, staff.me, stage="PRODUCTION", drawing_status=status, drawing_current_files=files,
                           drawing_transfer_history=[revision(staff.sales, 10)] if ask else [],
                           drawing_wizard={**WIZARD, "pending": pending})
    fix = _open(screen, number, staff.me)["fix"]
    assert fix["sheet_ids"] == list(pending)
    if status == "RETURNED" and ask:
        assert fix["reason"]


@pytest.mark.parametrize("files", [None, FILES])
@pytest.mark.parametrize("asked", ["plan_transfer_files", "replace_same_sheet_files", "materialize_transfer_attachments"])
def test_what_is_asked_of_other_rules(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, asked: str, files: Any) -> None:
    """바뀔 도면을 셈하는 다른 함수에 넘기는 값까지 같다. 답에는 안 드러나는 값(파일 이름 · 서명)도 여기서 본다."""
    given: dict[Any, list[str]] = {old: [], rules: []}
    for code in (old, rules):
        real = getattr(code, asked)

        def spy(*args: Any, _code: Any = code, _real: Any = real, **more: Any) -> Any:
            given[_code].append(json.dumps([args, more], ensure_ascii=False, sort_keys=True))
            return _real(*args, **more)

        monkeypatch.setattr(code, asked, spy)
    pending = {"s-1": {**PENDING["s-1"], "sig": "v1:0123abcd"}, "s-9": PENDING["s-9"]}
    number = changed_order(5, staff.me, stage="PRODUCTION", drawing_current_files=files, drawing_wizard={**WIZARD, "pending": pending})
    _open(screen, number, staff.me)
    # 옛것은 처음 한 번 더 부른다.
    assert given[old] == given[rules] * 2 and len(given[rules]) == (0 if files is None and asked.startswith("replace") else 1)


def test_picture_strip_without_names() -> None:
    """시트 이름이나 때가 비면 정해 둔 글로 채운다."""
    strip = rules.sheet_strip_of([{"key": "가"}, {"key": "나", "sheet_name": "", "at": None}])
    assert [(row["sheet_name"], row["at"], row["thumb_url"]) for row in strip] == [
        ("도면", "", "/api/files/view/가"), ("도면", "", "/api/files/view/나")]


@pytest.mark.parametrize("logo", [None, ""])
def test_no_logo(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, logo: str | None) -> None:
    for code in (old, rules):
        monkeypatch.setattr(code, "build_wizard_defaults", lambda *asked: {"logo": logo})
    passed = _open(screen, changed_order(), staff.me)
    assert passed["autofill"] == {"construction_date": "-", "spec_w300": "-", "logo": "-"}
