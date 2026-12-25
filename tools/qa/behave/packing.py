"""포장 창에서 누르고 적는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 포장의 옛 코드를 지울 때 함께 지운다.

이름은 둘로 시작한다: list_(목록 창) · factory_(공장마다 나눈 창). 창은 시공 화면(휴대폰)과 생산 작업 시트(태블릿)에서 연다.
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 저장하는 묶음마다 다른 주문을 쓰고, 21번을 싣는 묶음은 맨 뒤에 둔다.
"""
from __future__ import annotations

import json
from typing import Any

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

SITE, WORK = "/erp/construction/dashboard?focus_order=", "/erp/production/sheet/"
SHEET = "[data-foms-packing-sheet]"
#: 창을 여는 단추에는 몇 줄을 챙겼는지가 적힌다.
LIST_OPEN, FACTORY_OPEN = "[data-foms-packing-trigger]", "[data-foms-pf-trigger]"
WHOLE = (SHEET, LIST_OPEN, FACTORY_OPEN)
LOOK = Look(page="/erp/construction/dashboard", rest=900, quiet=("/api/notices", "notif", "foms_shell=fragment"), screen=Screen(
    whole=WHOLE, texts=WHOLE, unseen=("class", "style", "hidden"), styled=True))
API = "**/api/erp/shipment/packing/"
CLOSE = f'{SHEET} [data-bs-dismiss="offcanvas"]'
CHECK, ISSUE, CHIP = "[data-foms-packing-check]", "[data-foms-packing-issue-toggle]", "[data-foms-packing-issue-chip]"
ADD, DEPART = "[data-foms-packing-add]", "[data-foms-packing-depart]"
F_CHECK, F_ISSUE, F_CHIP, F_ADD = "[data-pf-check]", "[data-pf-issue-toggle]", "[data-pf-issue]", "[data-pf-add]"
#: 두 번째 누름을 기다리는 시간(3.2초)이 지나 단추가 처음으로 돌아올 만큼.
ARM_IS_OVER = 3600


def on_site(tab: Tab, number: int) -> None:
    """휴대폰 현장 상세를 연다. 첫 화면을 먼저 열어 기기 표시를 남겨야 휴대폰 화면이 온다."""
    tab.new_page("/erp/construction/dashboard")
    tab.forget()
    tab.go(f"{SITE}{number}&tab=info", f"현장 상세 {number}")


def on_work(tab: Tab, number: int) -> None:
    """태블릿 생산 작업 시트를 연다. 생산 첫 화면을 먼저 열어 기기 표시를 남긴다."""
    tab.new_page("/erp/production/home")
    tab.forget()
    tab.go(f"{WORK}{number}", f"작업 시트 {number}")


def write(tab: Tab, target: str, text: str) -> None:
    tab.visible(target).first.fill(text)


def add(tab: Tab, form: str, label: str, qty: str) -> None:
    """항목을 적고 [추가]를 누른다."""
    write(tab, f"{form} [name=label]", label)
    write(tab, f"{form} [name=qty]", qty)
    tab.click(f"{form} [type=submit]", name=f"추가: {label or '빈 이름'} {qty}", ms=1200)


def check_rest(tab: Tab, box: str) -> None:
    """남은 줄을 모두 체크한다."""
    for _ in range(tab.page.locator(f"{box}:enabled:not(:checked)").count()):
        tab.click(f"{box}:enabled:not(:checked)", name="남은 줄 체크", ms=700)


def list_check(tab: Tab) -> None:
    """체크하고, 풀고, 닫았다 다시 연다."""
    on_site(tab, 17)
    tab.click(LIST_OPEN, name="창 열기")
    tab.click(CHECK, 0, name="첫 줄 체크")
    tab.click(CHECK, 1, name="둘째 줄 체크")
    tab.click(CHECK, 0, name="첫 줄 되돌리기")
    tab.click(CLOSE, name="닫기")
    tab.click(LIST_OPEN, name="다시 열기")
    tab.key("Escape")
    tab.reload()


def list_issue(tab: Tab) -> None:
    """누락 까닭을 고르고, 다른 것으로 바꾸고, 같은 것을 또 눌러 거둔다. 항목도 더한다."""
    on_site(tab, 18)
    tab.click(LIST_OPEN, name="창 열기")
    for name in ("펼치기", "접기", "또 펼치기"):
        tab.click(ISSUE, name=f"누락 신고 {name}")
    tab.click(CHIP, 0, name="미입고")
    tab.click(ISSUE, name="누락 신고 펼치기")
    tab.click(CHIP, 1, name="파손으로 바꿈")
    tab.click(ISSUE, name="누락 신고 펼치기")
    tab.click(CHIP, 1, name="파손을 또 눌러 거둠")
    tab.click(CLOSE, name="닫기")
    tab.click(LIST_OPEN, name="다시 열기")


