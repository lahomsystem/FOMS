"""도면 탭 JS 행동 시험 — 요청 고치기 · PC 긴급 호출 · 전달 취소(파일 크기 래칫 때문에 test_drawing_customer_js_behavior.py 에서 나눔)."""
from __future__ import annotations

import pytest  # noqa: F401

from tests.domains.test_drawing_customer_js_behavior import EDIT_JS, OK_JS, SEND_JS, URGENT_JS, _urls  # noqa: F401
from tests.support.asset_urls import asset_url_call, css_bundle
from tests.support.drawing_customer_js_harness import run_js


# --------------------------------------------------------------------------- 요청 고치기 · 긴급 호출 · 전달 취소


def test_revision_edit_posts_kept_and_new_files_with_targets():
    driver = r"""
const prefill = { note: '원래', source: 'customer', received_via: 'kakao',
  files: [{ key: 'orders/77/drawing_gateway/revisions/a.png', filename: 'a.png' },
          { key: 'orders/77/drawing_gateway/revisions/b.png', filename: 'b.png' }] };
const edit = makeEl({ id: 'dwRevisionEditModal', attrs: { 'data-order-id': '77', 'data-drawing-count': '2',
  'data-edit-revision': JSON.stringify(prefill) } });
const btn = makeEl({}); btn._closest['[data-edit-submit]'] = btn;
const note = makeEl({ id: 'dw-edit-note' });
const keepA = makeEl({ checked: true, attrs: { 'data-edit-keep-index': '0' } });
const keepB = makeEl({ checked: false, attrs: { 'data-edit-keep-index': '1' } });
const filesInput = makeEl({ files: ['NEWFILE'] });
Object.assign(edit._sel, { '[data-edit-submit]': btn, '[data-edit-error]': makeEl({ cls: ['d-none'] }),
  '#dw-edit-note': note, '#dw-edit-new-files': filesInput, '[data-edit-files]': makeEl({}) });
const editStatus = makeEl({ cls: ['d-none'] }); edit._sel['[data-edit-status]'] = editStatus;
let statusDuringUpload = '';
window.fomsDrawingUploadRevisionFiles = async function (files) {
  statusDuringUpload = hidden(editStatus) ? '' : editStatus.textContent;
  return files.map(function () { return { key: 'orders/77/drawing_gateway/revisions/new.png', filename: 'new.png' }; });
};
route('/request-revision/edit', function () { return Resp(200, { success: true, data: { request: {} } }); });
loadSources();
fire('show.bs.modal', edit);
note.value = '고친 내용';
edit._all['[data-edit-keep-index]'] = [keepA, keepB];
edit._all['input[name="dw-edit-target"]:checked'] = [makeEl({ value: 'orders/77/drawing/plan-2.png' })];
// 옛 출처 라디오가 남아 있어도 읽지 않는다(수정요청은 출처 구분 없음).
edit._sel['input[name="dw-edit-source"]:checked'] = makeEl({ value: 'customer' });
edit._sel['input[name="dw-edit-via"]:checked'] = makeEl({ value: 'phone' });
fire('click', btn); await flush(); out({ note: note.value, during: statusDuringUpload });
"""
    r = run_js([EDIT_JS], driver)
    assert "올리는 중" in r["during"]  # 공용 진행 막대는 닫힌 창 안이라 이 창에 따로 보인다
    assert _urls(r) == ["/api/orders/77/request-revision/edit"]
    assert r["calls"][0]["body"] == {
        "note": "고친 내용",
        "files": [{"key": "orders/77/drawing_gateway/revisions/a.png", "filename": "a.png"},
                  {"key": "orders/77/drawing_gateway/revisions/new.png", "filename": "new.png"}],
        "target_file_keys": ["orders/77/drawing/plan-2.png"],
    }
    assert "source" not in r["calls"][0]["body"] and "received_via" not in r["calls"][0]["body"]
    assert r["href"] == "/erp/drawing-workbench/77?tab=requests"


