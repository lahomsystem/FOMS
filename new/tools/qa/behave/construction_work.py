"""시공 화면에서 저장하는 장면: 시작 · 완료 · 사진 · 시공 불가 · 취소 · AS. 시공 시작 · 완료의 옛 코드를 지울 때 함께 지운다.

장면마다 다른 주문을 고친다. 한 서버에서 차례로 하므로 앞 장면이 고친 주문을 뒤에서 다시 쓰지 않는다.
"""
from __future__ import annotations

from tools.qa.behave.construction_steps import (
    GATE, PAGE, REASON, choose, enter, refuse_posts, sign, write)
from tools.qa.behave.construction_steps import LOOK as LOOK
from tools.qa.behave.tab import Run, Tab

START = '[data-action="startConstruction"]'
OPEN_GATE = '[data-action="openCompleteGate"]'
SAVE_GATE = "[data-foms-cgate-sign-save]"
UNDO = "[data-cons-undo]"
REASON_CANCEL = ".foms-reason-sheet__cancel"


def _row(tab: Tab, name: str) -> None:
    tab.go(f"{PAGE}?q={name}", name)


def _site(tab: Tab, order: int, panel: str = "") -> None:
    tab.go(f"{PAGE}?focus_order={order}", f"집 {order}")
    if panel and tab.visible(f"#fld-tab-{panel}-{order}").count():
        tab.click(f"#fld-tab-{panel}-{order}", ms=700)


def _after_photos(tab: Tab) -> None:
    """시공 후 사진 두 장을 한 장씩 올린다. 함께 고르면 둘째 장 저장과 첫 장 증빙 가운데 무엇이 먼저 적힐지 그때그때 다르다."""
    for name in ("사진 올림", "사진 한 장 더 올림"):
        choose(tab, f'{GATE} [data-foms-cgate-input="after"]', 1, name, 3000)


def pc_start(tab: Tab) -> None:
    """시작한다. 앞에 한 번은 거절당하고 한 번은 끊긴다. 취소는 취소 번호가 정해진 다른 집에서 누른다."""
    enter(tab)
    _row(tab, "시공손님급함")
    for status in (500, 0):
        refuse_posts(tab, "**/construction/start", status)
        tab.click(f".erp-construction-action{START}", name=f"시작 {status}", ms=1500)
        tab.real_answer("**/construction/start")
    tab.click(f".erp-construction-action{START}", ms=2500)
    _row(tab, "시공손님불가취소")
    tab.click(UNDO, name="시작 취소", ms=2500)


def pc_complete(tab: Tab) -> None:
    """완료 창에서 사진 없이, 거절당하고, 사인 없이 사진만 넣어 까닭을 적고 끝낸다."""
    enter(tab)
    _row(tab, "시공손님시작")
    tab.click('.erp-construction-action[data-action="completeConstruction"]', ms=1200)
    tab.click("#erp-cons-complete-btn", name="사진 없이", ms=1500)
    if tab.visible(REASON_CANCEL).count():
        tab.click(REASON_CANCEL, name="까닭 창 닫음", ms=1200)
    write(tab, "#erp-cons-complete-note", "문짝 하나를 다시 맞춤", "글 적음")
    choose(tab, "#erp-cons-complete-input", 2, "사진 고름")
    refuse_posts(tab, "**/construction/complete")
    tab.click("#erp-cons-complete-btn", name="거절당함", ms=3000)
    tab.real_answer("**/construction/complete")
    tab.click("#erp-cons-complete-btn", name="다시 누름", ms=4000)
    if tab.visible(f"{REASON} [data-foms-reason-submit]").count():
        write(tab, "[data-foms-reason-detail]", "사인은 종이로 받음", "까닭 적음")
        tab.click(f"{REASON} [data-foms-reason-submit]", name="끝냄", ms=4000)


def pc_after_done(tab: Tab) -> None:
    """끝낸 집에 사진을 더 올리고 AS 를 접수한다."""
    enter(tab)
    _row(tab, "시공손님한장끝")
    tab.click('.erp-construction-action[data-action="reuploadConstructionPhotos"]', ms=1200)
    tab.click("#erp-cons-reupload-btn", name="사진 없이", ms=1000)
    choose(tab, "#erp-cons-reupload-input", 2, "사진 고름")
    tab.click("#erp-cons-reupload-btn", ms=4000)
    _row(tab, "시공손님한장끝")
    tab.click('.erp-construction-action[data-action="openAsAcceptModal"]', ms=1200)
    tab.click("#erp-cons-as-btn", name="사진 없이", ms=1000)
    choose(tab, "#erp-cons-as-input", 1, "사진 고름")
    write(tab, "#erp-cons-as-content", "손잡이가 흔들림", "글 적음")
    tab.click("#erp-cons-as-btn", ms=4000)


def phone_start(tab: Tab) -> None:
    """휴대폰에서 시작을 누른다. 취소 번호가 그때 새로 생겨, 이어서 취소하면 두 쪽의 요청 지문이 늘 달라진다."""
    enter(tab)
    _site(tab, 2)
    tab.click(START, ms=3000)
    _site(tab, 2)
    enter(tab)


def phone_gate(tab: Tab) -> None:
    """완료 전 확인 창: 사진 없이 · 사진 · 서명 · 끊김 · 저장."""
    enter(tab)
    _site(tab, 75)
    tab.click(OPEN_GATE, ms=1200)
    if tab.visible(SAVE_GATE).count():
        tab.note("저장 단추가 막힘", tab.visible(SAVE_GATE).first.is_disabled())
    _after_photos(tab)
    sign(tab)
    if tab.visible("[data-foms-cgate-sign-clear]").count():
        tab.click("[data-foms-cgate-sign-clear]")
        sign(tab)
    refuse_posts(tab, "**/construction/complete", 0)
    tab.click(SAVE_GATE, name="끊김", ms=3500)
    tab.real_answer("**/construction/complete")
    if tab.visible(SAVE_GATE).count():
        tab.click(SAVE_GATE, name="저장", ms=4000)
    _site(tab, 75, "done")


