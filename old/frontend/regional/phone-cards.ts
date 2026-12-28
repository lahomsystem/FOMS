/** 폰에서 주문마다 얇은 한 줄로 보여 주고, 누르면 나머지 칸을 펼친다. */

import { listen } from '../shell/listen';

const PHONE = window.matchMedia ? window.matchMedia('(max-width: 575.98px)') : null;
const DATE_NAMES: Record<string, string> = { measurement_date: '실측', scheduled_date: '설치', shipping_scheduled_date: '상차' };

function headLabels(table: HTMLTableElement): string[] {
    const ths = table.querySelectorAll('thead th');
    return Array.prototype.map.call(ths, function (th: HTMLElement) {
        return (th.textContent || '').replace(/\s+/g, ' ').trim();
    }) as string[];
}

function shortDate(v: string): string {
    const m = /^\d{4}-(\d{2})-(\d{2})/.exec(v || '');
    return m ? m[1] + '-' + m[2] : '';
}

function summarize(tr: HTMLTableRowElement): void {
    const parts: string[] = [];
    const product = tr.querySelector('td[data-label="제품"]');
    if (product) {
        const p = (product.textContent || '').replace(/\s+/g, ' ').trim();
        if (p) parts.push(p);
    }
    Array.prototype.forEach.call(tr.querySelectorAll('input[type="date"][data-field]'), function (inp: HTMLInputElement) {
        const name = DATE_NAMES[inp.getAttribute('data-field') as string];
        const d = shortDate(inp.value);
        if (name && d) parts.push(name + ' ' + d);
    });
    const asCell = tr.querySelector('td[data-label="AS 접수일"]');
    if (asCell) {
        const a = shortDate((asCell.textContent || '').trim());
        if (a) parts.push('AS ' + a);
    }
    tr.setAttribute('data-mc-sum', parts.join(' · '));
}

function labelRows(tbody: HTMLTableSectionElement, labels: string[]): void {
    Array.prototype.forEach.call(tbody.rows, function (tr: HTMLTableRowElement) {
        Array.prototype.forEach.call(tr.cells, function (td: HTMLTableCellElement, i: number) {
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

function onTap(ev: MouseEvent): void {
    if (!PHONE || !PHONE.matches) return;
    const target = ev.target as Element;
    const tr = target.closest('table.regional-mcards > tbody > tr');
    if (!tr || tr.querySelector('td[colspan]')) return;
    if (target.closest('input, textarea, select, button, a, label, .form-check')) return;
    tr.classList.toggle('mc-open');
}

function onDateChange(ev: Event): void {
    const inp = ev.target as HTMLInputElement;
    if (!inp.matches || !inp.matches('table.regional-mcards input[type="date"]')) return;
    const tr = inp.closest('tr');
    if (tr) summarize(tr);
}

/** 표마다 칸 이름과 한 줄 요약을 적고 누르기를 단다. `leaving` 은 화면을 떠날 때 문서에 단 것을 거둔다. */
export function init(leaving: AbortSignal): void {
    const tables = document.querySelectorAll('.regional-dashboard .table-responsive > table');
    Array.prototype.forEach.call(tables, function (table: HTMLTableElement) {
        const labels = headLabels(table);
        const tbody = table.tBodies[0];
        if (!labels.length || !tbody) return;
        table.classList.add('regional-mcards');
        labelRows(tbody, labels);
        new MutationObserver(function () { labelRows(tbody, labels); })
            .observe(tbody, { childList: true });
    });
    listen(leaving, document, 'click', onTap);
    listen(leaving, document, 'change', onDateChange);
}