def test_pc_urgent_button_opens_shared_window_with_order_team_message():
    """PC [긴급 호출]·전달 취소 경고의 '영업에게 먼저 알리기' → 공용 창(window.fomsUrgentCall.open).

    도면 전용 창은 지웠다(SPEC 2026-10-01). 열린 경고 시트가 있으면 닫힌 뒤 연다(창 겹침 금지).
    """
    driver = r"""
const opened = [];
window.fomsUrgentCall = { open: function (o) { opened.push(Object.assign({ hidesBefore: modalOps.length }, o)); return true; } };
loadSources();
const bar = makeEl({ attrs: { 'data-order-id': '77' } });
bar._closest['[data-dw-urgent-call]'] = bar;
fire('click', bar);
const warn = makeEl({ id: 'dwCancelWarnModal', cls: ['modal', 'show'], attrs: { 'data-order-id': '77' } });
const ping = makeEl({ attrs: { 'data-order-id': '77', 'data-urgent-team': 'SALES', 'data-urgent-message': '확인 부탁' } });
ping._closest['[data-dw-urgent-call]'] = ping; ping._closest['.modal.show'] = warn;
fire('click', ping);
await flush();
out({ opened: opened });
"""
    r = run_js([URGENT_JS], driver)
    assert r["opened"][0] == {"hidesBefore": 0, "orderId": "77", "team": "", "message": ""}
    # 경고 시트를 먼저 닫고(hidden.bs.modal) 그 뒤에 연다.
    assert r["modalOps"] == [["hide", "dwCancelWarnModal"]]
    assert r["opened"][1] == {"hidesBefore": 1, "orderId": "77", "team": "SALES", "message": "확인 부탁"}
    assert _urls(r) == []  # 도면 JS 는 더 이상 긴급 호출 API 를 직접 부르지 않는다


def test_pc_urgent_pick_selected_state_beats_global_button_css():
    """고른 상태는 erp-pro.css 의 전용 규칙(!important)으로 그린다 — style-pro-max.css 보다 뒤에 로드된다."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    css = (root / "static/css/foundation/erp-pro.css").read_text(encoding="utf-8")
    assert ".btn.foms-urgent-pick.is-selected {" in css
    block = css.split(".btn.foms-urgent-pick.is-selected {", 1)[1].split("}", 1)[0]
    assert "background: #dc3545 !important" in block
    head = (root / "templates/partials/shared/layout_head.html").read_text(encoding="utf-8")
    style = head.index(asset_url_call("css/foundation/style-pro-max.css"))
    assert style < head.index("partials/shared/css_bundles/erp-pro.html")
    assert "css/foundation/erp-pro.css" in css_bundle("erp-pro")


def test_cancel_warn_confirm_calls_cancel_once_and_stays():
    driver = r"""
const w = makeEl({ id: 'dwCancelWarnModal', attrs: { 'data-order-id': '77' } });
w._sel['[data-cancel-warn-error]'] = makeEl({ cls: ['d-none'] });
route('/cancel-transfer', function () { return Resp(200, { success: true }); });
loadSources();
const b = makeEl({}); b._closest['[data-cancel-transfer-confirm]'] = b;
fire('click', b); fire('click', b); await flush(); out({});
"""
    r = run_js([URGENT_JS], driver)
    assert _urls(r) == ["/api/orders/77/cancel-transfer"]
    assert not [a for a in r["alerts"] if a.startswith("CONFIRM:")]  # 확인창 두 번 금지
    assert r["href"] == "/erp/drawing-workbench/77?tab=timeline"


def test_revision_sheet_open_touches_no_source_state():
    """수정요청 창을 열어도 출처 속성을 붙이거나 제목·메모 칸 글자를 바꾸지 않는다(늘 '수정 요청')."""
    driver = (
        "const rev = makeEl({ id: 'dwRevisionModal' });\n"
        "const title = makeEl({}); title.textContent = '수정 요청';\n"
        "const label = makeEl({}); label.textContent = '수정 요청 메모 (필수)';\n"
        "Object.assign(rev._sel, { '[data-revision-title]': title, '[data-revision-note-label]': label });\n"
        "loadSources();\n"
        "const opener = makeEl({ attrs: { 'data-revision-source': 'customer' } });\n"
        "fire('show.bs.modal', rev, { relatedTarget: opener });\n"
        "out({ attr: rev.getAttribute('data-revision-source'), title: title.textContent, label: label.textContent });"
    )
    r = run_js([OK_JS], driver)
    assert not r["attr"]
    assert r["title"] == "수정 요청" and r["label"] == "수정 요청 메모 (필수)"