def _add_three(tab: Tab) -> None:
    add(tab, ADD, "", "2")
    add(tab, ADD, "여분 손잡이", "3")
    add(tab, ADD, "수량을 비운 것", "")


def list_add(tab: Tab) -> None:
    """작업 시트에서 항목을 더한다. 이름이 비면 더하지 않고, 수량이 비면 하나로 친다."""
    on_work(tab, 10)
    tab.click(LIST_OPEN, name="창 열기")
    _add_three(tab)
    tab.reload()


def list_add_on_site(tab: Tab) -> None:
    """휴대폰에서 항목을 더한다. 셸이 이 폼을 찾기 폼으로 보고 화면까지 옮겨 창이 사라지므로, 더할 때마다 화면을 다시 연다."""
    for label in ("여분 손잡이", ""):
        on_site(tab, 18)
        tab.click(LIST_OPEN, name="창 열기")
        add(tab, ADD, label, "3")


def list_depart(tab: Tab) -> None:
    """모두 챙기고 출발을 보고한다. 한 번만 누르면 처음으로 돌아가고, 두 번 누르면 나간다."""
    on_site(tab, 20)
    tab.click(LIST_OPEN, name="창 열기")
    tab.click(DEPART, name="덜 챙기고 출발")
    check_rest(tab, CHECK)
    tab.click(DEPART, name="한 번 누름")
    tab.snap("기다려서 풀림", ARM_IS_OVER)
    tab.press(DEPART, ms=300)
    tab.click(DEPART, name="두 번 눌러 출발", ms=1500)
    tab.click(CHECK, 0, name="출발한 뒤 체크를 풂")
    tab.reload()
    tab.click(LIST_OPEN, name="다시 열기")


def list_on_work(tab: Tab) -> None:
    """작업 시트에서 열어 체크하면 단추에 적힌 수도 바뀐다. 이미 출발한 주문도 연다."""
    on_work(tab, 16)
    tab.click(LIST_OPEN, name="창 열기")
    tab.click(CHECK, 0, name="첫 줄 체크")
    tab.click(CLOSE, name="닫기")
    on_work(tab, 19)
    tab.click(LIST_OPEN, name="출발한 주문 열기")


