"""시공 · 생산 화면 사진 올리기를 진짜 크롬으로 잰다(완료 창 · 시공 대시보드 · 도면 수정 요청 · 불량 알리기 ·
AS 처리 완료 · 재시공 접수) — 줄이기 샛길을 끼워 넣는 음성 대조도 여기 있다. 도우미는 _upload_screen_harness.py.
"""
from __future__ import annotations

import re

import pytest

from tests.domains._upload_screen_harness import (  # noqa: F401 — browser · photos 는 fixture
    TPL,
    _DIRECT,
    _DIRECT_IDS,
    _R2,
    _R2_IDS,
    _UP,
    _cfg,
    _check,
    _pick,
    _render,
    _run_screen,
    _strip_jinja_comment,
    browser,
    photos,
)


# ── ① 시공 완료 준비 시트(complete-gate) — 시공 목록의 [시공 완료] 단추로 연다 ──
_GATE_INSERT = "    window.fomsUploadOrderAttachmentsBatch({\n      orderId: orderId,"


def _gate_screen(browser, files, direct, replacements=()):
    sheet = _strip_jinja_comment((TPL / "construction/partials/complete_gate_sheet.html").read_text(encoding="utf-8"))
    body = (_cfg(direct) + '<button type="button" class="erp-construction-action" id="open-gate" data-order-id="5" '
            'data-action="openCompleteGate">시공 완료</button>' + sheet)

    def drive(page):
        page.click("#open-gate")
        _pick(page, 'label:has([data-foms-cgate-input="after"]) .foms-cgate-upload__btn', files)

    api = [
        ("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {"construction": {"evidence": {}}}}),
        ("POST", r"/construction/evidence$", {"success": True, "data": {"data": {}}}),
    ]
    scripts = [_UP, ("construction/dashboard.js", False), ("construction/foms-complete-gate.js", True)]
    return _run_screen(browser, body, scripts, drive, api=api, replacements=replacements, expect=len(files))


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_complete_gate_sheet(browser, photos, direct) -> None:
    _check(_gate_screen(browser, photos, direct))


# ── ② 시공 대시보드 — 폰 '사진 다시 올리기' · PC 시공 완료 창(executeBatchUpload) ──
def _dashboard_body(direct) -> str:
    lines = (TPL / "construction/partials/modals.html").read_text(encoding="utf-8").splitlines()
    modals = "\n".join(lines[25:96])
    assert "erpConstructionCompleteModal" in modals and "erpConstructionReuploadModal" in modals
    return (_cfg(direct) + '<button type="button" class="erp-construction-action" id="btn-reupload" data-order-id="5" '
            'data-action="reuploadConstructionPhotos">사진 다시 올리기</button>'
            '<button type="button" class="erp-construction-action" id="btn-complete" data-order-id="5" '
            'data-action="completeConstruction">시공 완료</button>' + modals)


_DASH_API = [("POST", r"/construction/complete$", {"success": True, "data": {}})]


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_dashboard_phone_reupload(browser, photos, direct) -> None:
    def drive(page):
        page.click("#btn-reupload")
        page.set_input_files("#erp-cons-reupload-input", photos)
        page.click("#erp-cons-reupload-btn", force=True)

    _check(_run_screen(browser, _dashboard_body(direct), [_UP, ("construction/dashboard.js", False)], drive, api=_DASH_API))


def test_phone_reupload_keeps_customer_signature(browser, photos) -> None:
    """[사진 다시 올리기]는 옛 사진만 지우고 고객 서명은 남긴다(2026-12-22)."""
    deleted: list[str] = []

    def drive(page):
        page.on("request", lambda r: deleted.append(r.url.rsplit("/", 1)[1]) if r.method == "DELETE" else None)
        page.click("#btn-reupload")
        page.set_input_files("#erp-cons-reupload-input", photos)
        page.click("#erp-cons-reupload-btn", force=True)

    rows = [{"id": 11, "can_delete": True, "is_signature": False}, {"id": 12, "can_delete": True, "is_signature": True},
            {"id": 13, "can_delete": True}]
    api = [("GET", r"/api/orders/5/attachments$", {"success": True, "attachments": rows})]
    _check(_run_screen(browser, _dashboard_body(True), [_UP, ("construction/dashboard.js", False)], drive, api=api))
    assert sorted(deleted) == ["11", "13"]


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_dashboard_pc_complete_modal(browser, photos, direct) -> None:
    def drive(page):
        page.click("#btn-complete")
        page.set_input_files("#erp-cons-complete-input", photos)
        page.click("#erp-cons-complete-btn", force=True)

    _check(_run_screen(browser, _dashboard_body(direct), [_UP, ("construction/dashboard.js", False)], drive, api=_DASH_API))


# ── ③ 생산 화면 도면 수정 요청 사진(drawing-request) — 크게 보기 아래 [도면 수정 요청] → [사진 올리기] ──
def _drawing_request_screen(browser, files, replacements=()):
    # 줄 번호 말고 표식으로 자른다 — 창 여는 줄(id="foms-part-request-modal")부터 처음 나오는 맨 앞 '</div>' 까지.
    # 펜 기록 줄({% if flag_pen_record %} … {% endif %})은 스위치 꺼짐 꼴로 뺀다(2026-12-19 §6-4 — 줄이 밀려 깨졌던 자리).
    text = (TPL / "production/partials/home_parts_overlays.html").read_text(encoding="utf-8")
    overlay = re.search(r'^<div id="foms-part-request-modal".*?^</div>$', text, re.S | re.M).group(0)
    overlay = re.sub(r"\{% if flag_pen_record %\}.*?\{% endif %\}", "", overlay, flags=re.S).replace("{{ no_tr() }}", "")
    assert "{%" not in overlay and "{#" not in overlay
    assert "data-pp-rq " in overlay and "data-pp-rq-send" in overlay
    body = ('<div data-foms-prod-home><div data-pp-card data-order-id="5" data-no="1">'
            "<span data-pp-req data-pp-req-opts='[{\"no\":1,\"sheet_id\":1}]'></span></div>"
            '<button type="button" class="pp-vreq" data-pp-v-req>도면 수정 요청</button>' + overlay + "</div>")
    # 크게 보기(parts-board)가 지금 보고 있는 장 카드를 알려 준다 — 그 파일 몫만 흉내 낸다.
    pre = "window.FomsPartsBoard = { current: function () { return document.querySelector('[data-pp-card]'); } };"

    def drive(page):
        page.click("[data-pp-v-req]")
        page.wait_for_selector("[data-pp-rq-add]", state="visible", timeout=10000)
        _pick(page, "[data-pp-rq-add]", files)

    api = [("POST", r"/production/drawing-request/photo$", {"success": True, "data": {"file": {"key": "k", "filename": "a.jpg"}}})]
    return _run_screen(browser, body, [_UP, ("production/foms-production-drawing-request.js", True)], drive, api=api,
                       replacements=replacements, pre_js=pre, expect=len(files))


def test_production_drawing_request_photo(browser, photos) -> None:
    _check(_drawing_request_screen(browser, photos))


# ── 태블릿 생산 [검수 사진] 올리기 창(foms-production-inspect-upload · -photos) ──
def test_production_inspect_photo(browser, photos) -> None:
    text = (TPL / "production/partials/home_parts_overlays.html").read_text(encoding="utf-8")
    window = re.search(r"^<div[^>]*data-pp-insp-up[ >].*?^</div>$", text, re.S | re.M).group(0)
    assert "{%" not in window and "data-pp-insp-save" in window
    state = '{"photos":[],"made":false,"can_add":true,"admin":false}'
    body = ('<div data-foms-prod-home><div data-pp-card data-order-id="5" data-key="k1" data-no="1" data-state="need">'
            f"<div class='pp-insp' data-pp-insp='{state}'></div></div>" + window + "</div>")
    # 창 머리의 도면 줄은 확인 창 스크립트(parts-modal)가 그린다 — 그 몫만 흉내 낸다.
    pre = "window.FomsPartsModal = { listItem: function () { return document.createElement('li'); } };"

    def drive(page):
        page.click("[data-pp-insp-add]")
        page.set_input_files('[data-pp-insp-up] [data-pp-insp-file="gal"]', photos)
        page.click("[data-pp-insp-save]")

    photo = {"id": 1, "url": "/x.jpg", "thumb": "/x.jpg", "mid": "/x.jpg", "by": "가", "at": "12/28 10:00"}
    api = [("GET", r"/production/inspect-photos", {"success": True, "data": {"photos": []}}),
           ("POST", r"/production/inspect-photos$", {"success": True, "data": {"photo": photo}})]
    scripts = [_UP, ("production/foms-production-inspect-upload.js", False), ("production/foms-production-inspect-photos.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api, pre_js=pre))


# ── ④ 생산 불량 알리기(defect-report) — 사진 칸이 한 장만 받는다 ──────────
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_production_defect_report_photo(browser, photos, r2) -> None:
    sheet = _render("production/partials/defect_report_sheet.html", defect_reasons=["찍힘"])
    assert "multiple" not in re.search(r"<input[^>]*data-foms-defect-report-file[^>]*>", sheet).group(0)
    body = ('<div data-foms-prod-sheet-page data-order-id="5"><button type="button" id="open" data-foms-defect-open>불량</button></div>'
            + sheet)

    def drive(page):
        page.click("#open")
        page.click("[data-foms-defect-report-reason]")
        page.set_input_files("[data-foms-defect-report-file]", photos[:1])
        page.click("[data-foms-defect-report-send]")

    api = [("POST", r"/production/defect$", {"success": True, "data": {}})]
    _check(_run_screen(browser, body, [_UP, ("production/foms-production-defect-report.js", False)], drive, api=api, r2=r2,
                       expect=1), expect=1)


# ── ⑤ 폰 시공 탭 AS 처리 완료(foms-as-done) ───────────────────────────
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_construction_as_done_photo(browser, photos, r2) -> None:
    site = {"id": 5, "as_done": {"state": "open", "can_complete": True, "reception": {"text": "", "by": ""}, "done": None}}
    inner = _render("construction/partials/mobile_as_done.html", site=site)
    body = ('<div data-fld-detail>' + inner
            + '<button type="button" id="submit" data-asdone-act="submit" disabled>AS 처리 완료</button></div>')

    def drive(page):
        page.fill("[data-asdone-text]", "경첩 갈았습니다")
        page.set_input_files("[data-asdone-file]", photos)
        page.click("#submit")

    api = [("POST", r"/as/installer-done$", {"success": True, "data": {"log_id": 9}})]
    _check(_run_screen(browser, body, [_UP, ("construction/foms-as-done.js", False)], drive, api=api, r2=r2))


# ── ⑩ 폰 시공 탭 재시공 접수(remake-report) ─────────────────────────────
_REMAKE_GUARD = "    if (typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return { ids: [], failed: st.files.length };\n"


def _remake_screen(browser, files, r2=True, replacements=(), new=False):
    sheet = _render("construction/partials/remake_report_sheet.html", new_area="remake" if new else "")
    script = ("dist/remake-report.js", True) if new else ("construction/foms-remake-report.js", True)
    body = '<button type="button" id="open" data-remake-open="5">재시공 접수</button>' + sheet

    def drive(page):
        page.click("#open")
        page.wait_for_selector("[data-remake-item]", state="attached", timeout=10000)
        page.click('[data-remake-reason="make"]')
        _pick(page, ".fld-rm-add__box", files)  # [+] 사진 더하기
        page.check("[data-remake-item]")
        page.click('[data-remake-act="submit"]')

    api = [
        ("GET", r"/api/orders/5/remake/form$", {"success": True, "data": {"items": [{"ref": "r1", "name": "장", "spec": ""}]}}),
        ("POST", r"/api/orders/5/remake$", {"success": True, "data": {}}),
    ]
    return _run_screen(browser, body, [_UP, script], drive, api=api, r2=r2,
                       replacements=replacements, expect=len(files))


@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
@pytest.mark.parametrize("new", [False, True], ids=["old", "new"])
def test_construction_remake_report_photo(browser, photos, r2, new) -> None:
    _check(_remake_screen(browser, photos, r2, new=new))


# ── 음성 대조: 줄이기 샛길을 넣으면 위 시험이 잡아야 한다 ─────────────
def test_negative_drawing_request_skip_shrink_is_caught(browser, photos) -> None:
    bad = [("function shrink(file) {", "function shrink(file) { if (file.size < 20000000) { return Promise.resolve(file); }")]
    with pytest.raises(AssertionError, match="그대로 나갔다"):  # 원본(약 5MB)이 나간 것을 잡는다
        _check(_drawing_request_screen(browser, photos, replacements=bad))


def test_negative_complete_gate_single_original_is_caught(browser, photos) -> None:
    bad = [(_GATE_INSERT,
            "    if (files.length === 1) { var fd1 = new FormData(); fd1.append('file', files[0]); "
            "fetch('/api/orders/' + orderId + '/attachments', {method:'POST', body: fd1}); return; }\n" + _GATE_INSERT)]
    with pytest.raises(AssertionError, match="그대로 나갔다"):
        _check(_gate_screen(browser, photos[:1], True, replacements=bad), expect=1)


def test_negative_complete_gate_many_originals_is_caught(browser, photos) -> None:
    """반례 A: 두 장 이상이면 원본을 폼으로 보내고 끝낸다(완료 창은 두 장 이상이 정상)."""
    bad = [(_GATE_INSERT,
            '    if (files.length >= 2) { files.forEach(function (f) { var fdx = new FormData(); fdx.append("file", f); '
            'fetch("/api/orders/" + orderId + "/attachments", {method: "POST", body: fdx}); }); return; }\n' + _GATE_INSERT)]
    with pytest.raises(AssertionError, match="그대로 나갔다"):
        _check(_gate_screen(browser, photos, True, replacements=bad))


def test_negative_remake_report_original_is_caught(browser, photos) -> None:
    """반례 B: 재시공 접수 사진을 줄이지 않고 원본 폼으로 보낸다."""
    bad = [(_REMAKE_GUARD, _REMAKE_GUARD
            + '    await Promise.all(st.files.map(function (it) { var fdy = new FormData(); fdy.append("file", it.file); '
            'return fetch("/api/orders/" + orderId + "/attachments", {method: "POST", body: fdy}); }));\n'
            "    return { ids: [], failed: 0 };\n")]
    with pytest.raises(AssertionError, match="그대로 나갔다"):
        _check(_remake_screen(browser, photos, replacements=bad))


# ── ⑪ 폰 시공 탭 '추가AS 필요'(foms-as-left) — 완료 → 처리 사진 → 남은 곳 사진 → 다시 접수 ──
def test_construction_as_left_photos_and_retry(browser, photos) -> None:
    """접수가 한 번 실패해도 다시 누르면 접수만 다시 한다(완료 · 사진은 한 번씩). 접수에 남은 곳 사진 id 가 실린다."""
    site = {"id": 5, "as_done": {"state": "open", "can_complete": True, "reception": {"text": "", "by": ""}, "done": None}}
    body = ('<div data-fld-detail>' + _render("construction/partials/mobile_as_done.html", site=site)
            + '<button type="button" data-asdone-act="submit" disabled>AS 처리 완료</button>'
              '<button type="button" data-asleft-submit data-back="/screen?back=1" hidden disabled>다시 AS 접수</button></div>')
    calls: list[tuple[str, dict]] = []

    def finish(req):
        calls.append(("done", req.post_data_json))
        return {"success": True, "data": {"log_id": "al_9"}}

    def register(req):
        calls.append(("register", req.post_data_json))
        return {"success": len([c for c in calls if c[0] == "register"]) > 1, "error": "잠시 뒤 다시"}

    def drive(page):
        new, left = '[data-asdone-form="new"] ', '[data-asdone-form="left"] '
        again = page.locator("[data-asleft-submit]")
        assert not page.is_visible(left + "[data-asdone-text]") and not again.is_visible()  # 처음은 '다 끝났습니다'
        title = new + "[data-asdone-phototitle]"
        assert page.inner_text(title) == "완결 사진"
        page.fill(new + "[data-asdone-text]", "경첩 갈았습니다")
        assert page.locator('[data-asdone-act="submit"]').is_enabled()
        page.check('[data-asleft-pick][value="left"]')
        assert page.inner_text(title) == "조치 뒤 사진"  # '완결 사진'은 완결일 때만(사장님 2026-12-22)
        assert again.is_visible() and again.is_disabled() and not page.is_visible('[data-asdone-act="submit"]')
        page.fill(left + "[data-asdone-text]", "서랍 레일이 휘었습니다")
        page.set_input_files(new + "[data-asdone-file]", photos[:1])
        page.set_input_files(left + "[data-asdone-file]", photos[1:])
        again.click()
        page.wait_for_selector("[data-asdone-msg]:not([hidden])", timeout=40000)
        assert "다시 접수하지 못했습니다" in page.inner_text("[data-asdone-msg]")
        assert page.locator(".fld-asdone__x").count() == 0 and page.is_disabled('[data-asleft-pick][value="done"]')
        again.click()
        page.wait_for_url("**/screen?back=1", timeout=15000)

    api = [("POST", r"/as/installer-done$", finish), ("POST", r"/as/register$", register)]
    scripts = [_UP, ("construction/foms-as-done.js", False), ("construction/foms-as-left.js", False)]
    sent = _run_screen(browser, body, scripts, drive, api=api)
    _check(sent)
    assert [c[0] for c in calls] == ["done", "register", "register"]
    first, second = calls[1][1], calls[2][1]
    assert first["as_content"] == "서랍 레일이 휘었습니다" and len(first["reception_attachment_ids"]) == 2
    assert first["idempotency_key"] == second["idempotency_key"]
    binds = [b.decode("utf-8", "ignore") for u, b in sent if u.endswith("/attachments/complete")]
    assert len(binds) == 3 and len([b for b in binds if '"as_log_id":"al_9"' in b]) == 1
