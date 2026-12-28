"""보내기 · 고객컨펌 창의 끝남 신호(foms:drawing-customer-done)를 Node 로 실제로 돌려 본다.

신호를 받는 화면(영업 '내 할 일')이 있으면 두 창은 알림 · 새로 읽기 · 옮겨 가기를 하지 않고, 아무도 받지 않으면
(도면 작업실) 하던 대로 한다. 신호 파일이 안 실린 때의 동작은 test_drawing_customer_js_behavior.py 가 지킨다.
"""
from __future__ import annotations

import pytest

from tests.domains.test_drawing_customer_js_behavior import (
    CONFIRM_OK, OK_DOM, OK_JS, OK_STAY, OK_TOAST, SELF_SMS_JS, SEND_DOM, SEND_JS, _urls,
)
from tests.support.drawing_customer_js_harness import run_js

SIGNAL_JS = "static/js/foms/drawing-customer-signal.js"
SENT = "홍길동 고객님께 2차 도면을 보냈어요."
SEND_OK = ("route('/api/share/send-alimtalk/501', function () { seeWaiting();"
           " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });\n")

# 신호를 적어 두는 화면. TAKE 면 '내 할 일'처럼 받아서 맡고, 곧바로 창을 닫는다.
WATCH = r"""
const signals = []; const waits = [];
function watch(modalEl) {
  globalThis.seeWaiting = function () { waits.push(modalEl.hasAttribute('data-waiting')); };
  document.addEventListener('foms:drawing-customer-done', function (e) {
    signals.push(Object.assign({ from: e.target.id, waiting: modalEl.hasAttribute('data-waiting') }, e.detail));
    if (!TAKE) return;
    e.preventDefault();
    fire('hidden.bs.modal', e.target);
  });
}
"""
SEND_OUT = ("out({ signals: signals, waits: waits, waitingAfter: root.hasAttribute('data-waiting'), timers: timers,"
            " toastCount: document.body.children.length, disabled: submitBtn.disabled,"
            " err: hidden(errEl) ? '' : errEl.textContent });")


def _send(routes: str, *, take: bool, channel: str = "kakao", override: str = "", hide: bool = False,
          before: str = "", after: str = "", sources: tuple = (SIGNAL_JS, SEND_JS)) -> dict:
    driver = (
        f"const TAKE = {str(take).lower()}; const CHANNEL = {channel!r}; const OVERRIDE = {override!r};"
        f" const SAVE = {str(bool(override)).lower()};\n"
        + before + WATCH + SEND_DOM + "watch(root);\n" + routes
        + "fire('click', submitBtn);\nawait flush();\n"
        + ("fire('hidden.bs.modal', root);\n" if hide else "") + after + SEND_OUT
    )
    return run_js(list(sources), driver)


def _ok(routes: str, *, take: bool) -> dict:
    driver = (
        f"const TAKE = {str(take).lower()}; const STALE_APPROVE_DOM = false; const STALE_VIA_DOM = false;\n"
        + WATCH + OK_DOM + "watch(okRoot);\n" + routes
        + "fire('click', okBtn);\nawait flush();\n"
        + "out({ signals: signals, waits: waits, waitingAfter: okRoot.hasAttribute('data-waiting'),"
        " err: hidden(okErr) ? '' : okErr.textContent, disabled: okBtn.disabled });"
    )
    return run_js([SIGNAL_JS, OK_JS], driver)


def test_send_without_taker_keeps_toast_and_reload():
    r = _send(SEND_OK, take=False)
    assert len(r["signals"]) == 1
    assert r["toastCount"] == 1 and r["timers"] == [1800] and r["reloaded"] == 1


def test_send_with_taker_neither_toasts_nor_reloads():
    """받은 화면이 그 자리에서 창을 닫아도 신호는 한 번만 나가고, 그때는 기다림 표시가 이미 떨어져 있다."""
    r = _send(SEND_OK, take=True)
    assert r["signals"] == [{"from": "dwCustomerSendModal", "waiting": False, "orderId": "77", "dialog": "send",
                             "message": SENT}]
    assert r["toastCount"] == 0 and r["timers"] == [] and r["reloaded"] == 0 and r["href"] == ""