def list_not_saved(tab: Tab) -> None:
    """저장이 안 되면 체크를 되돌리고 까닭을 보인다. 못 불러온 창과 거절된 출발도 본다. 추가가 안 되는 것은 `list_add_not_saved` 에서 본다."""
    for name, status in (("고장", 500), ("끊김", 0)):
        on_site(tab, 25)
        tab.click(LIST_OPEN, name="창 열기")
        tab.answer(f"{API}25*", status, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
        tab.click(CHECK, 0, name=f"{name}: 체크")
        tab.click(ISSUE, name=f"{name}: 누락 신고")
        tab.click(CHIP, 2, name=f"{name}: 수량 부족")
        tab.click(CLOSE, name=f"{name}: 닫기")
        tab.click(LIST_OPEN, name=f"{name}: 다시 열기")
        tab.real_answer(f"{API}25*")

    def all_checked(answer: Any) -> Any:
        for item in answer["data"]["items"]:
            item["checked"] = True
        return answer

    on_site(tab, 25)
    tab.edit_answer(f"{API}25*", all_checked)
    tab.click(LIST_OPEN, name="낡은 화면에는 다 챙긴 주문")
    tab.real_answer(f"{API}25*")
    tab.press(DEPART, ms=300)
    tab.click(DEPART, name="서버가 출발을 거절", ms=1500)


def list_add_not_saved(tab: Tab) -> None:
    """추가가 안 되면 적은 것을 남기고 까닭을 보인다."""
    on_work(tab, 11)
    tab.click(LIST_OPEN, name="창 열기")
    tab.answer(f"{API}11*", 500, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
    add(tab, ADD, "여분 경첩", "2")
    tab.real_answer(f"{API}11*")
    tab.click(f"{ADD} [type=submit]", name="다시 눌러 추가", ms=1200)


def may_check(answer: Any) -> Any:
    """보기만 하는 사람에게 체크할 수 있다고 답한다. 저장은 서버가 막는다."""
    answer["data"]["can_check"] = [1, 2]
    for group in answer["data"].get("groups") or []:
        group["can_check"] = True
    return answer


def list_no_right(tab: Tab) -> None:
    """권한이 없는 사람은 보기만 한다. 낡은 화면에서 억지로 누르면 서버가 막는다."""
    on_site(tab, 20)
    tab.click(LIST_OPEN, name="창 열기")
    tab.edit_answer(f"{API}20*", may_check)
    tab.click(CLOSE, name="닫기")
    tab.click(LIST_OPEN, name="권한이 있던 때의 화면")
    tab.real_answer(f"{API}20*")
    tab.click(CHECK, 0, name="막힌 체크")
    tab.click(ISSUE, name="누락 신고 펼치기")
    tab.click(CHIP, 0, name="막힌 누락 신고")


def factory_no_right(tab: Tab) -> None:
    """공장마다 나눈 창도 권한이 없으면 보기만 한다. 억지로 누르면 서버가 막는다."""
    on_site(tab, 21)
    tab.click(FACTORY_OPEN, name="창 열기")
    tab.edit_answer(f"{API}21*", may_check)
    tab.click(CLOSE, name="닫기")
    tab.click(FACTORY_OPEN, name="권한이 있던 때의 화면")
    tab.real_answer(f"{API}21*")
    tab.click(F_CHECK, 0, name="막힌 체크")


def factory_issue(tab: Tab) -> None:
    """제작 중인 두 공장 주문에서 체크 · 누락 신고 · 항목 더하기를 한다."""
    on_work(tab, 4)
    tab.click(FACTORY_OPEN, name="창 열기")
    tab.click(F_CHECK, 0, name="첫 줄 체크")
    tab.click(F_CHECK, 0, name="첫 줄 되돌리기")
    for name in ("펼치기", "접기", "또 펼치기"):
        tab.click(F_ISSUE, name=f"누락 신고 {name}")
    tab.click(F_CHIP, 0, name="미입고")
    tab.click(F_ISSUE, name="누락 신고 펼치기")
    tab.click(F_CHIP, 0, name="미입고를 또 눌러 거둠")
    add(tab, F_ADD, "", "1")
    add(tab, F_ADD, "여분 판", "2")
    check_rest(tab, F_CHECK)
    tab.click(CLOSE, name="닫기")
    tab.reload()


def factory_not_saved(tab: Tab) -> None:
    """저장이 안 되면 서버 값으로 다시 그리고, 적던 항목은 남긴다. 창을 못 불러온 때도 본다."""
    for name, status in (("고장", 500), ("끊김", 0)):
        on_work(tab, 21)
        tab.click(FACTORY_OPEN, name="창 열기")
        tab.answer(f"{API}21*", status, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
        tab.click(F_CHECK, 0, name=f"{name}: 체크")
        add(tab, F_ADD, "여분 경첩", "4")
        tab.click(CLOSE, name=f"{name}: 닫기")
        tab.click(FACTORY_OPEN, name=f"{name}: 다시 열기")
        tab.real_answer(f"{API}21*")


def factory_load(tab: Tab) -> None:
    """제 공장 몫을 모두 챙기고 상차 완료를 누른다."""
    on_work(tab, 21)
    tab.click(FACTORY_OPEN, name="창 열기")
    tab.click("[data-pf-load]", name="덜 챙기고 상차")
    check_rest(tab, F_CHECK)
    tab.click("[data-pf-load]:enabled", name="한 번 누름")
    tab.snap("기다려서 풀림", ARM_IS_OVER)
    tab.press("[data-pf-load]:enabled", ms=300)
    tab.click("[data-pf-load]:enabled", name="두 번 눌러 상차", ms=1500)
    tab.reload()


def factory_on_site(tab: Tab) -> None:
    """시공 화면에서 같은 주문을 연다. 두 공장이 모두 실었으면 출발한 것으로 나온다."""
    on_site(tab, 21)
    tab.click(FACTORY_OPEN, name="창 열기")
    tab.click(F_CHECK, 0, name="첫 줄 되돌리기")
    tab.click(CLOSE, name="닫기")
    on_site(tab, 17)
    tab.click(LIST_OPEN, name="목록 창은 그대로")


RUNS = [
    *(Run("installer", "phone", act) for act in (list_check, list_issue, list_add_on_site, list_depart, list_not_saved)),
    *(Run("lead", "tablet", act) for act in (list_on_work, list_add, list_add_not_saved)),
    *(Run("sales", "phone", act) for act in (list_no_right, factory_no_right)),
    *(Run("lead", "tablet", act) for act in (factory_issue, factory_not_saved, factory_load)),
    Run("lead2", "tablet", factory_load),
    Run("admin", "phone", factory_on_site)]
