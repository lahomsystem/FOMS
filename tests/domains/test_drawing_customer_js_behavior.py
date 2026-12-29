"""S2 — 도면 탭 보내기·확정 JS 를 Node 로 실제로 돌려 요청 순서·잠금·이동을 본다(설계서 2026-09-29 §3.6 + Q5).

문자열 존재 단언이 아니라 동작 단언이다: 갈래를 ``if (false)`` 로 꺼도 통과하는 단언은 아무것도 지키지 않는다.
- 보내기: 발송 전 실패(503 등)면 방금 만든 링크를 회수 · network/연결 끊김은 회수 없이 잠금 유지 ·
  벤더 거절은 회수 없이 잠금 해제 · 성공이면 새로고침 · 두 번 눌러도 링크 한 번 · 번호 바꾸기(to_phone·저장).
- 고객 OK(영업): 확정만 부르고 승인은 부르지 않는다 → 도면 탭에 머묾. 승인(생산으로 넘기기)은 도면팀의 바 단추 · ALREADY_TRANSITIONED 는 성공.
- 수정요청 출처 extras · 요청 고치기 본문 · PC 긴급 호출 · 전달 취소 [그래도 취소].
"""

from __future__ import annotations

import pytest

from tests.support.drawing_customer_js_harness import run_js

SEND_JS = "static/js/foms/drawing-customer-send.js"
OK_JS = "static/js/foms/drawing-customer-ok.js"
EDIT_JS = "static/js/foms/drawing-revision-edit.js"
URGENT_JS = "static/js/foms/drawing-urgent-call-pc.js"
SELF_SMS_JS = "static/js/foms/drawing-customer-send-self-sms.js"

# 보내기 시트 가짜 DOM — 채널·번호 바꾸기는 driver 앞에서 CHANNEL·OVERRIDE·SAVE 로 정한다.
SEND_DOM = r"""
const root = makeEl({ id: 'dwCustomerSendModal', attrs: {
  'data-order-id': '77', 'data-round-label': '2차', 'data-customer-name': '홍길동', 'data-has-phone': 'true',
  'data-sent-text': '', 'data-doc-label-drawing': '도면', 'data-doc-label-bundle': '도면·계약서',
  'data-bundle-both-template': 'false', 'data-structured-updated-at': '2026-09-29 10:11:12' } });
const submitBtn = makeEl({ attrs: { 'data-send-submit': '' } });
submitBtn._closest['[data-send-submit]'] = submitBtn;
const errEl = makeEl({ cls: ['d-none'] });
const statusEl = makeEl({ cls: ['d-none'] });
const phoneBox = makeEl({ cls: OVERRIDE ? [] : ['d-none'] });
const phoneInput = makeEl({ id: 'dw-send-phone', value: OVERRIDE || '' });
const saveBox = makeEl({ checked: !!SAVE });
const kindDrawing = makeEl({ value: 'drawing', checked: true });
const channelEl = makeEl({ value: CHANNEL, checked: true });
Object.assign(root._sel, {
  '[data-send-submit]': submitBtn, '[data-send-error]': errEl, '[data-send-status]': statusEl,
  '[data-send-preview]': makeEl({}), '[data-send-nophone]': makeEl({ cls: ['d-none'] }),
  '[data-send-again]': makeEl({ cls: ['d-none'] }), '[data-send-again-text]': makeEl({}),
  '[data-send-phone-edit]': phoneBox, '#dw-send-phone': phoneInput, '#dw-send-save-phone': saveBox,
  '#dw-send-kind-drawing': kindDrawing, '#dw-send-channel-kakao': makeEl({}),
  'input[name="dw-send-kind"]:checked': kindDrawing, 'input[name="dw-send-channel"]:checked': channelEl,
});
root._all['input[name="dw-send-kind"], input[name="dw-send-channel"]'] = [kindDrawing, channelEl];
route('/api/share/create/77', function () {
  return Resp(200, { success: true, data: { share_id: 501, token: 'tok-secret', url: 'https://x/s/tok',
    to_phone: '01011112222', sms_text: '링크 tok' }, error: null });
});
route('/api/share/revoke/', function () { return Resp(200, { success: true, data: {}, error: null }); });
route('/structured/fields', function () { return Resp(200, { success: true }); });
document.body = makeEl({});
const timers = [];
globalThis.setTimeout = function (fn, ms) { timers.push(ms); fn(); return 0; };  // 새로고침 지연을 바로 돌린다
loadSources();
fire('show.bs.modal', root, { relatedTarget: makeEl({ attrs: { 'data-customer-send-mode': 'first' } }) });
"""