@pytest.mark.parametrize("reply", [
    "return Resp(503, { success: false, data: null, error: 'not_configured' });",
    "return Resp(200, { success: false, data: { sent: false, error: 'balance' }, error: 'balance' });",
    "return Resp(200, { success: false, data: { sent: false, error: 'network' }, error: 'network' });",
    "throw new Error('offline');",
])
def test_waiting_mark_lives_only_while_asking(reply):
    """실패 · 결과 모름이면 창에 글이 남는다 — 신호는 없고, 기다림 표시도 남지 않는다."""
    r = _send("route('/api/share/send-alimtalk/501', function () { seeWaiting(); " + reply + " });\n", take=True)
    assert r["waits"] == [True] and r["waitingAfter"] is False
    assert r["signals"] == [] and r["err"]


def test_waiting_mark_removed_when_link_is_not_made():
    r = _send("", take=True, before="route('/api/share/create/77', function () { seeWaiting();"
              " return Resp(403, { success: false, data: null, error: 'forbidden' }); });\n", hide=True)
    assert r["waits"] == [True] and r["waitingAfter"] is False
    assert r["signals"] == [] and r["reloaded"] == 0  # 바뀐 것이 없으니 닫아도 조용하다


def test_unsure_result_signals_on_close_instead_of_reload():
    routes = "route('/api/share/send-alimtalk/501', function () { throw new Error('offline'); });\n"
    taken = _send(routes, take=True, hide=True)
    assert [s["message"] for s in taken["signals"]] == [""] and taken["reloaded"] == 0
    assert _send(routes, take=False, hide=True)["reloaded"] == 1


def test_phone_save_failure_stays_open_then_signals_on_close():
    """보내기는 됐고 번호 저장만 못 했으면 창에 글을 남긴다 — 닫을 때 알린다."""
    routes = SEND_OK + ("routes.unshift({ match: '/structured/fields', fn: function () { seeWaiting();"
                        " return Resp(409, { success: false, error: 'CONFLICT' }); } });\n")
    still_open = _send(routes, take=True, override="01033334444")
    assert still_open["signals"] == [] and still_open["waits"] == [True, True]
    closed = _send(routes, take=True, override="01033334444", hide=True)
    assert [s["message"] for s in closed["signals"]] == [""] and closed["reloaded"] == 0


def test_self_sms_signals_when_closed():
    still_open = _send("", take=True, channel="mine")
    assert still_open["signals"] == [] and still_open["href"].startswith("sms:01011112222")
    assert still_open["waitingAfter"] is False
    closed = _send("", take=True, channel="mine", hide=True)
    assert [s["message"] for s in closed["signals"]] == ["문자 앱을 열었어요."] and closed["reloaded"] == 0
    assert _send("", take=False, channel="mine", hide=True)["reloaded"] == 1


# PC 처럼 넓은 화면과, 문자를 보여 줄 창 안의 상자(몇 번 열렸는지 센다).
WIDE = "let boxOpened = 0; window.matchMedia = function () { return { matches: true }; };\n"
SMS_BOX = ("const box = makeEl({ cls: ['d-none'] }); const removeCls = box.classList.remove;\n"
           "box.classList.remove = function (c) { boxOpened += 1; removeCls(c); };\n"
           "root._sel['[data-self-sms-box]'] = box;\n")


def test_self_sms_on_pc_does_not_say_the_app_opened():
    """PC 는 문자 앱을 열지 않고 창 안에 문자를 보여 준다 — 닫을 때 알림도 그렇게 말한다."""
    r = _send(SMS_BOX, take=True, channel="mine", hide=True, before=WIDE, sources=(SIGNAL_JS, SEND_JS, SELF_SMS_JS))
    assert [s["message"] for s in r["signals"]] == ["링크를 만들었어요."] and r["href"] == "" and r["reloaded"] == 0


