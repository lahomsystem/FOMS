"""협력사 관리 · 단가표 · 명세서 양식 화면에서 하는 일들. 협력사 관리 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py partner_admin --data partner …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json
from typing import Any

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/admin/partners"
ROOTS = ("[data-partner-org-id]", "[data-pl-root]", "[data-sp-root]")
LOOK = Look(page=PAGE, screen=Screen(whole=(*ROOTS, ".alert"), texts=ROOTS, history=True, styled=True, unseen=("class", "style", "hidden")))
#: 이름만 PNG 인 작은 파일. 서버는 이름으로 로고를 가린다.
PICTURE = {"name": "logo.png", "mimeType": "image/png", "buffer": b"\x89PNG\r\n\x1a\n"}
TEXT_FILE = {"name": "logo.txt", "mimeType": "text/plain", "buffer": "글자".encode()}


def card(org: int) -> str:
    return f'[data-partner-org-id="{org}"]'


def form(action: str) -> str:
    return f'form[action$="{action}"]'


def send(tab: Tab, action: str, title: str, /, **values: str) -> None:
    """폼의 칸을 채우고 보낸다. 화면이 새로 열릴 때까지 기다렸다가 적는다."""
    box = form(action)
    for column, value in values.items():
        tab.page.locator(f'{box} [name="{column}"]').first.fill(value)
    tab.click(f"{box} [type=submit]", name=title, ms=1500)


def orgs(tab: Tab) -> None:
    """협력사를 만들고 켜고 끈다."""
    tab.go(PAGE)
    send(tab, "/admin/partners", "협력사 만들기", name="시험협력사 다", contact_phone="010-0000-0003")
    send(tab, "/admin/partners", "같은 이름으로 만들기", name="시험협력사 가")
    send(tab, "/admin/partners", "빈칸 이름으로 만들기", name=" ")
    tab.click(f"{form('/admin/partners')} [type=submit]", name="이름 없이 만들기")
    for name in ("끄기", "다시 켜기"):
        send(tab, "/admin/partners/2/toggle", f"협력사 {name}")
    send(tab, "/admin/partners/3/toggle", "꺼 둔 협력사 켜기")


def accounts(tab: Tab) -> None:
    """계정을 만들고, 연락처 · 비밀번호 · 켜짐을 바꾼다."""
    tab.go(PAGE)
    new = {"username": "qa_made", "name": "만든 직원", "contact_phone": "010-0000-0041", "password": "Qa-pass-1234"}
    send(tab, "/admin/partners/1/users", "계정 만들기", **new)
    send(tab, "/admin/partners/1/users", "같은 아이디로 만들기", **new)
    send(tab, "/admin/partners/1/users", "짧은 비밀번호로 만들기", **{**new, "username": "qa_weak", "password": "1"})
    send(tab, "/users/6/phone", "연락처 저장", contact_phone="010-0000-0012")
    send(tab, "/users/6/phone", "이상한 연락처 저장", contact_phone="가나다")
    send(tab, "/users/6/password", "비밀번호 바꾸기", password="Qa-pass-5678")
    send(tab, "/users/6/toggle", "계정 끄기")
    send(tab, "/users/6/toggle", "계정 켜기")


def logo(tab: Tab) -> None:
    """로고를 올린다. 그림이 아닌 파일은 거절된다."""
    tab.go(PAGE)
    for name, file in (("그림 아닌 로고", TEXT_FILE), ("로고 올리기", PICTURE)):
        tab.page.locator("#pt-logo-1").set_input_files([file])
        send(tab, "/admin/partners/1/logo", name)


def moves(tab: Tab) -> None:
    """단가표와 양식으로 갔다가 되돌아온다."""
    tab.go(PAGE)
    for link in ("price-list", "statement-profile"):
        tab.click(f'{card(1)} a[href$="{link}"]', ms=1500)
        tab.back()
        tab.forward()
        tab.back()


def price_versions(tab: Tab) -> None:
    """단가표를 훑는다. 판을 바꾸고 줄을 짚고 고치기를 켰다 끈다."""
    tab.go(f"{PAGE}/1/price-list", "단가표")
    for nth in (1, 0):
        tab.pick("[data-pl-version]", nth)
    tab.click("[data-pl-edit]", name="고치기 켜기")
    for nth in (0, 1, 4):
        tab.click(".foms-pl__pick", nth)
    tab.click("[data-pl-edit]", name="고치기 끄기")
    tab.go(f"{PAGE}/2/price-list", "단가표 없는 협력사")


def price_edit(tab: Tab) -> None:
    """단가를 고쳐 새 판으로 저장한다. 이름 없이 저장하면 막힌다."""
    tab.go(f"{PAGE}/1/price-list", "단가표")
    tab.click("[data-pl-edit]", name="고치기 켜기")
    tab.click(".foms-pl__pick", 1)
    boxes = "[data-pl-panel-body] input:not([type=checkbox]), [data-pl-panel-body] textarea"
    if tab.visible(boxes).count():
        tab.visible(boxes).first.fill("바꾼 이름")
        tab.key("Tab", "오른쪽 칸 고치기")
    for nth in range(3):
        tab.click(".foms-pl__tool", nth)
    for nth in range(2):
        tab.click(".foms-pl-tree__move:not(:disabled)", nth)
    tab.click("[data-pl-save-open]", name="저장 창 열기")
    tab.click("[data-pl-save-cancel]", name="저장 창 닫기")
    tab.click("[data-pl-save-open]", name="저장 창 다시 열기")
    tab.page.locator("[data-pl-label]").fill("고친 판")
    tab.page.locator("[data-pl-from]").fill("2027-01-01")
    tab.click("[data-pl-save-form] [type=submit]", name="새 판 저장", ms=1800)
    tab.reload()


def price_import(tab: Tab) -> None:
    """HTML 단가표를 불러온다. 표가 없는 파일은 까닭이 뜬다."""
    sheet: dict[str, Any] = {"brands": {"시험": [{
        "id": "c0", "side": "left", "title": "기본 제품 가격", "kind": "base", "headers": ["제품명", "자당 단가"],
        "types": ["text", "price"], "rows": [["슬라이딩", 99000], ["여닫이 / 몰딩, 무몰딩", 91000]]}]}}
    page = f'<html><script id="data">{json.dumps(sheet, ensure_ascii=False)}</script></html>'
    tab.go(f"{PAGE}/2/price-list", "단가표 없는 협력사")
    for name, body in (("표 없는 파일", "<p>표 없음</p>"), ("단가표 파일", page)):
        tab.page.locator("[data-pl-import-file]").set_input_files(
            [{"name": "price.html", "mimeType": "text/html", "buffer": body.encode()}])
        tab.snap(name, 1500)


def profile(tab: Tab) -> None:
    """양식 정보를 고쳐 저장한다. 그사이 다른 창에서 저장했으면 막힌다."""
    tab.go(f"{PAGE}/1/statement-profile", "명세서 양식")
    submit = "[data-sp-form] [type=submit]"
    for column, value in (("supplier.name", "바꾼 공급사"), ("receiver.ceo", "바꾼 대표"), ("supplier.doc_prefix", "한글")):
        tab.page.locator(f'[name="{column}"]').fill(value)
        tab.click(submit, name=f"{column} 저장", ms=1200)
    tab.page.locator('[name="supplier.doc_prefix"]').fill("QB")
    saving = "**/api/admin/partners/*/statement-profile"
    tab.answer(saving, 409, '{"success": false, "data": null, "error": "그사이 다른 사람이 저장했습니다."}')
    tab.click(submit, name="겹친 저장", ms=1200)
    tab.answer(saving, 0, "")
    tab.click(submit, name="연결이 끊긴 저장", ms=1200)
    tab.real_answer(saving)
    tab.go(f"{PAGE}/2/statement-profile", "단가표 없는 협력사 양식")


def narrow_screens(tab: Tab) -> None:
    """휴대폰에서 세 화면을 열고 앞의 단추를 누른다."""
    tab.go(PAGE)
    send(tab, "/admin/partners/2/toggle", "협력사 끄기")
    tab.go(f"{PAGE}/1/price-list", "단가표")
    tab.click("[data-pl-edit]", name="고치기 켜기")
    tab.click(".foms-pl__pick", 0)
    tab.go(f"{PAGE}/1/statement-profile", "명세서 양식")
    tab.click("[data-sp-form] [type=submit]", name="그대로 저장", ms=1200)


RUNS = [
    Run("admin", "pc", orgs), Run("admin", "pc", accounts), Run("admin", "pc", logo), Run("admin", "pc", moves),
    Run("admin", "pc", price_versions), Run("admin", "pc", price_edit), Run("admin", "pc", price_import),
    Run("admin", "pc", profile), Run("admin", "tablet", moves), Run("admin", "phone", narrow_screens),
]