def _send(send_route: str, *, channel: str = "kakao", override: str = "", save: bool = False, clicks: int = 1,
          create_route: str = "", then_hide: bool = False) -> dict:
    driver = (
        f"const CHANNEL = {channel!r}; const OVERRIDE = {override!r}; const SAVE = {str(save).lower()};\n"
        + (create_route + "\n" if create_route else "")
        + SEND_DOM
        + send_route
        + "\nfor (let i = 0; i < " + str(clicks) + "; i += 1) fire('click', submitBtn);\nawait flush();\n"
        + "const disabledBeforeHide = submitBtn.disabled;\n"
        + ("fire('hidden.bs.modal', root);\n" if then_hide else "")
        + "out({ err: hidden(errEl) ? '' : errEl.textContent, status: hidden(statusEl) ? '' : statusEl.textContent,"
        + " disabled: disabledBeforeHide, timers: timers,"
        + " toast: document.body.children.map(function (w) { return w.children.map(function (c) { return c.textContent; }).join(''); }) });"
    )
    return run_js([SEND_JS], driver)


def _urls(result: dict) -> list[str]:
    return [c["url"] for c in result["calls"]]


def test_send_never_asks_for_split():
    """상담 먼저 '따로따로'는 뺐다(사용자 2026-10-24) — 도면+계약서도 한 글(버튼 둘)로만 간다."""
    r = _send("root._sel['#dw-send-kind-bundle-split'] = makeEl({ value: 'bundle', checked: true });\n"
              "route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });")
    assert r["calls"][1]["body"] == {"token": "tok-secret", "source_screen": "drawing_tab"}


def test_send_success_reloads_with_drawing_tab_marker():
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });")
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-alimtalk/501"]
    send_body = r["calls"][1]["body"]
    assert send_body == {"token": "tok-secret", "source_screen": "drawing_tab"}  # to_phone 은 바꿨을 때만
    assert r["calls"][0]["body"] == {"kind": "drawing"}
    assert r["reloaded"] == 1 and r["disabled"] is True
    # 보냈다는 알림을 화면에 띄우고, 읽을 틈(1.8초)을 둔 뒤 새로고침한다.
    assert r["toast"] == ["✓ 알림톡 발송 완료 — 홍길동 고객님께 2차 도면을 보냈어요."]
    assert r["timers"] == [1800]
    assert r["storageWrites"] == []  # 토큰 원문을 저장소에 쓰지 않는다


@pytest.mark.parametrize("status,code", [(503, "not_configured"), (400, "no_valid_phone"), (409, "duplicate_send"),
                                         (410, "share_revoked"), (404, "share_not_found")])
def test_pre_send_failure_revokes_fresh_link_and_unlocks(status, code):
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              f" return Resp({status}, {{ success: false, data: null, error: '{code}' }}); }});")
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-alimtalk/501", "/api/share/revoke/501"]
    assert r["disabled"] is False and r["reloaded"] == 0
    assert r["err"].startswith("알림톡을 보내지 못했어요")


def test_network_error_code_keeps_lock_without_revoke():
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: false, data: { sent: false, error: 'network' }, error: 'network' }); });")
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-alimtalk/501"]  # 회수 없음
    assert r["disabled"] is True and "확실하지 않아요" in r["err"]


def test_connection_drop_keeps_lock_without_revoke():
    r = _send("route('/api/share/send-alimtalk/501', function () { throw new Error('offline'); });")
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-alimtalk/501"]
    assert r["disabled"] is True and "확실하지 않아요" in r["err"] and r["reloaded"] == 0


def test_unknown_vendor_error_keeps_lock_like_network():
    """'unknown'(벤더 예외를 분류 못 함)은 접수됐는지 모른다 — 잠금 유지 · 회수 없음 · 닫으면 새로고침(두 통 방지)."""
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: false, data: { sent: false, error: 'unknown' }, error: 'unknown' }); });",
              then_hide=True)
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-alimtalk/501"]
    assert r["disabled"] is True and "확실하지 않아요" in r["err"] and r["reloaded"] == 1


