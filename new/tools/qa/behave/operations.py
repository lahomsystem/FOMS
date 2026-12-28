"""운영 점검 화면에서 하는 일들. 운영 점검의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py operations --data operations      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.fixtures.operations import approval_id
from tools.qa.page_text import Screen

ROOT = "#main-content"
BACKUP, APPROVAL = "/admin/backup-status", "/admin/ops/approvals/"
PASSWORD, APPROVE = "#current_password", f"{ROOT} button[type=submit]"
#: 안내 글은 본문 바깥 위쪽에 뜬다.
FLASH = ".alert"


def _open_waiting(tab: Tab, number: int) -> None:
    """승인을 기다리는 요청을 연다. PC 에서 승인한 것은 다시 승인할 수 없어 폰은 다른 번호(8 큰 것)를 쓴다."""
    phone = tab.page.viewport_size["width"] < 600
    tab.go(APPROVAL + approval_id(number + 8 if phone else number))


def _type_password(tab: Tab, text: str) -> None:
    tab.page.fill(PASSWORD, text)
    tab.click(APPROVE, name=f"비밀번호 {len(text)}글자로 승인", ms=1500)


def backup_open(tab: Tab) -> None:
    """열고, 새로고침하고, 주소로 다시 들어온다."""
    tab.go(BACKUP)
    tab.reload()
    tab.go(BACKUP, "다시 들어옴")


def approval_wrong_then_right(tab: Tab) -> None:
    """빈 비밀번호 · 틀린 비밀번호 · 맞는 비밀번호로 누르고, 승인한 뒤 새로 연다."""
    _open_waiting(tab, 1)
    _type_password(tab, "")
    _type_password(tab, "wrong")
    _type_password(tab, "qa-pass-1")
    tab.reload()
    tab.back()


def approval_by_enter_key(tab: Tab) -> None:
    """엔터로 승인하고, 새로고침해 승인된 채로 남았는지 본다."""
    _open_waiting(tab, 2)
    tab.page.fill(PASSWORD, "qa-pass-1")
    tab.key("Enter", name="엔터로 승인", ms=1500, on=PASSWORD)
    tab.reload()


def approval_too_late(tab: Tab) -> None:
    """시간이 지난 요청을 승인해 보고, 새로고침해 그대로인지 본다."""
    tab.go(APPROVAL + approval_id(3))
    _type_password(tab, "qa-pass-1")
    tab.reload()


def approval_finished(tab: Tab) -> None:
    for number in range(4, 9):
        tab.go(APPROVAL + approval_id(number), f"승인 요청 {number}")


LOOK = Look(page=BACKUP, screen=Screen(
    whole=(ROOT, FLASH), texts=(ROOT, FLASH), unseen=("class", "style", "hidden", "data-discard-draft"), styled=True), quiet=("/api/notices", "notif"))
SCENES = (backup_open, approval_wrong_then_right, approval_by_enter_key, approval_too_late, approval_finished)
RUNS = [Run("admin", size, act) for size in ("pc", "phone") for act in SCENES]
