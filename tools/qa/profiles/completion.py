"""완료 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 완료의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, fill, key, narrow, pick

PAGE = "/erp/completion"
API = "/api/orders/completion"
READ_LIST = Path(__file__).resolve().parents[1] / "urls" / "completion_read.txt"
#: 사진 올리기와 AS 접수는 준비물의 사진이 '이번 주'에 드는 날로 돌아가야 해 볼 수 있다.
WEEK_BEFORE = "2026-12-09T14:00:00+09:00"
QUEUE, DETAIL, AS_BOX = "[data-cmp-queue]", "[data-cmp-detail]", "[data-cmp-asbox]"
DAY_WITH_VISITS = click('[data-cmp-desk-day="2026-12-11"]')
UNDONE_VISIT = click(f"{QUEUE} .is-visit.wd-undone")
OPEN_PHOTO = click(f"{DETAIL} [data-cmp-view]:not(:disabled)")
OPEN_VISIT = click(f"{DETAIL} [data-cmp-vview]")
CLOSE_VIEWER = click("[data-viewer-close]")
ESCAPE = key("Escape")
SEARCH, WORKER, MANAGER = "[data-cmp-search]", "[data-cmp-worker]", "[data-cmp-manager]"
INITIALS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"


def _orders(get: Get, query: str = "") -> list[dict[str, Any]]:
    return json.loads(get(API + query)[1])["orders"]


def _people(node: Any, kind: str, field: str = "") -> set[str]:
    """답 안에서 이름에 `kind`(worker · manager)가 든 칸의 사람 이름."""
    if isinstance(node, dict):
        return set().union(*(_people(value, kind, name) for name, value in node.items()))
    if isinstance(node, list):
        return set().union(*(_people(value, kind, field) for value in node))
    return {node.strip()} if isinstance(node, str) and node.strip() and kind in field and len(node) < 12 else set()


def _words(order: dict[str, Any]) -> list[str]:
    """그 주문을 찾을 말: 이름 · 앞 두 글자 · 초성 · 전화 끝자리 · 주소 앞머리 · 번호."""
    name = str(order.get("customer_name") or "")
    initials = "".join(INITIALS[(ord(c) - ord("가")) // 588] if "가" <= c <= "힣" else c for c in name)
    phone = re.sub(r"\D", "", str(order.get("phone") or order.get("customer_phone") or ""))
    return [name, name[:2], initials[:3], phone[-4:], str(order.get("address") or "")[:6].strip(), str(order["id"])]


def stage_addresses(get: Get) -> list[str]:
    """기간마다 · 주문마다 · 찾는 말마다 · 사람마다."""
    quote, answer = urllib.parse.quote, json.loads(get(API)[1])
    orders = answer["orders"][:14]
    periods = sorted(set(re.findall(r"period=([a-z_0-9-]+)", READ_LIST.read_text(encoding="utf-8"))))
    words = [word for order in orders for word in _words(order)]
    out = [PAGE, API, *(f"{API}?period={period}" for period in periods)]
    out += [f"{API}?focus_order={order['id']}" for order in orders]
    out += [f"{API}?q={quote(word)}" for word in words if word]
    for kind in ("worker", "manager"):
        names = sorted(_people(answer, kind))
        out += [f"{API}?{kind}={quote(name)}" for name in names[:8]]
        out += [f"{API}?period={period}&{kind}={quote(name)}" for period in periods[:4] for name in names[:2]]
    out += [f"{API}?mine=1", f"{PAGE}?mine=1", *(f"{PAGE}?q={quote(word)}" for word in words[:1])]
    return list(dict.fromkeys(out))


def _photographed(get: Get, query: str, mark: str, field: str) -> str:
    """사진이 있는 첫 집의 `field` 값. 없으면 빈 글."""
    return next((str(order[field])[:10] for order in _orders(get, query) if order.get(mark) and order.get(field)), "")


def _phone_steps(get: Get) -> list[Step]:
    """날짜를 옮겨 가며 사진을 열고, 기사와 담당을 바꾼다."""
    steps = [click('[data-cmp-day="all"]'), click("[data-cmp-day]", 2)]
    for query in ("", "?period=older"):
        day = _photographed(get, query, "construction_photos", "construction_date")
        if day:
            steps += [fill("[data-cmp-day-pick]", day), click(".foms-cmp-row:has(.foms-cmp-chip:not(.is-alert))"),
                      click('[data-viewer-step="1"]'), CLOSE_VIEWER]
    return [*steps, click('[data-cmp-day="all"]'), pick(WORKER, 1), pick(WORKER, 0), pick(MANAGER, 1), pick(MANAGER, 0)]


def _desk_steps(get: Get) -> list[Step]:
    """AS 칸을 거르고, 날짜를 옮기고, 사진이 있는 최근 집 · 지난 집 · AS 집을 찾아 연다."""
    recent, older, visit = (_photographed(get, query, mark, "customer_name") for query, mark in (
        ("", "construction_photos"), ("?period=older", "construction_photos"), ("", "as_photo_count")))
    see = [click(f"{QUEUE} [data-cmp-pick]"), click(f"{DETAIL} [data-cmp-view]"), key("ArrowRight"), ESCAPE]
    as_row = click(f"{AS_BOX} [data-cmp-pick]")
    return [
        click('[data-cmp-asfilter="all"]'), as_row, click(as_row.target, 3), click(f"{DETAIL} [data-cmp-as]"), ESCAPE,
        click("[data-sheet-cancel]"), click("[data-cmp-asmore]"), click('[data-cmp-asfilter="remake"]'), as_row,
        click('[data-cmp-asfilter="set"]'), click('[data-cmp-desk-day="all"]'), click("[data-cmp-desk-day]", 1),
        click("[data-cmp-desk-day]", 4), click('[data-cmp-desk-day="all"]'),
        fill(SEARCH, recent), *see, fill(SEARCH, older), *see, fill(SEARCH, visit), as_row, OPEN_VISIT, ESCAPE, fill(SEARCH, ""),
        pick(WORKER, 1), pick(MANAGER, 1), pick(WORKER, 0), pick(MANAGER, 0)]


def stage_steps(get: Get, size: str) -> list[Step]:
    """그 크기의 화면에서 차례로 누를 것."""
    return _phone_steps(get) if size == "phone" else _desk_steps(get)


PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-completion",
    windows=".foms-cmp-viewer, .foms-cmp-sheet, .modal.show, dialog[open]",
    fixture="completion",
    tests="completion.txt",
    away="/erp/construction/dashboard",
    api=(
        ApiRun("read", "completion_read.txt", NEW_YEAR),
        ApiRun("read-pg", "completion_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "completion_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "completion_write.txt"),
        ApiRun("write-pg", "completion_write.txt", pg=True)),
    screens=(
        ScreenRun("desk", "completion_screens_pc.txt", ("pc", "tablet")),
        ScreenRun("hand", "completion_screens_phone.txt", ("phone",))),
    behave=(
        BehaveRun("pc", "completion", ("pc_search", "pc_dates", "pc_as", "pc_queue", "people_picks", "pc_viewer", "pc_visit_viewer",
                                       "money", "many", "alerts", "pc_as_sheet")),
        BehaveRun("shell", "completion", ("pc_shell", "phone_shell", "broken", "nasty")),
        BehaveRun("phone", "completion", ("phone_boss", "phone_viewer", "phone_tabs", "phone_boss_photos", "field_upload")),
        BehaveRun("photo", "completion", ("phone_as_sheet", "phone_photos", "phone_week_photos", "phone_viewer", "phone_boss_photos",
                                          "field_upload", "phone_tabs", "pc_viewer"), WEEK_BEFORE)),
    shots=(
        FIRST,
        Shot("day", "12월 11일", (DAY_WITH_VISITS,)),
        Shot("home", "집 하나를 고름", (UNDONE_VISIT,)),
        Shot("photo", "사진이 있는 집", (click(f"{QUEUE} [data-cmp-pick]"),)),
        Shot("viewer", "사진 크게 보기", (OPEN_PHOTO,)),
        Shot("as", "AS 접수 창", (ESCAPE, click(f"{DETAIL} [data-cmp-as]")))),
    phone_shots=(
        FIRST,
        Shot("week", "이번 주", (click("[data-tab=week]"),), optional=True),
        Shot("month", "한 달", (click("[data-tab=month]"),), optional=True)),
    presses=(
        DAY_WITH_VISITS, UNDONE_VISIT, OPEN_VISIT, key("ArrowRight"), ESCAPE, OPEN_VISIT, CLOSE_VIEWER,
        click(f"{QUEUE} [data-cmp-pick]", 1), OPEN_PHOTO, ESCAPE, click(f"{DETAIL} [data-cmp-as]"), ESCAPE,
        click('[data-cmp-asfilter="all"]'), narrow(-240), narrow(240)),
    phone_presses=(
        click("[data-tab=week]"), click("[data-cmp-view]:not(:disabled), [data-cmp-vview]:not(:disabled)"), ESCAPE),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