def phone_gate_closed(tab: Tab) -> None:
    """사진을 올리다가 창을 닫고 다시 연다."""
    enter(tab)
    _site(tab, 78)
    tab.click(OPEN_GATE, ms=1200)
    choose(tab, f'{GATE} [data-foms-cgate-input="before"]', 1, "시공 전 사진", 3000)
    tab.click(".foms-cgate-sheet__close", ms=900)
    tab.click(OPEN_GATE, ms=1500)
    tab.reload()


def phone_fail(tab: Tab) -> None:
    """시공 불가: 창을 닫아 보고, 글을 적어 한 번 거절당한 뒤 저장한다."""
    enter(tab)
    _site(tab, 76)
    tab.click('[data-action="constructionFail"]', ms=1200)
    tab.click(REASON_CANCEL, name="까닭 창 닫음", ms=900)
    refuse_posts(tab, "**/construction/fail")
    for name in ("거절당함", "저장"):
        tab.click('[data-action="constructionFail"]', ms=1200)
        write(tab, "[data-foms-reason-detail]", "손님이 집을 비움", "글 적음")
        tab.click(f"{REASON} [data-foms-reason-submit]", name=name, ms=3500)
        tab.real_answer("**/construction/fail")
        if tab.visible(REASON_CANCEL).count():
            tab.click(REASON_CANCEL, name="남은 창 닫음", ms=900)
    _site(tab, 76)


def phone_undo(tab: Tab) -> None:
    """끝낸 집을 되돌린다. 먼저 한 번 끊긴다. 이어 시공 불가한 집과 시작한 집도 되돌린다."""
    enter(tab)
    _site(tab, 79, "done")
    if not tab.visible(UNDO).count():
        _site(tab, 79)
    refuse_posts(tab, "**/construction/undo", 0)
    tab.click(UNDO, name="끊김", ms=1500)
    tab.real_answer("**/construction/undo")
    tab.click(UNDO, name="되돌림", ms=2500)
    for order_id in (81, 83):
        _site(tab, order_id)
        tab.click(UNDO, name=f"{order_id} 되돌림", ms=2500)


def phone_items(tab: Tab) -> None:
    """나눠 끝내는 집에서 오늘 할 것만 끝낸다."""
    enter(tab)
    _site(tab, 85)
    tab.click(START, ms=2500)
    _site(tab, 85)
    tab.click(OPEN_GATE, ms=1500)
    _after_photos(tab)
    sign(tab)
    tab.click(SAVE_GATE, ms=4000)


def phone_as_done(tab: Tab) -> None:
    """AS 방문 집: 글을 적고 사진을 넣어 끝낸 뒤 고치고 취소한다."""
    enter(tab)
    _site(tab, 91, "done")
    write(tab, '[data-asdone-form]:not([hidden]) [data-asdone-text]', "경첩을 바꿈", "글 적음")
    choose(tab, "[data-asdone-form]:not([hidden]) [data-asdone-file]", 1, "사진 고름")
    tab.click('[data-asdone-act="submit"], [data-asdone-act="go"]', ms=4000)
    _site(tab, 91, "done")
    if tab.visible('[data-asdone-act="edit"]').count():
        tab.click('[data-asdone-act="edit"]', ms=900)
        write(tab, "[data-asdone-text]", "경첩 둘을 바꿈", "글 고침")
        tab.click('[data-asdone-act="save"]', ms=3000)
    if tab.visible('[data-asdone-act="cancel-ask"]').count():
        tab.click('[data-asdone-act="cancel-ask"]', ms=900)
        tab.click('[data-asdone-act="cancel-do"]', ms=3000)


def phone_as_left(tab: Tab) -> None:
    """AS 가 남았다고 고르고 접수한다."""
    enter(tab)
    _site(tab, 92, "done")
    if tab.visible(".fld-asleft__opt").count():
        tab.click(".fld-asleft__opt", 1, ms=900)
        write(tab, '[data-asdone-form="left"] [data-asdone-text]', "문짝을 다시 가져와야 함", "글 적음")
        tab.click("[data-asleft-submit]", ms=3500)


def tablet_fail(tab: Tab) -> None:
    """태블릿의 자세한 표에서 시공 불가를 누르고 닫는다."""
    enter(tab)
    tab.go(f"{PAGE}?focus_order=77")
    if tab.visible("[data-cwork-fail]").count():
        tab.click("[data-cwork-fail]", ms=1200)
        tab.click("[data-foms-reason-close]", 1, ms=900)
    if tab.visible("[data-cwork-confirm]").count():
        tab.click("[data-cwork-confirm]", ms=1500)


RUNS = [
    Run("admin", "pc", pc_start), Run("admin", "pc", pc_complete), Run("admin", "pc", pc_after_done),
    Run("admin", "phone", phone_start), Run("admin", "phone", phone_gate), Run("admin", "phone", phone_gate_closed),
    Run("admin", "phone", phone_fail), Run("admin", "phone", phone_undo), Run("admin", "phone", phone_items),
    Run("admin", "phone", phone_as_done), Run("admin", "phone", phone_as_left), Run("admin", "tablet", tablet_fail),
    Run("installer", "phone", phone_gate_closed),
]
