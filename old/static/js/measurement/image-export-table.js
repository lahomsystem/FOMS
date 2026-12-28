/**
 * 이미지로 저장할 실측 표를 구한다.
 *
 * 태블릿 가로 화면에는 PC 실측 표가 아예 그려지지 않는다(feature_flags.wants_desktop_queue_surfaces).
 * 그때만 지금 주소를 X-FOMS-PC-TABLE 머리글과 함께 한 번 더 받아 표를 떼어 온다. 화면은 바꾸지 않는다.
 */
(function () {
    'use strict';

    var LOAD_FAILED = '실측 표를 불러오지 못했습니다. 화면을 새로고침한 뒤 다시 눌러 주세요.';

    /** 표 모양은 표 옆 <style> 에 있다. 찍는 동안만 문서에 붙이고, 돌려준 함수로 뗀다. */
    function attachStyles(doc) {
        var style = document.createElement('style');
        doc.querySelectorAll('.erp-measurement-table-col style').forEach(function (el) {
            style.textContent += el.textContent;
        });
        document.head.appendChild(style);
        return function () { style.remove(); };
    }

    /**
     * @returns {Promise<{table: HTMLTableElement, doc: Document, release: function(): void}>}
     */
    async function resolve() {
        var onScreen = document.querySelector('.measurement-table');
        if (onScreen) return { table: onScreen, doc: document, release: function () {} };

        var res = await fetch(window.location.pathname + window.location.search, {
            credentials: 'same-origin',
            cache: 'no-store',
            headers: { 'X-FOMS-ERP-SHELL': '1', 'X-FOMS-PC-TABLE': '1' }
        });
        if (!res.ok) throw new Error(LOAD_FAILED);
        var doc = new DOMParser().parseFromString(await res.text(), 'text/html');
        var table = doc.querySelector('.measurement-table');
        if (!table) throw new Error(LOAD_FAILED);
        window.FomsMeasManagerRows.apply(table.tBodies[0], {});
        return { table: table, doc: doc, release: attachStyles(doc) };
    }

    window.FomsMeasExportTable = { resolve: resolve };
})();
