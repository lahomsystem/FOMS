/** 담당자끼리 줄을 모으고 담당자 색을 칠한다. */

/** 담당자(소문자) → 줄 세우는 차례. */
export type ManagerOrder = Record<string, number>;
type ManagerColor = { background: string; text: string };
/** 함께 움직이는 줄 묶음: 주문 줄 · 펼친 줄 · 붙어 다니는 동행 전달 줄. */
type RowGroup = { main: HTMLElement; detail: Element | null; sdRows: HTMLElement[] };

const MANAGER_FALLBACK_COLORS = [
    '#FADADD', '#DCEBFF', '#FFF1BF', '#DDF4E4', '#E8DDF8',
    '#D9F3F0', '#FFE6CC', '#F9D9EC', '#E5F5D2', '#FDE2E4'
];
const DEFAULT_MANAGER_BG_COLOR = '#CCCCCC';
const DEFAULT_MANAGER_TEXT_COLOR = '#000000';

function getManagerCell(tr: Element): HTMLElement | null {
    return tr.querySelector<HTMLElement>('td.manager-cell');
}

function shouldUseServerManagerColor(cell: HTMLElement | null): boolean {
    if (!cell || !cell.dataset.bg) return false;
    if (cell.dataset.bgSource === 'fallback') return false;
    return true;
}

function getManagerFromRow(tr: Element): string {
    const cell = getManagerCell(tr);
    return (cell && (cell.textContent || '').trim()) || '';
}

function normalizeManagerKey(name: string): string {
    return (name && name !== '-') ? name.toLowerCase() : '';
}

function managerSortOrder(tr: Element, sortOrderMap: ManagerOrder): number {
    const name = getManagerFromRow(tr);
    const key = normalizeManagerKey(name);
    if (!key) return 999;
    return sortOrderMap[key] ?? 999;
}

function rowTieBreak(tr: HTMLElement): number {
    if (tr.classList.contains('measurement-row-manual')) {
        return 100000000 + (parseInt(tr.dataset.manualSeq ?? '', 10) || 0);
    }
    return parseInt(tr.dataset.orderId ?? '', 10) || 0;
}

function restoreServerColors(rows: HTMLElement[]): void {
    rows.forEach(function (tr) {
        if (tr.classList.contains('measurement-row-manual')) return;
        const cell = getManagerCell(tr);
        if (!cell) return;
        if (cell.dataset.bg) cell.style.setProperty('background-color', cell.dataset.bg, 'important');
        if (cell.dataset.color) cell.style.setProperty('color', cell.dataset.color, 'important');
    });
}

function buildSortedPairs(tbody: HTMLElement, rows: HTMLElement[], sortOrderMap: ManagerOrder): RowGroup[] {
    const pairs = rows.map(function (tr) {
        const orderId = tr.dataset.orderId || '';
        const next = tr.nextElementSibling as HTMLElement | null;
        const isManual = tr.classList.contains('measurement-row-manual');
        const detailRow =
            !isManual && next && next.classList &&
            next.classList.contains('measurement-detail-row') &&
            (next.dataset.orderId === orderId || next.id === 'detail-' + orderId)
                ? next : null;
        // 동행 전달 줄(tr.meas-sd-row)은 기준 실측 행에 붙어 다닌다 — 빼면 정렬 후 표 맨 위에 혼자 남는다.
        const sdRows = isManual || !orderId ? [] : Array.from(
            tbody.querySelectorAll<HTMLElement>('tr.meas-sd-row[data-ref-order-id="' + orderId + '"]')
        );
        return { main: tr, detail: detailRow, sdRows: sdRows };
    });
    pairs.sort(function (a, b) {
        const sA = managerSortOrder(a.main, sortOrderMap);
        const sB = managerSortOrder(b.main, sortOrderMap);
        if (sA !== sB) return sA - sB;
        const nA = normalizeManagerKey(getManagerFromRow(a.main)) || 'zzz';
        const nB = normalizeManagerKey(getManagerFromRow(b.main)) || 'zzz';
        if (nA !== nB) return nA.localeCompare(nB);
        return rowTieBreak(a.main) - rowTieBreak(b.main);
    });
    return pairs;
}

function buildManagerIndex(rows: HTMLElement[]): string[] {
    const list: string[] = [];
    rows.forEach(function (tr) {
        const key = normalizeManagerKey(getManagerFromRow(tr));
        if (key && list.indexOf(key) === -1) list.push(key);
    });
    return list;
}

function buildManagerColorMap(rows: HTMLElement[], managerIndex: string[]): Record<string, ManagerColor> {
    const colorMap: Record<string, ManagerColor> = {};

    rows.forEach(function (tr) {
        const cell = getManagerCell(tr);
        if (!cell) return;
        const key = normalizeManagerKey(getManagerFromRow(tr));
        if (!key || colorMap[key] || !shouldUseServerManagerColor(cell)) return;

        colorMap[key] = {
            background: cell.dataset.bg ?? '',
            text: cell.dataset.color || DEFAULT_MANAGER_TEXT_COLOR
        };
    });

    managerIndex.forEach(function (key, index) {
        if (colorMap[key]) return;
        colorMap[key] = {
            background: MANAGER_FALLBACK_COLORS[index % MANAGER_FALLBACK_COLORS.length] ?? '',
            text: DEFAULT_MANAGER_TEXT_COLOR
        };
    });

    return colorMap;
}

function applyManagerColors(rows: HTMLElement[], managerColors: Record<string, ManagerColor>): void {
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
function syncDeliveryRowManagers(pairs: RowGroup[]): void {
    pairs.forEach(function (p) {
        if (!p.sdRows || !p.sdRows.length) return;
        const src = getManagerCell(p.main);
        if (!src) return;
        const name = (getManagerFromRow(p.main) || '').trim() || '-';
        const bg = src.style.getPropertyValue('background-color');
        const fg = src.style.getPropertyValue('color');
        p.sdRows.forEach(function (sd) {
            const cell = sd.querySelector<HTMLElement>('td.meas-sd-row__manager');
            if (!cell) return;
            cell.textContent = name;
            if (bg) cell.style.setProperty('background-color', bg, 'important');
            if (fg) cell.style.setProperty('color', fg, 'important');
        });
    });
}

/**
 * 담당자 순으로 줄을 옮기고 담당 칸 색을 칠한다. 화면에 붙지 않은 표에도 쓸 수 있다.
 * 줄이 하나라도 있었으면 true 를 돌려준다.
 */
export function apply(tbody: HTMLElement, sortOrderMap: ManagerOrder): boolean {
    const mainRows = Array.from(tbody.querySelectorAll<HTMLElement>('tr.measurement-row'));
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