def test_scripts_loaded_twice_act_once():
    """대조군: 묶음 표시가 없으면 링크가 둘 만들어지고 문자 상자도 두 번 채워진다."""
    twice = (SIGNAL_JS, SEND_JS, SELF_SMS_JS) * 2
    r = _send(SMS_BOX, take=True, channel="mine", hide=True, before=WIDE, sources=twice,
              after="signals.push({ boxOpened: boxOpened });\n")
    assert _urls(r) == ["/api/share/create/77"]
    assert len(r["signals"]) == 2 and r["signals"][1] == {"boxOpened": 1}


# 창을 다른 주문 것으로 갈아 끼운다 — 단추 · 글 칸은 새 창의 것이다.
SWAP = r"""
const next = makeEl({ id: 'dwCustomerSendModal', attrs: { 'data-order-id': '88', 'data-has-phone': 'true',
  'data-customer-name': '김가상', 'data-round-label': '1차' } });
const nextBtn = makeEl({}); nextBtn._closest['[data-send-submit]'] = nextBtn;
Object.assign(next._sel, root._sel, { '[data-send-submit]': nextBtn, '[data-send-error]': makeEl({ cls: ['d-none'] }),
  '[data-send-status]': makeEl({ cls: ['d-none'] }) });
next._all = root._all;
route('/api/share/create/88', function () { return Resp(200, { success: true, data: { share_id: 602, token: 't2' } }); });
route('/api/share/send-alimtalk/602', function () { return Resp(200, { success: true, data: { sent: true } }); });
fire('show.bs.modal', next, {});
"""


def test_swapped_modal_sends_for_the_new_order():
    r = _send(SEND_OK, take=True, after=SWAP + "fire('click', nextBtn);\nawait flush();\n")
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-alimtalk/501",
                        "/api/share/create/88", "/api/share/send-alimtalk/602"]
    assert [(s["orderId"], s["message"]) for s in r["signals"]] == [
        ("77", SENT), ("88", "김가상 고객님께 1차 도면을 보냈어요.")]


def test_late_answer_of_old_modal_does_not_unlock_the_new_one():
    """앞 주문의 답이 늦게 실패해도, 보내는 중인 새 창의 단추는 풀리지 않는다(두 통 방지)."""
    routes = ("let answerOld; route('/api/share/send-alimtalk/501', function () {"
              " return new Promise(function (done) { answerOld = done; }); });\n")
    after = SWAP + ("routes.unshift({ match: '/api/share/create/88', fn: function () { return new Promise(function () {}); } });\n"
                    "fire('click', nextBtn);\nawait flush();\nanswerOld(Resp(503, { success: false, error: 'not_configured' }));\nawait flush();\n"
                    "fire('click', nextBtn);\nawait flush();\nsignals.push({ nextLocked: nextBtn.disabled });\n")
    r = _send(routes, take=True, after=after)
    assert _urls(r).count("/api/share/create/88") == 1 and r["signals"] == [{"nextLocked": True}]


def test_ok_without_taker_keeps_toast_and_move():
    r = _ok(CONFIRM_OK, take=False)
    assert len(r["signals"]) == 1 and r["toasts"] == [OK_TOAST] and r["href"] == OK_STAY


def test_ok_with_taker_neither_toasts_nor_moves():
    r = _ok(CONFIRM_OK, take=True)
    assert r["signals"] == [{"from": "dwCustomerOkModal", "waiting": False, "orderId": "77", "dialog": "ok",
                             "message": OK_TOAST}]
    assert r["toasts"] == [] and r["alerts"] == [] and r["href"] == ""


def test_ok_failure_never_signals():
    r = _ok("route('/confirm-drawing-receipt', function () { seeWaiting();"
            " return Resp(403, { success: false, message: '지정된 영업 담당자만' }); });\n", take=True)
    assert r["signals"] == [] and r["waits"] == [True] and r["waitingAfter"] is False
    assert r["disabled"] is False and "지정된 영업 담당자만" in r["err"]
