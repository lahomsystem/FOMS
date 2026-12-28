/** 그림에 쓸 표에서 주문 하나를 줄로 그린다. 품목마다 시공자가 갈린 주문은 품목마다 줄을 나눈다. */
import { fillCustomerCell, fillLinesCell, fillLoadCell, fillProductCell, styleBodyCell } from './fill-cells';
import type { WorkRow } from './read-rows';

/** 글만 줄마다 적는 칸. */
type TextKey = 'orderer' | 'product' | 'spec' | 'address' | 'construction_time' | 'drawing_managers' | 'construction_workers' | 'manager';

export interface Column {
    key: 'no' | 'customer' | 'load' | TextKey;
    label: string;
    width: number;
    align: 'center' | 'left';
}

// 화면 칸에서 단추만 있는 '상세'를 빼고 '번호'를 더했다. 주소는 남는 너비를 쓰므로 0 으로 둔다.
export const COLUMNS: readonly Column[] = [
    { key: 'no', label: '번호', width: 70, align: 'center' },
    { key: 'customer', label: '고객', width: 200, align: 'center' },
    { key: 'orderer', label: '대리점', width: 150, align: 'center' },
    { key: 'product', label: '제품', width: 240, align: 'left' },
    { key: 'spec', label: '규격(W/300)', width: 110, align: 'center' },
    { key: 'load', label: '상차', width: 70, align: 'center' },
    { key: 'address', label: '현장주소', width: 0, align: 'left' },
    { key: 'construction_time', label: '시공시간', width: 120, align: 'center' },
    { key: 'drawing_managers', label: '도면담당', width: 130, align: 'center' },
    { key: 'construction_workers', label: '시공자', width: 130, align: 'center' },
    { key: 'manager', label: '담당자', width: 120, align: 'center' },
];

/** 번호와 고객 칸을 채운다. 다른 칸이면 false. */
function fillNameCell(doc: Document, td: HTMLElement, key: Column['key'], item: WorkRow, no: number): key is 'no' | 'customer' {
    if (key === 'no') {
        td.textContent = String(no);
        td.style.fontWeight = '700';
        return true;
    }
    if (key !== 'customer') return false;
    fillCustomerCell(doc, td, item);
    return true;
}

function buildWholeRow(doc: Document, item: WorkRow, no: number): HTMLElement {
    const tr = doc.createElement('tr');
    COLUMNS.forEach(({ key, align }, idx) => {
        const td = doc.createElement('td');
        styleBodyCell(td, idx, align);
        tr.appendChild(td);
        if (fillNameCell(doc, td, key, item, no)) return;
        if (key === 'load') fillLoadCell(doc, td, item.load);
        else if (key === 'product') fillProductCell(doc, td, item.product);
        else fillLinesCell(doc, td, item[key]);
        if (key !== 'construction_workers') return;
        if (item.worker_bg_color) td.style.backgroundColor = item.worker_bg_color;
        if (item.worker_text_color) td.style.color = item.worker_text_color;
    });
    return tr;
}

/** 품목마다 나눠 적는 칸인지. 상차는 품목 수만큼 읽었을 때만 나눈다. */
function isPerItem(key: Column['key'], item: WorkRow, lines: number): boolean {
    if (key === 'load') return item.load.length === lines;
    return key === 'product' || key === 'spec' || key === 'construction_workers';
}

/** 같은 사람이 이어진 품목 수. */
function sameWorkerRun(workers: string[], from: number): number {
    let run = 1;
    while (from + run < workers.length && workers[from + run] === workers[from]) run += 1;
    return run;
}

function buildItemRow(doc: Document, item: WorkRow, no: number, workers: string[], line: number): HTMLElement {
    const tr = doc.createElement('tr');
    COLUMNS.forEach(({ key, align }, idx) => {
        const perItem = isPerItem(key, item, workers.length);
        if (line > 0 && !perItem) return;
        if (line > 0 && key === 'construction_workers' && workers[line] === workers[line - 1]) return;
        const td = doc.createElement('td');
        styleBodyCell(td, idx, align);
        tr.appendChild(td);
        if (!perItem) td.rowSpan = workers.length;
        if (fillNameCell(doc, td, key, item, no)) return;
        if (key === 'load') {
            fillLoadCell(doc, td, perItem ? item.load.slice(line, line + 1) : item.load);
        } else if (key === 'construction_workers') {
            const run = sameWorkerRun(workers, line);
            if (run > 1) td.rowSpan = run;
            fillLinesCell(doc, td, workers.slice(line, line + 1).filter(Boolean));
        } else {
            fillLinesCell(doc, td, [item[key][line] ?? '']);
        }
    });
    return tr;
}

/** 제품 · 규격 줄 수가 시공자 수와 다르면 어느 품목의 것인지 알 수 없으니 나누지 않는다. */
export function buildWorkRows(doc: Document, item: WorkRow, no: number): HTMLElement[] {
    const workers = item.item_workers;
    if (!workers || item.product.length !== workers.length || item.spec.length !== workers.length) return [buildWholeRow(doc, item, no)];
    return workers.map((_, line) => buildItemRow(doc, item, no, workers, line));
}
