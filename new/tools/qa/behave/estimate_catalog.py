"""제품 설정 화면을 눌러 보는 묶음. 옛 화면을 지울 때 함께 지운다.

`tools/qa/fixtures/estimate.py` 자료와 함께 쓴다. 저장하거나 지우면 화면이 스스로 새로 열리므로 다 열릴 때까지 기다렸다가 적는다.
"""
from __future__ import annotations

from tools.qa.area_profiles import profile_of
from tools.qa.behave.estimate import ready, refuse_next
from tools.qa.behave.partner_steps import QUIET, settle, write
from tools.qa.behave.tab import Look, Run, Tab

PAGE = "/wdcalculator/product-settings"
LOOK = Look(PAGE, profile_of("estimate_catalog").screen(), quiet=QUIET, rest=600)

SAVED_MS = 3000
OPTION_FORM, NOTE_FORM = "#additionalOptionForm", "#notesCategoryForm"
PHONE_SHEET = ".wdps-sheet:not([hidden])"
#: 상담 AI 가 계산기에 없다고 알린 가구. 상담 자료 없이 이 칸을 보려고 답만 정해 준다.
MISSING = """{"success": true, "data": {"items": [
    {"name": "<b>없는</b> 가구", "count": 3, "last_date": "2026-12-15", "in_calculator": false},
    {"name": "신발장", "count": 1, "last_date": null, "in_calculator": true}]}}"""


def start(tab: Tab) -> None:
    ready(tab)
    tab.page.goto(tab.base + PAGE, wait_until="load")
    settle(tab)
    tab.snap("처음", 1300)


def send(tab: Tab, target: str, name: str) -> None:
    """누르면 저장하거나 지운 뒤 화면을 새로 여는 단추."""
    if tab.press(target, ms=SAVED_MS):
        settle(tab)
        tab.snap(name)


def fields(tab: Tab, **values: str) -> None:
    for name, text in values.items():
        write(tab, f"#{name}", text)


def products(tab: Tab) -> None:
    """제품을 더하고 고치고 지운다. 방식을 바꾸면 나오는 칸도 본다."""
    start(tab)
    for kind in ("1m", "30cm"):
        tab.pick("#pricingType", kind, f"{kind} 방식")
    fields(tab, productName="새 <b>제품</b>", productCategory="붙박이장", price30cm="90000", price1cm="3000", couponValue="5")
    tab.snap("칸 채우기")
    tab.pick("#productQuoteRule", 2, "견적 규칙 고르기")
    send(tab, '#productForm [type="submit"]', "제품 더하기")
    tab.click('.edit-product-btn[data-product-id="9"]', name="1m 제품 고치기", ms=1300)
    tab.click("#resetFormBtn", name="초기화")
    tab.click('.edit-product-btn[data-product-id="104"]', name="규칙이 있는 제품 고치기", ms=1300)
    fields(tab, productName="고친 제품", price1m="1,234,567")
    send(tab, '#productForm [type="submit"]', "고친 제품 저장")
    refuse_next(tab)
    tab.click('.delete-product-btn[data-product-id="103"]', name="제품 지우기 취소")
    send(tab, '.delete-product-btn[data-product-id="103"]', "제품 지우기")


def options(tab: Tab) -> None:
    """추가 옵션을 있는 묶음과 새 묶음에 더하고 고치고 지운다."""
    start(tab)
    for category, name in (("화장대", "새 옵션"), ("새 묶음", "첫 옵션")):
        fields(tab, additionalOptionCategoryName=category, additionalOptionName=name, additionalOptionPrice="12000")
        send(tab, f'{OPTION_FORM} [type="submit"]', f"{category}에 더하기")
    tab.click('.edit-additional-option-btn[data-category-id="1"][data-option-id="2"]', name="옵션 고치기", ms=1300)
    fields(tab, additionalOptionName="고친 옵션", additionalOptionPrice="0")
    send(tab, f'{OPTION_FORM} [type="submit"]', "고친 옵션 저장")
    tab.click('.edit-additional-option-btn[data-category-id="1"][data-option-id="3"]', name="다른 옵션 고치기", ms=1300)
    tab.click("#resetAdditionalOptionFormBtn", name="초기화")
    refuse_next(tab)
    tab.click('.delete-additional-option-btn[data-category-id="1"][data-option-id="3"]', name="옵션 지우기 취소")
    send(tab, '.delete-additional-option-btn[data-category-id="1"][data-option-id="3"]', "옵션 지우기")


