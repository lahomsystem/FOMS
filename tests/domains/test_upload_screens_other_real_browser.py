"""주문 · 도면 · 협력사 · AS · 완료 화면 사진 올리기를 진짜 크롬으로 잰다. 도우미는 _upload_screen_harness.py.
"""
from __future__ import annotations

import json

import pytest

from tests.domains._upload_screen_harness import (  # noqa: F401 — browser · photos 는 fixture
    TPL,
    _DIRECT,
    _DIRECT_IDS,
    _R2,
    _R2_IDS,
    _UP,
    _check,
    _pick,
    _render,
    _run_screen,
    browser,
    jinja2,
    photos,
)
from tests.support import board_paths


# ── ⑥ 주문 마법사 실측 사진(wizard-attachments) — 마법사가 열릴 때 칸을 묶는 것만 페이지 몫으로 부른다 ──
def test_order_wizard_attachment_photo(browser, photos) -> None:
    body = ('<div id="wiz"><div data-product-index="0"><input type="file" multiple data-wizard-attachment-input>'
            '<div data-wizard-attachment-preview></div></div></div>')

    def drive(page):
        page.evaluate("window.FomsWizardAttachments.bindAll(document.getElementById('wiz'), 'dk', null)")
        page.set_input_files("[data-wizard-attachment-input]", photos)

    api = [("POST", r"/api/erp/order-draft/attachments$", {"success": True, "data": {"tmp_key": "t", "filename": "a.jpg", "view_url": ""}})]
    _check(_run_screen(browser, body, [_UP, ("foms/wizard-attachments.js", False)], drive, api=api))


# ── ⑦ 태블릿 실측 입력 현장 사진(tablet-measure-form) — 주문을 여는 것만 페이지 몫으로 부른다 ──
def test_tablet_measure_form_scene_photo(browser, photos) -> None:
    body = ('<div class="foms-tablet-measure-detail"><div data-foms-tablet-measure-status></div>'
            '<div data-foms-tablet-measure-detail></div></div>')

    def drive(page):
        page.evaluate("window.FomsTabletMeasureForm.load(5, {})")
        page.wait_for_selector('input[data-tmf-upload="scene"][multiple]', state="attached", timeout=10000)
        page.set_input_files('input[data-tmf-upload="scene"][multiple]', photos)

    api = [("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {
        "items": [{"name": "장"}], "parties": {"orderer": {"name": "가"}}}, "mutation_version": 1})]
    _check(_run_screen(browser, body, [_UP, ("foms/tablet-measure-form.js", False)], drive, api=api))


# ── ⑧ 협력사 화면(partner-portal · partner-as-receive, 줄이기는 partner-upload-shrink) ──
_PARTNER = [_UP, ("partner/partner-upload-shrink.js", False)]


def test_partner_revision_request_photo(browser, photos) -> None:
    body = ('<form data-pp-post-url="/api/partner/orders/5/revision" data-pp-confirm="보낼까요?">'
            '<textarea name="note">고쳐 주세요</textarea><input type="file" name="photos" multiple>'
            '<button type="submit" id="go">보내기</button><p data-pp-status></p></form>')

    def drive(page):
        page.set_input_files('input[name="photos"]', photos)
        page.click("#go")

    _check(_run_screen(browser, body, _PARTNER + [("partner/partner-portal.js", False)], drive))


