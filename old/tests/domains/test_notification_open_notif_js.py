"""알림 종 목록 '?open_notif=번호' 처리 JS(static/js/foms/mobile-notification-focus.js)를 Node 로 실제 실행한다.

사장님 결정(2026-12-18): 주문이 걸리지 않은 공지 알림을 누르면 대시보드가 열리면서 종 목록이 펼쳐지고
그 공지 줄이 눈에 띄게 표시된다(PC · 폰 모두). 동작을 본다.
- 주소에 open_notif=<양의 정수> 가 있으면 종 목록을 열고, 목록이 그려지면 그 줄에 표시 클래스를 붙인다.
- 목록에 그 줄이 없으면 표시 없이 목록만 열린 채 둔다.
- 처리 뒤 history.replaceState 로 open_notif 만 지운다(다른 쿼리는 남긴다).
- 숫자가 아니거나 0 이하면 아무것도 열지 않는다.
"""

from __future__ import annotations

from pathlib import Path

from tests.support.drawing_customer_js_harness import ROOT, run_js

JS = "static/js/foms/mobile-notification-focus.js"

DOM = r"""
const sheet = makeEl({ id: 'erp-mobile-notification-sheet' });
const opened = [];
const replaced = [];
window.FOMSNotificationCenter = { open: function () { opened.push('open'); } };
window.bootstrap.Offcanvas = {};
window.history = { state: null, replaceState: function (s, t, url) { replaced.push(url); } };
const rows = {};
function addRow(id) {
  rows[id] = makeEl({});
  rows[id].scrolled = 0;
  rows[id].scrollIntoView = function () { rows[id].scrolled += 1; };
  globalSel['[data-foms-notif-row][data-foms-notif-id="' + id + '"]'] = rows[id];
}
function setSearch(search) {
  window.location = { search: search, href: 'https://foms.test/erp/dashboard' + search, origin: 'https://foms.test',
    pathname: '/erp/dashboard' };
}
"""


def test_open_notif_opens_sheet_marks_row_and_cleans_url():
    driver = DOM + r"""
setSearch('?mine=1&open_notif=77');
addRow('77');
loadSources();
await flush();
const afterStart = { opened: opened.length, marked: rows['77'].classList.contains('is-focus-target'), replaced: replaced.length };
fire('foms:notif-list-rendered', null);
await flush();
out({ afterStart: afterStart, opened: opened.length, marked: rows['77'].classList.contains('is-focus-target'),
  scrolled: rows['77'].scrolled > 0, replaced: replaced });
"""
    r = run_js([JS], driver)
    assert r["afterStart"] == {"opened": 1, "marked": False, "replaced": 0}  # 목록이 그려지기 전엔 표시 · 주소 정리 안 함
    assert r["opened"] == 1
    assert r["marked"] is True
    assert r["scrolled"] is True
    assert r["replaced"] == ["/erp/dashboard?mine=1"]  # open_notif 만 지우고 나머지 쿼리는 남긴다


def test_open_notif_row_missing_keeps_list_open_without_marking():
    driver = DOM + r"""
setSearch('?open_notif=99999');
loadSources();
await flush();
fire('foms:notif-list-rendered', null);
await flush();
out({ opened: opened.length, replaced: replaced });
"""
    r = run_js([JS], driver)
    assert r["opened"] == 1
    assert r["replaced"] == ["/erp/dashboard"]


def test_open_notif_rejects_non_positive_or_non_numeric():
    for raw in ("abc", "0", "-5", "12abc", "1e3", ""):
        driver = DOM + "setSearch('?open_notif=" + raw + "');\nloadSources();\nawait flush();\n" + \
            "out({ opened: opened.length, replaced: replaced.length });\n"
        r = run_js([JS], driver)
        assert (r["opened"], r["replaced"]) == (0, 0), raw


def test_no_param_does_nothing():
    driver = DOM + "setSearch('?mine=1');\nloadSources();\nawait flush();\nout({ opened: opened.length, replaced: replaced.length });\n"
    r = run_js([JS], driver)
    assert (r["opened"], r["replaced"]) == (0, 0)


def test_list_render_announcement_is_emitted_by_mobile_notification_js():
    js = (ROOT / "static/js/foms/mobile-notification.js").read_text(encoding="utf-8")
    assert "foms:notif-list-rendered" in js
    assert Path(ROOT / "static/css/components/foms-notification-center.css").read_text(encoding="utf-8").count(
        ".erp-mobile-notif-item.is-focus-target"
    ) >= 1
    layout = (ROOT / "templates/partials/shared/layout_scripts.html").read_text(encoding="utf-8")
    assert layout.index("mobile-notification.js") < layout.index("mobile-notification-focus.js")


def test_open_notif_remarks_row_when_list_is_redrawn():
    # 스테이징 실측(12-18): 시트를 열면 목록이 잇달아 두 번 그려져 처음 붙인 표시가 지워졌다.
    driver = DOM + r"""
setSearch('?open_notif=77');
addRow('77');
loadSources();
await flush();
fire('foms:notif-list-rendered', null);
await flush();
addRow('77');  // 다시 그려져 표시 없는 새 줄로 바뀜
fire('foms:notif-list-rendered', null);
await flush();
out({ marked: rows['77'].classList.contains('is-focus-target'), replaced: replaced.length });
"""
    r = run_js([JS], driver)
    assert r["marked"] is True
    assert r["replaced"] == 1