def notes(tab: Tab) -> None:
    """비고를 있는 묶음과 새 묶음에 더하고 고치고 지운다."""
    start(tab)
    for category, name in (("구성", "새 비고"), ("새 비고 묶음", "첫 비고")):
        fields(tab, notesCategoryName=category, notesOptionName=name)
        send(tab, f'{NOTE_FORM} [type="submit"]', f"{category}에 더하기")
    tab.click('.edit-notes-option-btn[data-option-id="1400"]', name="비고 고치기", ms=1300)
    fields(tab, notesOptionName="고친 비고")
    send(tab, f'{NOTE_FORM} [type="submit"]', "고친 비고 저장")
    tab.click('.edit-notes-option-btn[data-option-id="1401"]', name="다른 비고 고치기", ms=1300)
    tab.click("#resetNotesCategoryFormBtn", name="초기화")
    refuse_next(tab)
    tab.click('.delete-notes-option-btn[data-option-id="1401"]', name="비고 지우기 취소")
    send(tab, '.delete-notes-option-btn[data-option-id="1401"]', "비고 지우기")


def presets(tab: Tab) -> None:
    """현장 규격 값을 칸마다 더하고 지운다."""
    start(tab)
    for field in ("color", "handle", "misc"):
        box = f'.spec-preset-group[data-spec-field="{field}"]'
        write(tab, f"{box} .spec-preset-input", f"새 {field}")
        tab.click(f"{box} .spec-preset-add-btn", name=f"{field} 더하기")
        tab.click(f"{box} .spec-preset-add-btn", name=f"{field} 빈 채로 더하기")
        tab.click(f"{box} .spec-preset-del-btn", name=f"{field} 지우기", ms=1300)
    write(tab, '[data-spec-field="color"] .spec-preset-input', "그레이")
    tab.key("Enter", "이미 있는 값", on='[data-spec-field="color"] .spec-preset-input')
    refuse_next(tab)
    tab.click('[data-spec-field="color"] .spec-preset-del-btn', name="지우기 취소")


def refusals(tab: Tab) -> None:
    """빈 칸으로 저장할 때, 서버가 거절하거나 대답하지 않을 때, 계산기에 없는 가구 칸."""
    ready(tab)
    tab.answer("**/missing-products*", 200, MISSING)
    tab.go(PAGE)
    tab.click("#missingProductsBody .btn-primary", name="계산기에 넣기", ms=1300)
    for form in ("#productForm", OPTION_FORM, NOTE_FORM):
        tab.click(f'{form} [type="submit"]', name=f"{form} 빈 채로 저장")
    for name, status in (("거절", 200), ("끊김", 0)):
        tab.answer("**/api/wdcalculator/products**", status, '{"success": false, "message": "저장하지 못했습니다"}')
        tab.click('.delete-product-btn[data-product-id="2"]', name=f"제품 지우기 {name}", ms=1300)
        tab.real_answer("**/api/wdcalculator/products**")


def phone_tabs(tab: Tab) -> None:
    """휴대폰 화면의 탭 셋에서 더하고 고치고 지운다."""
    start(tab)
    tab.click("[data-ps-add]", name="제품 더하기 창")
    fields(tab, productName="휴대폰 제품", productCategory="기타")
    tab.click(f"{PHONE_SHEET} [data-ps-sheet-close]", name="닫기")
    tab.click('[data-ps-edit-product="9"]', name="제품 고치기", ms=1300)
    fields(tab, productName="고친 제품", price1m="700000")
    send(tab, f'{PHONE_SHEET} [type="submit"]', "고친 제품 저장")
    send(tab, '[data-ps-del-product="101"]', "제품 지우기")
    tab.click('[data-ps-tab="option"]', name="추가옵션 탭")
    tab.click("[data-ps-edit-option]", name="옵션 고치기", ms=1300)
    fields(tab, additionalOptionPrice="99000")
    send(tab, f'{PHONE_SHEET} [type="submit"]', "고친 옵션 저장")
    tab.click('[data-ps-tab="option"]', name="추가옵션 탭 다시")
    send(tab, "[data-ps-del-option]", "옵션 지우기")
    tab.click('[data-ps-tab="note"]', name="비고 탭")
    tab.click("[data-ps-add]", name="비고 더하기 창")
    fields(tab, notesCategoryName="구성", notesOptionName="휴대폰 비고")
    send(tab, f'{PHONE_SHEET} [type="submit"]', "비고 저장")
    tab.click('[data-ps-tab="note"]', name="비고 탭 다시")
    tab.click("[data-ps-edit-note]", name="비고 고치기", ms=1300)
    tab.click(f"{PHONE_SHEET} [data-ps-sheet-close]", name="비고 창 닫기")
    send(tab, "[data-ps-del-note]", "비고 지우기")
    tab.click("[data-ps-calc]", name="계산기로 가기", ms=1500)


RUNS = [
    *(Run("admin", "pc", act) for act in (products, options, notes, presets, refusals)),
    Run("sales", "tablet", products), Run("sales", "phone", phone_tabs),
]
