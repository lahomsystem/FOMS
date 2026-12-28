/*
 * 지방 주문 대시보드 — 폰에서 주문마다 얇은 목록 줄 (2026-12-18 사장님 "지방대시보드 모바일ui를 만들어"
 * → "카드가 너무 커서 보기 힘들어" → "미니멀 리스트형")
 *
 * 1) 표 머리 글(번호·메모·고객명…)을 각 칸의 data-label 로 옮겨 적는다.
 * 2) 줄마다 한 줄 요약(제품 · 설치 12-20 · 상차 12-18)을 data-mc-sum 에 적는다.
 * 3) 폰 폭에서 줄을 누르면 .mc-open 이 붙어 체크리스트 · 날짜 · 메모 · 수정이 펼쳐진다.
 * 그림은 regional-dashboard-mobile.css 가 맡고, PC 화면은 그대로다.
 */
(function () {
    'use strict';

    var PHONE = window.matchMedia ? window.matchMedia('(max-width: 575.98px)') : null;
    var DATE_NAMES = { measurement_date: '실측', scheduled_date: '설치', shipping_scheduled_date: '상차' };

    function headLabels(table) {
        var ths = table.querySelectorAll('thead th');
        return Array.prototype.map.call(ths, function (th) {
            return (th.textContent || '').replace(/\s+/g, ' ').trim();
        });
    }

    function shortDate(v) {
        var m = /^\d{4}-(\d{2})-(\d{2})/.exec(v || '');
        return m ? m[1] + '-' + m[2] : '';
    }

    function summarize(tr) {
        var parts = [];
        var product = tr.querySelector('td[data-label="제품"]');
        if (product) {
            var p = (product.textContent || '').replace(/\s+/g, ' ').trim();
            if (p) parts.push(p);
        }
        Array.prototype.forEach.call(tr.querySelectorAll('input[type="date"][data-field]'), function (inp) {
            var name = DATE_NAMES[inp.getAttribute('data-field')];
            var d = shortDate(inp.value);
            if (name && d) parts.push(name + ' ' + d);
        });
        var asCell = tr.querySelector('td[data-label="AS 접수일"]');
        if (asCell) {
            var a = shortDate((asCell.textContent || '').trim());
            if (a) parts.push('AS ' + a);
        }
        tr.setAttribute('data-mc-sum', parts.join(' · '));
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
            summarize(tr);
        });
    }

    function onTap(ev) {
        if (!PHONE || !PHONE.matches) return;
        var tr = ev.target.closest('table.regional-mcards > tbody > tr');
        if (!tr || tr.querySelector('td[colspan]')) return;
        if (ev.target.closest('input, textarea, select, button, a, label, .form-check')) return;
        tr.classList.toggle('mc-open');
    }

    function onDateChange(ev) {
        var inp = ev.target;
        if (!inp.matches || !inp.matches('table.regional-mcards input[type="date"]')) return;
        var tr = inp.closest('tr');
        if (tr) summarize(tr);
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
        document.addEventListener('click', onTap);
        document.addEventListener('change', onDateChange);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
