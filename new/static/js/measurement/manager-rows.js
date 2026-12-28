/**
 * 실측 표의 담당자 정렬 · 색 칠하기. PC 표(dashboard.js)와 태블릿 이미지 저장(image-export-table.js)이
 * 같은 순서 · 같은 색을 내도록 한곳에 둔다.
 */
(function () {
    'use strict';

    const MANAGER_FALLBACK_COLORS = [
        '#FADADD', '#DCEBFF', '#FFF1BF', '#DDF4E4', '#E8DDF8',
        '#D9F3F0', '#FFE6CC', '#F9D9EC', '#E5F5D2', '#FDE2E4'
    ];
    const DEFAULT_MANAGER_BG_COLOR = '#CCCCCC';
    const DEFAULT_MANAGER_TEXT_COLOR = '#000000';


    // ── 공통 헬퍼 ──

    function getManagerCell(tr) {
        return tr.querySelector('td.manager-cell');
    }

    function shouldUseServerManagerColor(cell) {
        if (!cell || !cell.dataset.bg) return false;
        if (cell.dataset.bgSource === 'fallback') return false;
        return true;
    }

    function getManagerFromRow(tr) {
        const cell = getManagerCell(tr);
        return (cell && (cell.textContent || '').trim()) || '';
    }

    function normalizeManagerKey(name) {
        return (name && name !== '-') ? name.toLowerCase() : '';
    }

    function managerSortOrder(tr, sortOrderMap) {
        var name = getManagerFromRow(tr);
        var key = normalizeManagerKey(name);
        if (!key) return 999;
        return sortOrderMap[key] != null ? sortOrderMap[key] : 999;
    }

    function rowTieBreak(tr) {
        if (tr.classList.contains('measurement-row-manual')) {
            return 100000000 + (parseInt(tr.dataset.manualSeq, 10) || 0);
        }
        return parseInt(tr.dataset.orderId, 10) || 0;
    }

    // ── 담당자 정렬·색상 (책임 분리) ──

    function restoreServerColors(rows) {
        rows.forEach(function (tr) {
            if (tr.classList.contains('measurement-row-manual')) return;
            const cell = getManagerCell(tr);
            if (!cell) return;
            if (cell.dataset.bg) cell.style.setProperty('background-color', cell.dataset.bg, 'important');
            if (cell.dataset.color) cell.style.setProperty('color', cell.dataset.color, 'important');
        });
    }

    function buildSortedPairs(tbody, rows, sortOrderMap) {
        const pairs = rows.map(function (tr) {
            const orderId = tr.dataset.orderId || '';
            const next = tr.nextElementSibling;
            const isManual = tr.classList.contains('measurement-row-manual');
            const detailRow =
                !isManual && next && next.classList &&
                next.classList.contains('measurement-detail-row') &&
                (next.dataset.orderId === orderId || next.id === 'detail-' + orderId)
                    ? next : null;
            // 동행 전달 줄(tr.meas-sd-row)은 기준 실측 행에 붙어 다닌다 — 빼면 정렬 후 표 맨 위에 혼자 남는다.
            const sdRows = isManual || !orderId ? [] : Array.from(
                tbody.querySelectorAll('tr.meas-sd-row[data-ref-order-id="' + orderId + '"]')
            );
            return { main: tr, detail: detailRow, sdRows: sdRows };
        });
        pairs.sort(function (a, b) {
            var sA = managerSortOrder(a.main, sortOrderMap);
            var sB = managerSortOrder(b.main, sortOrderMap);
            if (sA !== sB) return sA - sB;
            var nA = normalizeManagerKey(getManagerFromRow(a.main)) || 'zzz';
            var nB = normalizeManagerKey(getManagerFromRow(b.main)) || 'zzz';
            if (nA !== nB) return nA.localeCompare(nB);
            return rowTieBreak(a.main) - rowTieBreak(b.main);
        });
        return pairs;
    }

    function buildManagerIndex(rows) {
        const list = [];
        rows.forEach(function (tr) {
            const key = normalizeManagerKey(getManagerFromRow(tr));
            if (key && list.indexOf(key) === -1) list.push(key);
        });
        return list;
    }

    function buildManagerColorMap(rows, managerIndex) {
        const colorMap = {};

        rows.forEach(function (tr) {
            const cell = getManagerCell(tr);
            if (!cell) return;
            const key = normalizeManagerKey(getManagerFromRow(tr));
            if (!key || colorMap[key] || !shouldUseServerManagerColor(cell)) return;

            colorMap[key] = {
                background: cell.dataset.bg,
                text: cell.dataset.color || DEFAULT_MANAGER_TEXT_COLOR
            };
        });

        managerIndex.forEach(function (key, index) {
            if (colorMap[key]) return;
            colorMap[key] = {
                background: MANAGER_FALLBACK_COLORS[index % MANAGER_FALLBACK_COLORS.length],
                text: DEFAULT_MANAGER_TEXT_COLOR
            };
        });

        return colorMap;
    }

    function applyManagerColors(rows, managerColors) {
        rows.forEach(function (tr) {
            const cell = getManagerCell(tr);
            if (!cell) return;
            const managerName = getManagerFromRow(tr);
            const key = normalizeManagerKey(managerName);
            const colorSet = key ? managerColors[key] : null;
            const background = colorSet ? colorSet.background : DEFAULT_MANAGER_BG_COLOR;
            const textColor = colorSet ? colorSet.text : DEFAULT_MANAGER_TEXT_COLOR;

            cell.setAttribute('data-manager-bg-color', background);
            cell.style.setProperty('--manager-bg-color', background);
            cell.style.setProperty('background-color', background, 'important');
            cell.style.setProperty('color', textColor, 'important');
            tr.dataset.manager = managerName || '';
        });
    }

    // 동행 전달 줄의 담당 칸 = 묶인 실측 행 담당(이름·색). 실측 행 담당을 고치면 다음 정렬 때 같이 바뀐다.
    function syncDeliveryRowManagers(pairs) {
        pairs.forEach(function (p) {
            if (!p.sdRows || !p.sdRows.length) return;
            const src = getManagerCell(p.main);
            if (!src) return;
            const name = (getManagerFromRow(p.main) || '').trim() || '-';
            const bg = src.style.getPropertyValue('background-color');
            const fg = src.style.getPropertyValue('color');
            p.sdRows.forEach(function (sd) {
                const cell = sd.querySelector('td.meas-sd-row__manager');
                if (!cell) return;
                cell.textContent = name;
                if (bg) cell.style.setProperty('background-color', bg, 'important');
                if (fg) cell.style.setProperty('color', fg, 'important');
            });
        });
    }

    /**
     * 담당자 순으로 줄을 옮기고 담당 칸 색을 칠한다. 화면에 붙지 않은 표에도 쓸 수 있다.
     * @param {HTMLElement} tbody
     * @param {Object<string, number>} sortOrderMap - 담당자(소문자) → 순서
     * @returns {boolean} 줄이 하나라도 있었으면 true
     */
    function apply(tbody, sortOrderMap) {
        const mainRows = Array.from(tbody.querySelectorAll('tr.measurement-row'));
        if (!mainRows.length) return false;

        restoreServerColors(mainRows);

        const pairs = buildSortedPairs(tbody, mainRows, sortOrderMap);
        pairs.forEach(function (p) {
            tbody.appendChild(p.main);
            if (p.detail) tbody.appendChild(p.detail);
            (p.sdRows || []).forEach(function (sd) { tbody.appendChild(sd); });
        });

        const managerIndex = buildManagerIndex(mainRows);
        const managerColors = buildManagerColorMap(mainRows, managerIndex);
        applyManagerColors(mainRows, managerColors);
        syncDeliveryRowManagers(pairs);
        return true;
    }

    window.FomsMeasManagerRows = { apply: apply };
})();
