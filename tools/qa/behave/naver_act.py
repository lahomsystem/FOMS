"""네이버 작업대에서 저장하고 보내는 일들. 네이버로 갈 일은 준비물의 대기열이 받아 적기만 해서 끝났다는 답은 지어서 준다.

    python -X utf8 tools/qa/same_actions.py naver_act --data naver_ingest …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json

from tools.qa.behave.naver_moves import CLOSE, DESK, DESK_LOOK, WAITING, house, move_clock, send
from tools.qa.behave.tab import Run, Tab

LOOK = DESK_LOOK
#: 창 안에서 고를 까닭. 처음에는 다른 것이 골라져 있다.
REASON = "WRONG_ORDER"
#: 보낸 일을 물었을 때 줄 답. 표식(rev)이 바뀌면 끝난 것이고, 새로 읽은 때(sync_at)까지 바뀌면 화면도 새 값이다.
DONE = {"rev": "바뀜", "sync_at": "2026-12-16T14:00:05", "last_error": "", "last_error_at": ""}
READING = {**DONE, "sync_at": ""}
FAILED = {**DONE, "last_error": "시험 실패 <b>까닭</b>", "last_error_at": "2026-12-16T14:00:05", "action_label": "발주확인"}


def waiting_gets(tab: Tab, state: dict[str, str]) -> None:
    """보낸 일이 어떻게 됐는지 물으면 이 답을 준다."""
    tab.answer(f"**{WAITING}**", 200, json.dumps({"success": True, "data": state, "error": None}, ensure_ascii=False))


def empty_boxes(tab: Tab) -> None:
    """까닭을 그대로 두거나 글을 비우고 보낸다. 상품을 모두 빼면 보내는 단추가 막힌다."""
    for link_id, opener, sender in ((7, "#wb-cancel", "#wb-cancel-confirm"), (19, "#wb-return", "#wb-return-confirm"),
                                    (14, "#wb-return-reject", "#wb-reject-confirm")):
        tab.go(house(link_id), f"집 {link_id}")
        tab.click(opener)
        tab.click(sender)
    tab.click("#wb-reject-save")
    tab.visible("#wb-reject-reason").fill("만드는 중이라 돌려받을 수 없습니다. <b>")
    tab.snap("거부 글을 적음")
    tab.click("#wb-reject-save", name="이름 없이 저장")
    tab.go(house(7), "집 7")
    tab.click("#wb-cancel")
    for nth in (0, 1):
        tab.click("#wb-modal-cancel .wb-scope-pick", nth)
    tab.pick("#wb-cancel-reason", REASON)


def reject_words(tab: Tab) -> None:
    """반품을 거부할 때 쓰는 문장을 넣고 · 저장하고 · 지운다."""
    tab.go(house(14))
    tab.click("#wb-return-reject")
    tab.click(".wb-reject-fill", 1)
    tab.click(".wb-reject-fill", 0)
    tab.visible("#wb-reject-reason").fill("손님과 이야기한 뒤 다시 정하기로 했습니다.")
    if tab.visible("#wb-reject-name").count():
        tab.visible("#wb-reject-name").fill("다시 정함")
        send(tab, "#wb-reject-save")
        send(tab, ".wb-reject-drop")
    send(tab, "#wb-reject-confirm")


def order_steps(tab: Tab) -> None:
    """주문을 만들고 발주확인 · 발송 · 확인했다고 적기 · 다시 읽기를 보낸다."""
    for link_id, opener, sender in ((1, "#wb-create", "#wb-create-order"), (2, "#wb-confirm", "#wb-confirm-submit"),
                                    (97, "#wb-dispatch", "#wb-dispatch-confirm")):
        tab.go(house(link_id), f"집 {link_id}")
        if tab.visible(opener).count() and tab.visible(opener).first.is_enabled():
            tab.click(opener)
            send(tab, sender)
    for link_id, button in ((11, "#wb-review-done"), (4, "#wb-refresh")):
        tab.go(house(link_id), f"집 {link_id}")
        send(tab, button)


def money_back(tab: Tab) -> None:
    """취소와 반품을 보내고 승인한다."""
    tab.go(house(86), "집 86")
    tab.click("#wb-cancel")
    tab.click("#wb-modal-cancel .wb-scope-pick", 2)
    tab.pick("#wb-cancel-reason", REASON)
    tab.visible("#wb-cancel-detail").fill("지어낸 까닭")
    send(tab, "#wb-cancel-confirm")
    tab.go(house(19), "집 19")
    tab.click("#wb-return")
    tab.pick("#wb-return-reason", "COLOR_AND_SIZE")
    if tab.visible("#wb-return-approve").count():
        tab.click("#wb-return-approve")
    tab.visible("#wb-return-detail").fill("지어낸 까닭")
    send(tab, "#wb-return-confirm")
    for link_id, opener, sender in ((13, "#wb-cancel-approve", "#wb-cancel-approve-confirm"),
                                    (93, "#wb-return-approve-btn", "#wb-return-approve-confirm")):
        tab.go(house(link_id), f"집 {link_id}")
        tab.click(opener)
        send(tab, sender)


def answers(tab: Tab) -> None:
    """보낸 일이 끝났을 때 · 새 값을 아직 못 받았을 때 · 실패했을 때 · 답이 늦을 때, 그리고 보내지 못했을 때."""
    for link_id, state, name in ((5, DONE, "끝남"), (8, READING, "새 값을 읽는 중"), (9, FAILED, "실패함")):
        waiting_gets(tab, state)
        tab.go(house(link_id), f"집 {link_id}")
        tab.click("#wb-confirm")
        send(tab, "#wb-confirm-submit", name, 3600)
        tab.real_answer(f"**{WAITING}**")
    tab.go(house(12), "집 12")
    tab.click("#wb-confirm")
    send(tab, "#wb-confirm-submit")
    move_clock(tab, 600)
    tab.snap("십 분이 지남", 3600, merge="")
    for status, body in ((409, '{"success": false, "data": null, "error": "지금은 <b>보낼</b> 수 없습니다."}'), (500, "안 됨"), (0, "")):
        tab.answer("**/fulfillment", status, body)
        tab.go(house(3), f"집 3 · 답 {status}")
        tab.click("#wb-confirm")
        send(tab, "#wb-confirm-submit", f"보내지 못함 {status}")
        tab.real_answer("**/fulfillment")


def attach(tab: Tab) -> None:
    """이 결제를 있던 주문에 붙이고 다시 뗀다."""
    tab.go(house(1))
    tab.click('.wb-attach[data-relation="ADDON"]')
    for value in ("DISCARD", "SUCCEED"):
        tab.click(f'.wb-fork__pick[value="{value}"]')
    tab.click(".wb-plan-close")
    tab.click('.wb-attach[data-relation="ADDON"]', name="다시 추가결제로")
    send(tab, ".wb-plan-run")
    tab.go(house(1), "붙인 뒤")
    send(tab, "#wb-detach")
    tab.go(house(101), "집 101")
    tab.click('.wb-attach[data-relation="REPAY"]')
    tab.click('.wb-fork__pick[value="DISCARD"]')
    send(tab, ".wb-plan-run")
    tab.go(house(4), "집 4")
    tab.visible("#wb-seek-q").first.fill("시험손님")
    tab.click("#wb-seek-run")
    send(tab, ".wb-seek-attach")
    tab.go(house(85), "집 85")
    send(tab, "#wb-detach")


def many_at_once(tab: Tab) -> None:
    """여러 집을 골라 발주확인을 보내고, 실패한 것을 다시 보내고, 발송 · 다시 읽기를 한꺼번에 한다."""
    tab.go(DESK)
    for nth in (0, 1):
        tab.click(".wb-pick", nth)
    tab.click("#wb-bulk button[data-bs-toggle=modal]")
    send(tab, "#wb-bulk-confirm", ms=4200)
    tab.go(DESK, "다시 처음")
    send(tab, "#wb-retry-failed")
    tab.go(DESK, "다시 처음")
    send(tab, ".wb-ack")
    tab.go(DESK, "다시 처음")
    tab.click("#wb-bulkdispatch > summary")
    send(tab, "[data-naver-bulk-dispatch-run]")
    if tab.visible("#wb-refresh-all").count():
        send(tab, "#wb-refresh-all")
    tab.go(DESK, "다시 읽는 동안")


def lone_orders(tab: Tab) -> None:
    """네이버에서 취소된 주문을 정리한다: 다시 결제할 것 · 받은 것 · 휴지통."""
    for button in ("#wb-ghost-repay-settled", "#wb-ghost-repay-expected"):
        tab.go(house(96), "집 96")
        send(tab, button)
    tab.go(house(95), "집 95")
    send(tab, "#wb-pane-ghost-discard", "까닭 없이 버림")
    if tab.visible("#wb-pane-discard-reason").count():
        tab.visible("#wb-pane-discard-reason").fill("시험으로 버림")
        send(tab, "#wb-pane-ghost-discard", "까닭을 적고 버림")
    for button in (".wb-ghost-repay-expected", ".wb-ghost-repay-settled", ".wb-ghost-discard"):
        tab.go(DESK)
        tab.click("summary.wb-ghost__head")
        send(tab, button)


def old_payments(tab: Tab) -> None:
    """정리가 안 된 옛 결제를 취소하고 다시 읽는다."""
    tab.go(DESK)
    tab.click(".wb-origins > summary")
    tab.click(".wb-origin-act")
    tab.click("#wb-origin-cancel-confirm, #wb-origin-return-confirm", name="까닭을 그대로 두고 보냄")
    tab.pick("#wb-origin-cancel-reason, #wb-origin-return-reason", REASON)
    send(tab, "#wb-origin-cancel-confirm, #wb-origin-return-confirm")
    tab.go(DESK, "다시 처음")
    tab.click(".wb-origins > summary")
    send(tab, "#wb-origin-refresh-all")
    tab.go(house(102), "집 102")
    if tab.visible(".wb-origin-open").count():
        send(tab, ".wb-origin-open")


def phone_steps(tab: Tab) -> None:
    """휴대폰: 아래 막대의 단추로 창을 열어 보내고, 더 할 일 시트에서 물음에 답한다."""
    tab.go(house(1))
    tab.click("#wb-layer-primary")
    tab.click(CLOSE)
    tab.click("#wb-layer-primary", name="다시 엶")
    send(tab, "#wb-confirm-submit")
    tab.go(house(97), "집 97")
    tab.click("#wb-layer-primary")
    send(tab, "#wb-dispatch-confirm")
    for link_id, proxied in ((11, "wb-review-done"), (4, "wb-refresh")):
        tab.go(house(link_id), f"집 {link_id}")
        move_clock(tab, 0)
        tab.click("#wb-more-open")
        move_clock(tab, 2)
        tab.click(f'#wb-more-list [data-proxy-for="{proxied}"]')
        move_clock(tab, 5)
        send(tab, "#wb-ask-go")


def phone_money(tab: Tab) -> None:
    """휴대폰: 취소와 반품 거부를 시트에서 연다."""
    for link_id, proxied in ((7, "wb-cancel"), (14, "wb-return-reject")):
        tab.go(house(link_id), f"집 {link_id}")
        move_clock(tab, 0)
        tab.click("#wb-more-open")
        move_clock(tab, 2)
        tab.click(f'#wb-more-list [data-proxy-for="{proxied}"]')
        if proxied == "wb-cancel":
            tab.pick("#wb-cancel-reason", REASON)
            send(tab, "#wb-cancel-confirm")
        else:
            tab.click(".wb-reject-fill")
            send(tab, "#wb-reject-confirm")
    tab.go(DESK, "목록")
    tab.click(".wb-pick")
    tab.click("#wb-bulk button[data-bs-toggle=modal]")
    send(tab, "#wb-bulk-confirm", ms=4200)
    tab.go(DESK, "다시 목록")
    if tab.visible("#wb-refresh-all-phone").count():
        send(tab, "#wb-refresh-all-phone")


RUNS = [
    *(Run("admin", "pc", act) for act in (empty_boxes, reject_words, answers, order_steps, money_back, attach, many_at_once,
                                          lone_orders, old_payments)),
    *(Run("cs_manager", "pc", act) for act in (reject_words, order_steps, money_back)),
    Run("admin", "tablet", empty_boxes),
    *(Run("admin", "phone", act) for act in (phone_steps, phone_money)),
]