@pytest.mark.parametrize("code,text", [("template_mismatch", "템플릿"), ("length_exceeded", "1,000자")])
def test_vendor_reject_codes_have_korean_labels(code, text):
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              f" return Resp(200, {{ success: false, data: {{ sent: false, error: '{code}' }}, error: '{code}' }}); }});")
    assert r["disabled"] is False and text in r["err"] and code not in r["err"]


def test_create_connection_drop_is_unsure_and_reloads_on_close():
    """링크 만들기 요청이 끊기면 서버엔 링크가 생겼을 수 있다 — '확실하지 않아요' + 잠금 + 닫으면 새로고침."""
    r = _send("", create_route="route('/api/share/create/77', function () { throw new Error('offline'); });",
              then_hide=True)
    assert _urls(r) == ["/api/share/create/77"]
    assert "만들었는지 확실하지 않아요" in r["err"] and r["disabled"] is True and r["reloaded"] == 1


def test_create_server_reject_unlocks_without_reload():
    """대조군: 서버가 만들기를 거절(403 등)하면 링크가 없다 — 잠금 풀고 새로고침도 안 한다."""
    r = _send("", create_route="route('/api/share/create/77', function () {"
              " return Resp(403, { success: false, data: null, error: 'forbidden' }); });", then_hide=True)
    assert r["disabled"] is False and "링크를 만들지 못했어요" in r["err"] and r["reloaded"] == 0


def test_vendor_reject_unlocks_without_revoke():
    r = _send("route('/api/share/send-sms/501', function () {"
              " return Resp(200, { success: false, data: { sent: false, error: 'balance' }, error: 'balance' }); });",
              channel="company")
    assert _urls(r) == ["/api/share/create/77", "/api/share/send-sms/501"]
    assert r["disabled"] is False and "접수되지 않았어요" in r["err"] and "잔액" in r["err"]


def test_double_click_creates_one_link():
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });", clicks=3)
    assert _urls(r).count("/api/share/create/77") == 1


def test_changed_number_goes_to_this_send_only_and_saves_when_checked():
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });",
              override="010-3333-4444", save=True)
    assert r["calls"][1]["body"]["to_phone"] == "01033334444"
    patch = r["calls"][2]
    assert patch["method"] == "PATCH" and patch["url"] == "/api/orders/77/structured/fields"
    # 기존 번호 형식(하이픈)으로 저장 · 먼저 열어 둔 다른 저장과 겹치면 서버가 409 로 막게 X-If-Match 를 싣는다.
    assert patch["body"] == {"field": "parties.customer.phone", "value": "010-3333-4444"}
    assert patch["headers"].get("X-If-Match") == "2026-09-29 10:11:12"
    assert r["reloaded"] == 1


def test_save_phone_conflict_explains_and_keeps_sent_result():
    """주문이 그새 바뀌었으면(409 CONFLICT) 발송은 그대로 두고 '주문 번호 저장은 못 했어요' 를 알린다."""
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });"
              "routes.unshift({ match: '/structured/fields', fn: function () {"
              " return Resp(409, { success: false, error: 'CONFLICT' }); } });",
              override="01033334444", save=True)
    assert "주문 번호 저장은 못 했어요" in r["status"] and "다른 곳에서 먼저 바뀌었어요" in r["status"]
    assert r["reloaded"] == 0


def test_changed_number_without_save_does_not_patch_order():
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(200, { success: true, data: { sent: true, error: null }, error: null }); });",
              override="010-3333-4444", save=False)
    assert all(c["method"] != "PATCH" for c in r["calls"])


def test_invalid_phone_400_revokes_and_bad_input_never_creates():
    r = _send("route('/api/share/send-alimtalk/501', function () {"
              " return Resp(400, { success: false, data: null, error: 'INVALID_PHONE' }); });", override="01099998888")
    assert _urls(r)[-1] == "/api/share/revoke/501" and "수신 번호" in r["err"]
    bad = _send("", override="12-34")
    assert bad["calls"] == [] and "수신 번호" in bad["err"]


def test_self_sms_opens_sms_app_with_server_text():
    r = _send("", channel="mine")
    assert _urls(r) == ["/api/share/create/77"]
    assert r["href"].startswith("sms:01011112222?body=")
    assert "기록되지 않아요" in r["status"]