def test_partner_more_files_photo_zone(browser, photos) -> None:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TPL)), undefined=jinja2.ChainableUndefined)
    zone = env.from_string("{% from 'partner/partials/photo_zone.html' import photo_zone %}"
                           "{{ photo_zone('common', '사진', 'image/*', '아직 없음') }}").render()
    body = ('<p id="ppStatus"></p><form id="ppMoreFiles" data-upload-url="/api/partner/orders/5/files">' + zone
            + '<button type="submit" id="go">올리기</button></form>')

    def drive(page):
        page.set_input_files("[data-pp-photo-input]", photos)
        page.wait_for_timeout(300)
        page.click("#go")

    scripts = _PARTNER + [("partner/partner-photo-stage.js", False), ("partner/partner-portal.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=[("POST", r"/files$", {"success": True})]))


def test_partner_as_receive_photo(browser, photos) -> None:
    modal = _render("partner/partials/as_receive_modal.html")
    body = '<button type="button" id="open" data-pp-as-open="/api/partner/orders/5/as">AS 접수</button>' + modal

    def drive(page):
        page.click("#open")
        page.wait_for_selector("#ppAsContent", state="visible", timeout=10000)
        page.fill("#ppAsContent", "문짝이 처졌어요")
        _pick(page, '[data-pp-asm-capture] [data-action="gallery"]', photos)  # [갤러리에서 선택]
        page.wait_for_timeout(300)
        page.click("[data-pp-asm-submit]")

    api = [
        ("GET", r"/api/partner/orders/5/as$", {"success": True, "data": {
            "mode": "new", "order_id": 5, "customer_name": "", "construction_photos": []}}),
        ("POST", r"/api/partner/orders/5/as/files$", {"success": True, "data": {}}),
        ("POST", r"/api/partner/orders/5/as/push$", {"success": True, "data": {"push_note": ""}}),
        ("POST", r"/api/partner/orders/5/as$", {"success": True, "data": {"reception_log_id": 9}}),
    ]
    scripts = _PARTNER + [("cs/as-attachment-order.js", False), ("partner/partner-as-receive.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api))


# ── ⑨ 도면 작업실 AS 도면 시작 사진(workbench-as) ─────────────────────
def test_drawing_workbench_as_start_photo(browser, photos) -> None:
    body = ('<div id="dw-as-card" data-order-id="5"><form data-dw-as-start-form>'
            '<textarea data-dw-as-content>AS 접수</textarea><input type="file" multiple data-dw-as-photos>'
            '<button type="submit" id="go">시작</button></form><div data-dw-as-status class="d-none"></div></div>')

    def drive(page):
        page.set_input_files("[data-dw-as-photos]", photos)
        page.click("#go")

    api = [("POST", r"/drawing/as/start$", {"success": True, "data": {"registered_as": True, "reception_log_id": 9}})]
    _check(_run_screen(browser, body, [_UP, ("drawing/workbench-as.js", False)], drive, api=api))


# ── ⑪ AS 대시보드 폰 재접수 시트(as-reintake-sheet) ───────────────────
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_as_reintake_sheet_photo(browser, photos, r2) -> None:
    sheet = _render("cs/partials/as_reintake_sheet.html", can_edit_erp=True) + '<datalist id="datalist-construction-workers"></datalist>'
    body = ('<button type="button" id="open" data-as-reintake-open data-order-id="5" data-as-next-cycle-no="2" '
            'data-as-customer-name="가">AS 접수</button>' + sheet)

    def drive(page):
        page.click("#open")
        page.fill("[data-as-reintake-content]", "문짝이 다시 처졌어요")
        page.wait_for_selector("#datalist-construction-workers option[value='가짜기사']", state="attached", timeout=10000)
        page.fill("[data-as-reintake-worker]", "가짜이기복, 가짜김대수")
        page.on("request", lambda r: sent.append(r.post_data_json) if r.url.endswith("/as/register") else None)
        _pick(page, "[data-as-reintake-photo]", photos)
        page.click("[data-as-reintake-submit]")

    sent: list = []
    api = [("POST", r"/api/orders/5/as/register$", {"success": True, "reception_log_id": 9, "cycle_no": 2}),
           ("GET", r"/api/erp/shipment-settings$", {"success": True, "settings": {
               "construction_workers": [{"name": "가짜기사"}], "as_technicians": ["가짜이기복"]}})]
    _check(_run_screen(browser, body, [_UP, ("cs/as-reintake-sheet.js", False)], drive, api=api, r2=r2))
    assert sent and sent[0]["as_worker_names"] == ["가짜이기복", "가짜김대수"]


# ── ⑫ AS 기사 화면 완결 · 미결 판정(as-installer-verdict) — 목록 줄을 누른 것만 페이지 몫으로 부른다 ──
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_as_installer_verdict_photo(browser, photos, r2) -> None:
    lines = (TPL / "cs/partials/as_installer_body.html").read_text(encoding="utf-8").splitlines()
    vsheet = "\n".join(lines[43:57])
    assert "data-asi-vsheet" in vsheet and "data-v-save" in vsheet
    body = '<div data-asi-root><div class="asi-detail" data-asi-detail hidden></div>' + vsheet + "</div>"
    pane = ('<div class="asi-dpane" data-asi-name="가" data-asi-round="1" data-asi-order="5">'
            '<button type="button" data-asi-verdict="ok">완결</button></div>')

    def drive(page):
        page.evaluate("window.FomsAsInstaller.openDetail(5)")
        page.click('[data-asi-verdict="ok"]')
        _pick(page, "[data-v-photo]", photos)
        page.click("[data-v-save]")

    api = [
        ("GET", r"/erp/as/installer-detail/5$", {"__html": pane}),
        ("POST", r"/api/orders/5/as/installer-verdict$", {"success": True, "data": {"log_id": 9}}),
    ]
    scripts = [_UP, ("cs/as-installer-detail.js", False), ("cs/as-installer-verdict.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api, r2=r2))


# ── ⑬ 완료 화면 카드 [사진 더 올리기](completion-viewer) ───────────────
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_completion_more_photos(browser, photos, direct) -> None:
    body = (f'<div class="erp-completion" data-completion-view="field" data-can-upload="true" '
            f'data-direct-upload="{"true" if direct else "false"}"><div data-cmp-tabs></div><section data-cmp-ring></section>'
            '<div id="erp-completion-list"></div><button data-cmp-more hidden></button></div>')
    order = {"id": 5, "status": "COMPLETED", "completed_at": "2026-12-18T10:00:00", "customer_name": "가",
             "photo_count": 0, "this_week": True}
    api = [("GET", r"/api/orders/completion$", {"success": True, "orders": [order], "as_visits": [], "data": {
        "today": "2026-12-18", "week": {"total": 1, "done": 1, "as": 0, "left": 0, "label": ""}}})]

    def drive(page):
        page.wait_for_selector('[data-cmp-upload="5"]', state="attached", timeout=10000)
        _pick(page, '[data-cmp-upload="5"]', photos)

    scripts = [_UP, ("cs/completion-cards.js", False), ("cs/completion-photo-groups.js", False), ("cs/completion-as-visit.js", False), ("cs/completion-day-rows.js", False), ("cs/completion-desk.js", False),
               ("cs/completion-viewer.js", False), ("cs/completion-settle.js", False), ("cs/completion-feed.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api))


# ── ⑭ AS 대시보드 [도면팀 부탁] 팝업(as-dashboard-drawing-request) ─────
def test_as_dashboard_drawing_request_photo(browser, photos) -> None:
    body = ('<div data-order-id="5"><button type="button" id="open" data-as-drawing-request data-as-received="12-01">'
            '도면팀 부탁</button></div><div id="saveToast"><span id="toastMessage"></span></div>')

    def drive(page):
        page.click("#open")
        _pick(page, '.erp-as-drawing-req-pop [data-act="pick"]', photos)
        page.wait_for_timeout(300)
        page.click('.erp-as-drawing-req-pop [data-act="send"]')

    api = [("POST", r"/api/orders/5/drawing/as/request$", {"success": True, "data": {"request_log_id": 9, "state": {"words": []}}})]
    scripts = [_UP, ("cs/as-attachment-order.js", False), ("cs/as-dashboard-drawing-request.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api))


# ── ⑮ AS 대시보드 본체(as-dashboard.js, 4천 줄) ─────────────────────────
_AS_BODY = ('<div id="saveToast"><span id="toastMessage"></span></div>'
            '<div data-order-id="5"><button type="button" class="as-photos-btn" data-order-id="5">사진</button></div>'
            '<div class="modal" id="asErpAttachmentsCategoryModal"><div id="erp-attachments-category-tabs"></div>'
            '<div id="erp-attachments-category-gallery"></div><button type="button" id="as-modal-upload-btn">올리기</button>'
            '<input type="file" multiple hidden id="as-modal-upload-input"><div id="as-modal-upload-status"></div></div>')
_AS_API = [
    ("POST", r"/api/orders/5/as/upload-anchor$", {"success": True, "as_log_id": 9, "next_sort_order": 0}),
]


def test_as_dashboard_photo_modal_upload(browser, photos) -> None:
    """사진 창 [올리기] — 실제 단추로 몬다."""
    def drive(page):
        page.click(".as-photos-btn")
        page.wait_for_timeout(500)
        _pick(page, "#as-modal-upload-btn", photos)

    _check(_run_screen(browser, _AS_BODY, [_UP, ("cs/as-dashboard.js", True)], drive, api=_AS_API))


_AS_LOG_EXPORT = ("        return result;\n      }\n\n      function dockController(form) {",
                  "        return result;\n      }\n      window.__asUploadAsLogFiles = uploadAsLogFiles;\n\n      function dockController(form) {")


def test_as_dashboard_log_files_upload(browser, photos) -> None:
    """AS 기록 줄에 붙이는 사진(uploadAsLogFiles) — 기록 칸 틀이 무거워 그 함수만 실제 스크립트째 실은 채 꺼내 부른다."""
    def drive(page):
        page.set_input_files("#probe-files", photos)
        page.evaluate("window.__asUploadAsLogFiles('5', 9, Array.from(document.getElementById('probe-files').files), null, {})")

    body = _AS_BODY + '<input type="file" multiple id="probe-files">'
    _check(_run_screen(browser, body, [_UP, ("cs/as-dashboard.js", True)], drive, api=_AS_API, replacements=[_AS_LOG_EXPORT]))


# ── ⑯ 주문 화면 제품 줄 [즉시 추가](erp-order-shared.js) ───────────────
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_order_item_attachment_photo(browser, photos, direct) -> None:
    body = (f'<div id="erp-order-config" data-order-id="5" data-erp-order-enabled="true" '
            f'data-use-direct-upload="{"true" if direct else "false"}" data-erp-order-draft-mode="false"></div>'
            '<div id="erp-items"><div class="erp-item-row">'
            '<input type="file" class="d-none erp-item-attachments-input" accept="image/*" multiple data-foms-no-capture '
            'onchange="erpUploadItemAttachmentsPromptless(this)">'
            '<button type="button" id="add" onclick="this.previousElementSibling.click()">즉시 추가</button>'
            '<div class="erp-item-attachments-gallery"></div></div></div>')
    pre = "window.ORDER_ID = 5; window.ERP_ORDER_ENABLED = true;"
    _check(_run_screen(browser, body, [_UP, ("orders/erp-order-shared.js", False)], lambda page: _pick(page, "#add", photos),
                       pre_js=pre))


# ── ⑰ 주문 대시보드 [수정 요청] 창 참고 사진(erp-dashboard-drawing.js) ──
_REVISION_API = [
    ("POST", r"/drawing-gateway/complete$", {"success": True, "file": {"key": "k", "filename": "a.jpg"}}),
    ("POST", r"/drawing-gateway-upload$", {"success": True, "file": {"key": "k", "filename": "a.jpg"}}),
    ("POST", r"/request-revision(/edit)?$", {"success": True, "data": {}}),
]


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_order_dashboard_revision_request_photo(browser, photos, direct) -> None:
    lines = (TPL / board_paths.MODALS_TEMPLATE).read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if 'id="erpDrawingRevisionModal"' in ln)
    modal = "\n".join(lines[start:])  # 수정 요청 창이 파일의 마지막 창이다
    assert modal.count('class="modal fade"') == 1
    send = board_paths.SEND_REVISION_MARK
    assert "{{" not in modal and modal.count(send) == 1
    body = (f'<div id="erp-dashboard-config" data-use-direct-upload="{"true" if direct else "false"}"></div>'
            '<button type="button" id="open" onclick="openRevisionRequestModal(5)">수정 요청</button>' + modal)
    pre = ("window.getDrawingCurrentFiles = function () { return []; };"
           "window.renderRevisionTargetSelector = function () {};"
           "window.getDrawingTargetNumber = function () { return null; };"
           "window.showErpToast = function () {};"
           # 새 단추는 현황판 스크립트가 이 함수에 이어 준다. 여기서는 그 스크립트를 싣지 않으므로 같은 일을 대신한다.
           "document.addEventListener('click', function (e) {"
           " if (e.target.closest('[data-board-send-revision]')) window.submitDrawingRevision(); });")

    def drive(page):
        page.click("#open")
        page.fill("#drawing-revision-note", "거실장 높이 바꿔 주세요")
        page.set_input_files("#drawing-revision-files", photos)
        page.click(f"button[{send}]")

    scripts = [_UP, ("orders/dashboard/erp-dashboard-drawing.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=_REVISION_API, pre_js=pre))


# ── ⑱ 도면 작업실 [수정요청 고치기] 새 사진(작업실 인라인 스크립트 + drawing-revision-edit.js) ──
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_drawing_workbench_revision_edit_photo(browser, photos, direct) -> None:
    cfg = {"use_direct_upload": direct, "order_id": 5, "drawing_status": "", "drawing_files": [], "history_json": [],
           "current_order_assignee_ids": []}
    body = ('<script id="erp-drawing-workbench-config" type="application/json">' + json.dumps(cfg) + "</script>"
            '<div class="modal" id="dwRevisionEditModal" data-order-id="5" data-drawing-count="1" data-edit-revision="{}">'
            '<textarea id="dw-edit-note"></textarea><div data-edit-files></div>'
            '<input type="file" id="dw-edit-new-files" multiple>'
            '<div data-edit-status></div><div data-edit-error></div>'
            '<button type="button" data-edit-submit>고친 요청 보내기</button></div>')

    def drive(page):
        page.fill("#dw-edit-note", "문짝 색을 바꿔 주세요")
        page.set_input_files("#dw-edit-new-files", photos)
        page.click("[data-edit-submit]")

    scripts = [_UP, ("templates/drawing/partials/workbench_detail_body.html::fomsDrawingUploadRevisionFiles", False),
               ("foms/drawing-revision-edit.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=_REVISION_API))


# ── ⑲ 주문 고치기 화면 [도면] 탭 사진 한 장(edit_order.html 인라인 스크립트) ──
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_edit_order_blueprint_photo(browser, photos, direct) -> None:
    lines = (TPL / "orders/partials/edit_order_body.html").read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if 'id="blueprint-upload-area"' in ln)
    end = next(i for i in range(start, len(lines)) if 'id="blueprint-upload-progress-bar"' in lines[i]) + 3
    area = "\n".join(lines[start:end]).replace("{{ order.id }}", "5")
    assert "{{" not in area and "{%" not in area
    assert 'id="blueprint-file-input"' in area and "multiple" not in area  # 한 장만 받는 칸
    pre = f"var ORDER_ID = 5; var USE_DIRECT_UPLOAD = window.USE_DIRECT_UPLOAD = {'true' if direct else 'false'};"
    api = [("POST", r"/api/orders/5/blueprint(/complete)?$", {"success": True, "url": "/x.jpg"})]
    scripts = [_UP, ("templates/orders/edit_order.html::uploadBlueprint", False)]
    _check(_run_screen(browser, area, scripts, lambda page: _pick(page, "#blueprint-upload-area > div", photos[:1]),
                       api=api, expect=1, pre_js=pre), expect=1)
