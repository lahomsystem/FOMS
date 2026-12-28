"""협력사 화면의 새 주문에서 하는 일들: 칸 채우기 · 주소 창 · 품목 · 제품과 옵션 고르기 · 사진 · 저장. 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py partner_portal_new --data partner_work …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json
from base64 import b64decode

from tools.qa.behave.partner_portal import LOOK, REFUSALS
from tools.qa.behave.partner_steps import named, settle, steady_random, visit, write
from tools.qa.behave.tab import Run, Tab

__all__ = ["LOOK", "RUNS"]

PAGE = "/partner/orders/new"
SAVE = "#ppNewOrder button[type=submit]"
ITEMS = "[data-pp-items]"
PANEL = ".wd-madd-panel"
SAVE_API = "**/api/partner/orders"
PUSH_API = "**/channel-push*"
PLACES = [{"road_address_name": "시험로 1", "building_name": "시험아파트", "region_3depth_name": "시험동"}, {"address_name": "시험동 2", "region_3depth_name": "시험동"}]
#: 가로세로 한 점짜리 그림.
DOT = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def attach(tab: Tab, target: str, name: str, *files: str) -> None:
    """파일 칸에 이름만 다른 작은 그림들을 넣는다. 칸이 없으면 못 넣었다고 적힌다."""
    box = tab.page.locator(target)
    if not box.count():
        tab.note("못 넣음", target)
        return
    box.first.set_input_files([{"name": file, "mimeType": "image/png", "buffer": DOT} for file in files])
    tab.snap(name, 1200)


def basics(tab: Tab, measured: str = "Yes") -> None:
    """저장에 꼭 있어야 하는 칸을 채운다."""
    for name, value in (("customer_name", "시험손님"), ("customer_phone", "01012345678"), ("address", "시험로 1")):
        write(tab, f"[name={name}]", value)
    tab.click(f"label[for=ppMeasured{measured}]", name="실측했는지")
    write(tab, "[name=measured_on]", "2026-12-20")
    tab.key("Escape", "달력 닫기")
    write(tab, f"{ITEMS} [data-k=product_name]", "슬라이딩")
    write(tab, f"{ITEMS} [data-s=spec_width]", "3700*620*2290")


def pick_option(tab: Tab) -> None:
    """옵션 창에서 둘째 묶음의 첫 옵션을 넣는다."""
    tab.click(":is(.pp-optempty, .pp-optmore)", name="옵션 창 열기", ms=700)
    if not tab.visible(f"{PANEL} .wd-madd-group.is-open:nth-child(2)").count():
        tab.click(f"{PANEL} .wd-madd-group:nth-child(2) .wd-madd-group__head", name="둘째 묶음 펴기", ms=700)
    tab.click(f"{PANEL} .wd-madd-group:nth-child(2) .wd-madd-opt", name="옵션 고르기")
    tab.click(f"{PANEL} .wd-madd-btn--primary", name="고른 것 넣기", ms=700)


def fields(tab: Tab) -> None:
    """연락처 꼴 맞추기, 시간 고르기, 달력."""
    visit(tab, PAGE, "새 주문")
    for number in ("0212345678", "01012345678", "123", "010-1234-5678 부재중"):
        write(tab, "[name=customer_phone]", number)
        tab.key("Tab", f"연락처 {number}")
    tab.click("[data-pp-phone-manual]", name="직접 적기")
    write(tab, "[name=customer_phone]", "01012345678 문자만")
    tab.key("Tab", "직접 적은 연락처")
    tab.click("label[for=ppMeasuredNo]", name="아직 실측 전")
    tab.click("label[for=ppMeasuredYes]", name="실측함")
    for nth, box in enumerate(("measured_time", "requested_construction_time")):
        chooser = f"[data-pp-time-select] >> nth={nth}"
        for hour in ("오전", "종일", "__direct__"):
            tab.page.locator("[data-pp-time-select]").nth(nth).select_option(hour)
            tab.snap(f"시간 {hour}")
        write(tab, f"[name={box}]", "10:30")
        tab.pick(chooser, "오후")
        tab.click("[data-pp-date-open]", nth, name="달력 열기", ms=900)
        tab.click(".flatpickr-calendar.open .flatpickr-next-month", name="다음 달", ms=900)
        tab.click(".flatpickr-calendar.open .flatpickr-prev-month", name="지난달", ms=900)
        tab.click(".flatpickr-calendar.open .flatpickr-day:not(.prevMonthDay):not(.nextMonthDay)", 9, name="날 고르기", ms=900)


def address(tab: Tab) -> None:
    """주소 창: 찾기가 안 될 때, 고르기, 상세 주소만 넣기."""
    visit(tab, PAGE, "새 주문")
    opener, box, answer = "[data-pp-sheet-open=ppAddressModal]", "#ppAddressModal", "**/address/search*"
    tab.click(opener, name="주소 창")
    tab.click(f"{box} [data-pp-address-search]", name="빈 채로 찾기")
    found = json.dumps({"success": True, "results": PLACES}, ensure_ascii=False)
    for how, status, body in (*REFUSALS, ("없음", 200, '{"success": true, "results": []}'), ("둘", 200, found)):
        tab.answer(answer, status, body)
        write(tab, f"{box} [data-pp-address-query]", f"시험로 {how}")
        tab.click(f"{box} [data-pp-address-search]", name=f"찾기 — {how}", ms=800)
        tab.real_answer(answer)
    tab.click(f"{box} .list-group-item", 1, name="둘째 고르기")
    tab.click(f"{box} .list-group-item", name="첫째 고르기")
    write(tab, "#ppAddressDetail", " 101동 202호 ")
    tab.click(f"{box} [data-pp-address-apply]", name="넣기")
    for name, act in (("글쇠로 닫기", lambda: tab.key("Escape")), ("단추로 닫기", lambda: tab.click(f"{box} [data-pp-sheet-close]"))):
        tab.click(opener, name=f"다시 열기 — {name}")
        act()


def items(tab: Tab) -> None:
    """품목과 규격 줄을 더하고 뺀다. PC 에서는 왼쪽 줄 목록으로 오간다."""
    visit(tab, PAGE, "새 주문")
    for size in ("3700 x 620 x 2290", "5700(2402+1864+1434)", "가로 3000"):
        write(tab, f"{ITEMS} [data-s=spec_width]", size)
        tab.key("Tab", f"규격 {size}")
    tab.click("[data-pp-add-spec]", name="규격 줄 더하기")
    tab.click("[data-pp-remove-spec]", name="규격 줄 빼기")
    for key in ("product_name", "internal", "color", "handle", "misc", "extra_input"):
        write(tab, f"{ITEMS} [data-k={key}]", f"글 {key}")
    for name in ("둘째", "셋째"):
        tab.click("[data-pp-add-item]", name=f"{name} 품목")
    if tab.visible("[data-pp-rail-list]").count():
        rail(tab)
    tab.click("[data-pp-remove-item]", name="품목 빼기")
    tab.click("[data-pp-remove-item]", name="품목 또 빼기")


def rail(tab: Tab) -> None:
    """왼쪽 줄 목록: 고르기 · 앞뒤 · 글쇠 · 찾기 · 요약."""
    for nth in range(3):
        tab.click("[data-pp-rail-list] .rail-item", nth, name=f"줄 {nth + 1}")
    for target in ("prev", "next"):
        tab.click(f"[data-pp-rail-{target}]", name=f"줄 {target}")
    for key in ("Control+ArrowUp", "Control+ArrowDown"):
        tab.key(key)
    for word in ("글", "없음없음", ""):
        write(tab, "[data-pp-rail-search]", word)
        tab.snap(f"줄 찾기 {word or '지움'}")
    tab.click("[data-pp-rail-summary]", name="요약 펴기")
    tab.click("[data-pp-rail-summary]", name="요약 접기")


def products(tab: Tab) -> None:
    """제품 창: 하나씩 들어가기 · 되돌아가기 · 찾기 · 직접 적기."""
    visit(tab, PAGE, "새 주문")
    opener = "[data-pp-product-pick]"
    tab.click(opener, name="제품 창", ms=900)
    tab.click(".ppp-item", name="첫 칸", ms=700)
    if tab.visible(".ppp__back").count():
        tab.click(".ppp__back", name="되돌아가기", ms=700)
    if tab.visible(".ppp__close").count():
        tab.click(".ppp__close", name="닫기", ms=700)
    tab.click(opener, name="제품 창 다시", ms=900)
    write(tab, ".ppp__search", "슬라이")
    tab.snap("제품 찾기", 700)
    tab.click(".ppp-item", name="찾은 것 고르기", ms=700)
    if tab.visible(".ppp__close").count():
        tab.click(".ppp__close", name="닫기", ms=700)
    tab.click(opener, name="제품 창 또", ms=900)
    write(tab, ".ppp__search", "없는것")
    tab.snap("없는 제품 찾기", 700)
    tab.key("Escape", "글쇠로 닫기")


def options(tab: Tab) -> None:
    """옵션 없이 저장하면 막힌다. 고르고, 수와 자리를 적고, 지우고, '없음'을 누른다."""
    visit(tab, PAGE, "새 주문")
    basics(tab)
    tab.click(SAVE, name="옵션 없이 저장", ms=1000)
    pick_option(tab)
    for sign in ("+", "−"):
        if tab.visible(named(".pp-optline__qty", sign)).count():
            tab.click(named(".pp-optline__qty", sign), name=f"수 {sign}")
    if tab.visible(".pp-optline__memo").count():
        write(tab, ".pp-optline__memo", "왼쪽")
    tab.click(".pp-optline__del", name="옵션 지우기")
    tab.click(".pp-optempty", name="옵션 창 다시 열기", ms=700)
    group = f'{PANEL} .wd-madd-group:has(.wd-madd-opt:has-text("옵션 없음"))'
    if not tab.visible(f"{group}.is-open").count():
        tab.click(f"{group} .wd-madd-group__head", name="그 묶음 펴기", ms=700)
    tab.click(f'{group} .wd-madd-opt:has-text("옵션 없음")', name="옵션 없음 고르기")
    tab.click(f"{PANEL} .wd-madd-btn--primary", name="옵션 없음 넣기", ms=700)


def photos(tab: Tab) -> None:
    """사진 세 칸에 넣고, 품목에 잇고, 빼고, 저장하며 함께 올린다."""
    steady_random(tab)
    visit(tab, PAGE, "새 주문")
    basics(tab)
    pick_option(tab)
    for zone, *files in (("item", "a.png", "b.png"), ("common", "c.png", "d.png"), ("draft", "plan.png")):
        attach(tab, f"[data-pp-photo-zone={zone}] [data-pp-photo-input]", f"사진 {zone}", *files)
    tab.pick("[data-pp-photo-zone=common] [data-pp-photo-link]", 1, name="품목에 잇기")
    tab.click("[data-pp-photo-zone=item] [data-pp-photo-unlink]", name="공통으로 돌리기")
    tab.click("[data-pp-photo-zone=common] [data-pp-photo-remove]", name="사진 빼기")
    tab.click(SAVE, name="사진과 함께 저장", ms=4000)
    settle(tab)
    tab.snap("저장한 뒤", 900)


def saves(tab: Tab) -> None:
    """빈 칸으로 저장, 서버가 못 받을 때, 저장은 됐는데 알림이 못 갈 때."""
    steady_random(tab)
    visit(tab, PAGE, "새 주문")
    tab.click(SAVE, name="빈 채로 저장", ms=900)
    basics(tab)
    pick_option(tab)
    write(tab, "[name=memo]", "메모 글")
    for how, status, body in REFUSALS:
        tab.answer(SAVE_API, status, body)
        tab.click(SAVE, name=f"저장 — {how}", ms=1200)
        tab.real_answer(SAVE_API)
    tab.answer(PUSH_API, 400, '{"success": false, "error": "못 보냄", "data": {"missing": ["치수", "사진"]}}')
    tab.click(SAVE, name="저장, 알림은 못 감", ms=3000)
    tab.real_answer(PUSH_API)
    visit(tab, PAGE, "또 새 주문")
    basics(tab, "No")
    pick_option(tab)
    tab.click(SAVE, name="실측 전 주문 저장", ms=3500)
    settle(tab)
    tab.snap("저장한 뒤", 900)


RUNS = [
    Run("a2", "pc", fields), Run("a2", "pc", address), Run("a2", "pc", items), Run("a2", "phone", items), Run("a2", "pc", products),
    Run("a2", "phone", products), Run("a2", "pc", options), Run("a2", "pc", photos), Run("a2", "pc", saves), Run("a2", "phone", saves),
]