def test_self_sms_on_pc_shows_text_box_instead_of_sms_app():
    """PC 폭이면 문자 앱으로 넘기지 않고 창 안에 문자 내용·복사·문자 앱 열기를 보여 준다(2026-10-25)."""
    driver = (
        "const CHANNEL = 'mine'; const OVERRIDE = ''; const SAVE = false;\n"
        "window.matchMedia = function () { return { matches: true }; };\n"
        + SEND_DOM
        + "const box = makeEl({ cls: ['d-none'] }); const toEl = makeEl({}); const textEl = makeEl({ id: 'dw-self-sms-text' });\n"
        "const openEl = makeEl({});\n"
        "Object.assign(root._sel, { '[data-self-sms-box]': box, '[data-self-sms-to]': toEl,"
        " '#dw-self-sms-text': textEl, '[data-self-sms-open]': openEl });\n"
        "fire('click', submitBtn);\nawait flush();\n"
        "out({ href: window.location.href, boxHidden: hidden(box), to: toEl.textContent, text: textEl.value,"
        " open: openEl.getAttribute('href'), status: statusEl.textContent });"
    )
    r = run_js([SEND_JS, SELF_SMS_JS], driver)
    assert r["href"] == ""
    assert r["boxHidden"] is False and r["to"] == "01011112222" and r["text"] == "링크 tok"
    assert r["open"].startswith("sms:01011112222?body=")
    assert "휴대폰으로 보내 주세요" in r["status"]


# --------------------------------------------------------------------------- 고객 OK · 승인

OK_DOM = r"""
const okRoot = makeEl({ id: 'dwCustomerOkModal', attrs: { 'data-order-id': '77', 'data-round-label': '2차',
  'data-mode': 'customer' } });
const okBtn = makeEl({});
okBtn._closest['[data-ok-submit]'] = okBtn;
const okErr = makeEl({ cls: ['d-none'] });
Object.assign(okRoot._sel, { '[data-ok-submit]': okBtn, '[data-ok-error]': okErr, '[data-ok-title]': makeEl({}),
  '[data-ok-lead]': makeEl({}), '#dw-ok-note': makeEl({ value: ' 이대로 해 주세요 ' }) });
if (STALE_VIA_DOM) {
  // 옛 화면이 캐시에 남은 경우 — 경로 라디오가 있어도 JS 는 읽지 않는다(경로 칸은 뺐다, 2026-12-15 사장님).
  okRoot._sel['input[name="dw-ok-via"]:checked'] = makeEl({ value: 'kakao' });
}
if (STALE_APPROVE_DOM) {
  // 옛 화면이 캐시에 남은 경우 — '확정한 뒤: 생산으로' 라디오와 data-can-approve 가 있어도 JS 는 읽지 않는다.
  okRoot.setAttribute('data-can-approve', 'true');
  okRoot._sel['input[name="dw-ok-after"]:checked'] = makeEl({ value: 'approve', checked: true });
  okRoot._sel['#dw-ok-after-approve'] = makeEl({});
  okRoot._sel['[data-ok-approve-warning]'] = makeEl({});
}
loadSources();
fire('show.bs.modal', okRoot, { relatedTarget: makeEl({ attrs: { 'data-customer-ok-mode': 'customer' } }) });
okRoot._sel['#dw-ok-note'].value = ' 이대로 해 주세요 ';
"""

OK_TOAST = "고객컨펌을 마쳤어요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요."
OK_STAY = "/erp/drawing-workbench/77?tab=timeline"


def _ok(confirm_route: str, approve_route: str = "", *, stale_approve_dom: bool = False,
        stale_via_dom: bool = False) -> dict:
    driver = (
        f"const STALE_APPROVE_DOM = {str(stale_approve_dom).lower()};\n"
        f"const STALE_VIA_DOM = {str(stale_via_dom).lower()};\n" + OK_DOM
        + confirm_route + approve_route
        + "\nfire('click', okBtn);\nawait flush();\n"
        + "out({ err: hidden(okErr) ? '' : okErr.textContent, disabled: okBtn.disabled });"
    )
    return run_js([OK_JS], driver)


CONFIRM_OK = ("route('/confirm-drawing-receipt', function () {"
              " return Resp(200, { success: true, message: '확정', new_stage: 'CONFIRM', stage_moved: true }); });")


