"""회사 관리 화면에서 하는 일들. 회사 관리의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py company_admin --data company_admin …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/admin/users"
# 새 코드는 확인 창을 단추의 onclick 이 아니라 data-confirm 으로 연다. 단추에 적힌 방식만 빼고 보며, 물은 글과 그 뒤에 보낸 것은 기록에 남아 견줘진다.
LOOK = Look(page=PAGE, screen=Screen(
    whole=("main", ".container.mt-4"), texts=("body",), unseen=("onclick", "data-confirm", "type"), history=True))
MENU = "[data-menu-item]:not(:disabled)"
SAVE = 'form:has(#name) button[type="submit"]'
APPROVE = 'form[action*="/approve/"]'
REJECT = 'form[action*="/reject/"] button'
DRAFTS = "/admin/sent-unregistered-drafts"
TEAM_MENUS = "/admin/team-menus"
DELETE = 'form[action*="/delete/"] button'


def _edit(tab: Tab, user_id: int) -> None:
    tab.page.goto(f"{tab.base}{PAGE}/edit/{user_id}", wait_until="load")
    tab.snap(f"사용자 {user_id} 수정", 3500)


def _send(tab: Tab, target: str, nth: int = 0, name: str = "") -> None:
    """단추를 눌러 보내고 다음 화면이 뒤늦게 묻는 것까지 기다린다. 짧게 기다리면 그 요청이 다음 장면으로 넘어가 다르게 보인다."""
    tab.click(target, nth, name=name, ms=3500)


def _save(tab: Tab, name: str = "저장") -> None:
    _send(tab, SAVE, name=name)


def _refuse_dialogs(tab: Tab, target: str) -> None:
    """확인 창에서 '취소'를 누른다. 아무것도 보내지 않아야 한다."""
    tab.page.evaluate("window.confirm = question => { console.warn('취소한 질문: ' + question); return false; }")
    tab.click(target, name="확인 창에서 취소")


def filters(tab: Tab) -> None:
    tab.go(PAGE)
    tab.click('a[href*="policy=legacy"]')
    tab.click(".btn-group a", 0)
    tab.back()


def menu_choice(tab: Tab) -> None:
    """하나씩 바꿨다가 팀 기본값으로 되돌린다. 모두 끄면 저장이 막히고 알림이 나온다. 알림을 닫고 하나를 켜면 저장된다."""
    for user_id in (5, 16, 1):
        _edit(tab, user_id)
        tab.click_each(MENU, 20)
        tab.click("[data-menu-reset]")
    _edit(tab, 5)
    for _ in range(tab.page.locator(MENU + ":checked").count()):
        tab.click(MENU + ":checked", 0, ms=120)
    _save(tab, "메뉴를 모두 끄고 저장")
    tab.click("[data-menu-zero-close]")
    tab.click(MENU, 1)
    _save(tab, "메뉴를 하나만 켜고 저장")
    _edit(tab, 5)


def notifications(tab: Tab) -> None:
    _edit(tab, 16)
    tab.click_each("[data-notif-toggle]", 12)
    tab.click_each("[data-notif-group-check]", 12)
    tab.click("[data-notif-item]:visible", 1)
    tab.click("[data-notif-all-on]")
    tab.click("[data-notif-item]:visible", 0)
    _save(tab)
    _edit(tab, 16)


def add_person(tab: Tab) -> None:
    """약한 비밀번호로 한 번 거절된 뒤, 파트를 여럿 골라 저장한다."""
    tab.go(PAGE + "/add")
    for password in ("1234", "Sihum2026b"):
        for box, value in (("username", "qa_added"), ("name", "시험더한사람"), ("password", password)):
            tab.page.locator(f"#{box}").fill(value)
        tab.pick("#role", "STAFF")
        tab.pick("#team", "PRODUCTION")
        tab.click('[name="production_parts"]', 0)
        tab.click('[name="production_parts"]', 2)
        tab.click("#production_lead")
        _save(tab)


def edit_person(tab: Tab) -> None:
    """2공장 사람의 파트와 공장을 바꾸고, 팀을 바꾸면 나오는 안내를 본다."""
    _edit(tab, 13)
    tab.click('[name="production_parts"]', 1)
    tab.pick("#production_factory", 0)
    tab.click("#production_pen_first")
    tab.pick("#production_lang", "ko")
    _save(tab)
    _edit(tab, 16)
    tab.pick("#team", "SALES")
    _save(tab)


def refused_edit(tab: Tab) -> None:
    """거절된 저장. 다시 뜬 화면에 고르던 것이 남는지도 본다."""
    _edit(tab, 14)
    tab.click("#is_active")
    tab.click(MENU, 0)
    _save(tab)
    _edit(tab, 5)
    tab.page.locator("#username").fill("qa_viewer")
    _save(tab)
    tab.page.locator("#channel_drawing_group_id").fill("아무 글")
    tab.page.locator("#new_password").fill("Sihum2026c")
    _save(tab)
    _edit(tab, 1)
    tab.click_each("[data-notif-group-check]", 12)
    _save(tab)


def approve(tab: Tab) -> None:
    tab.go(PAGE)
    tab.pick(f'{APPROVE} [name="role"]', "STAFF")
    tab.click(f'{APPROVE} [name="production_parts"]', 0)
    tab.click(f'{APPROVE} [name="production_parts"]', 1)
    tab.click(f'{APPROVE} [name="production_lead"]')
    _send(tab, f"{APPROVE} button")


def reject(tab: Tab) -> None:
    tab.go(PAGE)
    _refuse_dialogs(tab, REJECT)
    tab.reload()
    for nth in (1, 0):
        _send(tab, REJECT, nth)


def delete(tab: Tab) -> None:
    """취소, 배정받은 사람, 평범한 사람 차례로 누른다."""
    tab.go(PAGE)
    _refuse_dialogs(tab, DELETE)
    tab.reload()
    for user_id in (17, 21):
        _send(tab, f'form[action$="/delete/{user_id}"] button')


def reset_requests(tab: Tab) -> None:
    tab.go(PAGE)
    handle = 'form[action*="/password-reset/"] button'
    tab.click('a.btn-outline-primary:has-text("비밀번호 재설정")')
    tab.go(PAGE)
    _send(tab, handle, 0)
    _send(tab, handle, 1)


def drafts(tab: Tab) -> None:
    """버리기를 취소했다가 둘을 버린다."""
    tab.go(DRAFTS)
    discard = 'form[action$="/discard"] button'
    _refuse_dialogs(tab, discard)
    tab.reload()
    for _ in range(2):
        _send(tab, discard)


def team_menus(tab: Tab) -> None:
    """고르고 처음 값으로 되돌린 뒤 저장한다. 모두 끄면 거절되고, 다른 창이 먼저 저장했으면 덮지 않는다."""
    tab.go(TEAM_MENUS)
    box = "#team-CS "
    item = box + "[data-team-menu-item]:not(:disabled)"
    tab.click_each(item, 20)
    tab.click(box + "[data-team-menu-first]")
    tab.click(item, 0)
    _send(tab, box + '[type="submit"]')
    tab.click(item, 0)
    for _ in range(tab.page.locator(item + ":checked").count()):
        tab.click(item + ":checked", 0, ms=120)
    _send(tab, box + '[type="submit"]', name="모두 끄고 저장")
    tab.click(item, 1)
    tab.page.evaluate("document.querySelectorAll('#team-CS [name=base_version]').forEach(box => { box.value = '0'; })")
    _send(tab, box + '[type="submit"]', name="낡은 화면에서 저장")


RUNS = [
    *(Run("admin", size, act) for size in ("pc", "phone") for act in (
        filters, menu_choice, notifications, add_person, edit_person, refused_edit, approve, reject, delete, reset_requests,
        drafts, team_menus)),
    Run("cs_manager", "pc", filters),
    # 저장하고 거절당하는 일을 계정마다 본다. 관리자가 아니면 화면이 열리지 않는다.
    *(Run(who, "pc", act) for who in ("cs_manager", "sales", "partner") for act in (drafts, team_menus)),
]
