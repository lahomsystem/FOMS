/*
 * 지방 주문 대시보드 — 폰에서 주문마다 카드 한 장 (2026-12-18 사장님 "지방대시보드는 모바일 최적화 가장먼저해")
 *
 * 표 머리 글(번호·메모·고객명…)을 각 칸의 data-label 로 옮겨 적는다. 폰 폭에서는
 * CSS(regional-dashboard-mobile.css)가 줄을 카드로, 칸을 "이름 | 값" 한 줄로 바꿔 그린다.
 * 검색·정렬이 tbody 줄을 새로 그려도 이름이 붙도록 tbody 변화를 지켜본다. PC 화면은 그대로다.
 */
(function () {
    'use strict';

    function headLabels(table) {
        var ths = table.querySelectorAll('thead th');
        return Array.prototype.map.call(ths, function (th) {
            return (th.textContent || '').replace(/\s+/g, ' ').trim();
        });
    }

    function labelRows(tbody, labels) {
        Array.prototype.forEach.call(tbody.rows, function (tr) {
            Array.prototype.forEach.call(tr.cells, function (td, i) {
                if (td.colSpan > 1) {
                    td.setAttribute('data-label', '');
                    return;
                }
                if (labels[i] && td.getAttribute('data-label') !== labels[i]) {
                    td.setAttribute('data-label', labels[i]);
                }
            });
        });
    }

    function init() {
        var tables = document.querySelectorAll('.regional-dashboard .table-responsive > table');
        Array.prototype.forEach.call(tables, function (table) {
            var labels = headLabels(table);
            var tbody = table.tBodies[0];
            if (!labels.length || !tbody) return;
            table.classList.add('regional-mcards');
            labelRows(tbody, labels);
            new MutationObserver(function () { labelRows(tbody, labels); })
                .observe(tbody, { childList: true });
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