def test_ok_confirm_only_then_stay_on_drawing_tab():
    """영업의 고객 OK 는 확정(confirm-drawing-receipt)만 부른다 — quest/approve 는 도면팀이 바에서 따로 한다(2026-12-15)."""
    r = _ok(CONFIRM_OK, "route('/quest/approve', function () {"
            " return Resp(200, { success: true, all_approved: true, auto_transitioned: true, next_stage: '생산' }); });")
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]
    assert r["calls"][0]["body"] == {"customer_ok": True, "customer_ok_note": "이대로 해 주세요"}
    assert r["href"] == OK_STAY
    assert r["toasts"] == [OK_TOAST]
    assert r["alerts"] == []


def test_ok_ignores_stale_approve_radio_and_attribute():
    """대조군 — 옛 화면 조각(data-can-approve · '확정한 뒤' 라디오)이 남아 있어도 승인을 부르지 않는다."""
    r = _ok(CONFIRM_OK, stale_approve_dom=True)
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]
    assert r["toasts"] == [OK_TOAST] and r["href"] == OK_STAY


def test_ok_never_sends_confirm_route_even_if_old_radio_left():
    """확인 경로(카톡 등)는 받지 않는다 — 옛 라디오가 남아 있어도 본문에 customer_ok_via 가 없다(2026-12-15 사장님)."""
    r = _ok(CONFIRM_OK, stale_via_dom=True)
    assert "customer_ok_via" not in r["calls"][0]["body"]
    assert r["calls"][0]["body"]["customer_ok_note"] == "이대로 해 주세요"


def test_ok_toast_is_fixed_text_not_server_message():
    """토스트 글은 늘 같다 — 서버가 준 message 나 생산 이동 글(생산으로 넘겼어요)을 섞지 않는다."""
    r = _ok("route('/confirm-drawing-receipt', function () {"
            " return Resp(200, { success: true, message: '도면을 확정했어요', new_stage: 'CONFIRM', stage_moved: true }); });")
    assert r["toasts"] == [OK_TOAST]
    assert not any("생산으로 넘겼어요" in t for t in r["toasts"])


def test_ok_approve_not_called_when_stage_did_not_move_to_confirm():
    r = _ok("route('/confirm-drawing-receipt', function () {"
            " return Resp(200, { success: true, new_stage: 'PRODUCTION', stage_moved: false }); });")
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]


def test_ok_confirm_failure_changes_nothing():
    r = _ok("route('/confirm-drawing-receipt', function () {"
            " return Resp(403, { success: false, message: '지정된 영업 담당자만' }); });")
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]
    assert r["href"] == "" and r["disabled"] is False and "지정된 영업 담당자만" in r["err"]
    assert r["toasts"] == []


LEFT_AS_IS = "return Resp(409, { success: false, message: '넘기지 않고 그대로 두었습니다.', left_as_is: true }); });"


def test_closing_the_hold_question_is_not_a_failure():
    """보류 물음 창을 그냥 닫은 것은 실패가 아니다. 단추만 다시 풀린다."""
    r = _ok("route('/confirm-drawing-receipt', function () { " + LEFT_AS_IS)
    assert (r["err"], r["disabled"], r["href"], r["toasts"]) == ("", False, "", [])


def test_ok_already_transitioned_reply_is_never_asked_for():
    """승인을 부르지 않으니 ALREADY_TRANSITIONED 를 받을 일이 없다 — 알림창 없이 확정 토스트만."""
    r = _ok(CONFIRM_OK, "route('/quest/approve', function () {"
            " return Resp(409, { success: false, code: 'ALREADY_TRANSITIONED', message: '이미' }); });")
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]
    assert r["alerts"] == [] and r["toasts"] == [OK_TOAST]


def test_ok_approve_failure_alert_is_gone_and_still_stays():
    """옛 '도면은 확정했어요. 고객 컨펌은 못 했어요' 알림창이 없다 — 승인 실패가 있을 수 없어서다."""
    r = _ok(CONFIRM_OK, "route('/quest/approve', function () {"
            " return Resp(403, { success: false, message: '권한 없음' }); });")
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]
    assert r["alerts"] == []
    assert r["href"] == OK_STAY


def test_ok_team_mode_quest_does_not_report_missing_teams():
    """팀 모드 quest 라도 확정 창은 '남은 팀' 을 말하지 않는다 — 승인은 도면팀 바에서 한다."""
    r = _ok(CONFIRM_OK, "route('/quest/approve', function () {"
            " return Resp(200, { success: true, all_approved: false, missing_teams: ['CS'], auto_transitioned: false,"
            " next_stage: null }); });")
    assert _urls(r) == ["/api/orders/77/confirm-drawing-receipt"]
    assert not any("남은 팀" in t for t in r["toasts"]) and r["toasts"] == [OK_TOAST]


BAR_DRIVER = (
    "window.__confirmAnswer = {answer};\nloadSources();\n"
    "{route}\n"
    "const b = makeEl({{ attrs: {{ 'data-order-id': '77' }} }}); b._closest['[data-customer-approve]'] = b;\n"
    "fire('click', b); await flush(); out({{ disabled: b.disabled }});"
)
BAR_APPROVE_OK = ("route('/quest/approve', function () { return Resp(200, { success: true, auto_transitioned: true,"
                  " next_stage: '생산' }); });")
BAR_CONFIRM_TEXT = "CONFIRM:최종 도면을 다 올렸나요? 생산으로 넘기면 영업 담당에게 알림이 가요."


@pytest.mark.parametrize("answer,expect_call", [(True, True), (False, False)])
def test_bar_approve_asks_first(answer, expect_call):
    r = run_js([OK_JS], BAR_DRIVER.format(answer=str(answer).lower(), route=BAR_APPROVE_OK))
    assert (_urls(r) == ["/api/orders/77/quest/approve"]) is expect_call
    assert r["alerts"] == [BAR_CONFIRM_TEXT]
    if expect_call:
        assert r["href"] == OK_STAY and any("생산으로 넘겼어요" in t for t in r["toasts"])
    else:
        assert r["href"] == ""


def test_bar_approve_failure_says_could_not_hand_over_and_unlocks():
    r = run_js([OK_JS], BAR_DRIVER.format(answer="true", route=(
        "route('/quest/approve', function () { return Resp(403, { success: false, message: '권한 없음' }); });")))
    assert r["alerts"] == [BAR_CONFIRM_TEXT, "생산으로 넘기지 못했어요 — 권한 없음"]
    assert r["disabled"] is False and r["href"] == ""


def test_bar_approve_already_transitioned_counts_as_success():
    r = run_js([OK_JS], BAR_DRIVER.format(answer="true", route=(
        "route('/quest/approve', function () {"
        " return Resp(409, { success: false, code: 'ALREADY_TRANSITIONED', message: '이미' }); });")))
    assert r["alerts"] == [BAR_CONFIRM_TEXT]
    assert any("이미 생산으로 넘어갔어요" in t for t in r["toasts"]) and r["href"] == OK_STAY


def test_bar_approve_team_mode_quest_reports_missing_teams():
    r = run_js([OK_JS], BAR_DRIVER.format(answer="true", route=(
        "route('/quest/approve', function () {"
        " return Resp(200, { success: true, all_approved: false, missing_teams: ['CS'], auto_transitioned: false,"
        " next_stage: null }); });")))
    assert any("남은 팀: CS" in t for t in r["toasts"]) and r["href"] == OK_STAY


@pytest.mark.parametrize("source,via", [("customer", "kakao"), ("sales", ""), ("", "")])
def test_revision_extras_always_empty(source, via):
    """수정요청은 출처를 나누지 않는다 — 옛 라디오가 남아 있어도 extras 는 늘 빈 객체(본문에 source 안 실음)."""
    driver = (
        "const rev = makeEl({ id: 'dwRevisionModal' });\n"
        + (f"rev._sel['input[name=\"dw-revision-source\"]:checked'] = makeEl({{ value: {source!r} }});\n" if source else "")
        + (f"rev._sel['input[name=\"dw-revision-via\"]:checked'] = makeEl({{ value: {via!r} }});\n" if via else "")
        + "loadSources(); out({ extras: window.fomsDrawingRevisionExtras() });"
    )
    assert run_js([OK_JS], driver)["extras"] == {}


# --------------------------------------------------------------------------- 생산으로 넘기기 확인 창(시안 Handover)

HANDOVER_DRIVER = (
    "loadSources();\n"
    "const hv = makeEl({{ id: 'dwHandoverModal', attrs: {{ 'data-order-id': '77' }} }});\n"
    "const go = makeEl({{}}); go._closest['[data-handover-submit]'] = go;\n"
    "const herr = makeEl({{ cls: ['d-none'] }});\n"
    "Object.assign(hv._sel, {{ '[data-handover-submit]': go, '[data-handover-error]': herr }});\n"
    "{route}\n"
    "const b = makeEl({{ attrs: {{ 'data-order-id': '77' }}, disabled: {bar_disabled} }});"
    " b._closest['[data-customer-approve]'] = b;\n"
    "fire('click', b); await flush();\n"
    "{after}\n"
    "out({{ err: hidden(herr) ? '' : herr.textContent, goDisabled: go.disabled }});"
)


def _handover(route: str = "", *, submit: bool = True, bar_disabled: bool = False) -> dict:
    after = "fire('click', go); await flush();" if submit else ""
    return run_js([OK_JS], HANDOVER_DRIVER.format(route=route, after=after,
                                                  bar_disabled=str(bar_disabled).lower()))


def test_handover_button_opens_confirm_modal_instead_of_browser_confirm():
    """확인 창이 있으면 [생산으로 넘기기]는 그 창을 연다 — 브라우저 confirm 을 띄우지 않고, 아직 아무것도 부르지 않는다."""
    r = _handover(BAR_APPROVE_OK, submit=False)
    assert ["show", "dwHandoverModal"] in r["modalOps"]
    assert r["alerts"] == [] and _urls(r) == []


def test_handover_modal_submit_moves_to_production_and_stays():
    r = _handover(BAR_APPROVE_OK)
    assert _urls(r) == ["/api/orders/77/quest/approve"]
    assert r["href"] == OK_STAY and any("생산으로 넘겼어요" in t for t in r["toasts"])
    assert r["alerts"] == []


def test_handover_pending_409_shows_server_reason_as_is():
    """최종 도면이 덜 올라왔으면(409 FINAL_DRAWING_PENDING) 서버 글을 그대로 보이고 단추를 다시 켠다."""
    msg = "최종 도면을 아직 다 올리지 않았어요. 남은 2장을 올린 뒤에 넘겨 주세요."
    r = _handover("route('/quest/approve', function () {"
                  f" return Resp(409, {{ success: false, code: 'FINAL_DRAWING_PENDING', message: '{msg}' }}); }});")
    assert r["err"] == msg
    assert r["goDisabled"] is False and r["href"] == "" and r["toasts"] == []


def test_handover_other_failure_says_could_not_hand_over():
    r = _handover("route('/quest/approve', function () { return Resp(403, { success: false, message: '권한 없음' }); });")
    assert r["err"] == "생산으로 넘기지 못했어요 — 권한 없음" and r["href"] == ""


def test_closing_the_hold_question_leaves_the_handover_alone():
    r = _handover("route('/quest/approve', function () { " + LEFT_AS_IS)
    assert (r["err"], r["goDisabled"], r["href"], r["alerts"]) == ("", False, "", [])
    r = run_js([OK_JS], BAR_DRIVER.format(answer="true", route="route('/quest/approve', function () { " + LEFT_AS_IS))
    assert (r["alerts"], r["disabled"], r["href"]) == ([BAR_CONFIRM_TEXT], False, "")


def test_disabled_handover_button_does_nothing():
    """대조군 — 꺼진 [생산으로 넘기기](최종 도면 기다림)는 창도 confirm 도 부르지 않는다."""
    r = _handover(BAR_APPROVE_OK, submit=False, bar_disabled=True)
    assert r["modalOps"] == [] and r["alerts"] == [] and _urls(r) == []


def test_bar_pending_409_without_modal_alerts_server_reason():
    """확인 창이 없는 화면(휴대폰 등)에서도 409 FINAL_DRAWING_PENDING 은 서버 글 그대로 알린다."""
    msg = "최종 도면을 아직 올리지 않았어요. 최종 도면을 올린 뒤에 넘겨 주세요."
    r = run_js([OK_JS], BAR_DRIVER.format(answer="true", route=(
        "route('/quest/approve', function () {"
        f" return Resp(409, {{ success: false, code: 'FINAL_DRAWING_PENDING', message: '{msg}' }}); }});")))
    assert r["alerts"] == [BAR_CONFIRM_TEXT, msg]
    assert r["disabled"] is False and r["href"] == ""
