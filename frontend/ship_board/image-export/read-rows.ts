/** 화면의 출고 표를 위에서부터 읽어 그림에 그릴 줄로 만든다. */
import type { Customer } from './cell-text';
import { addressLines, cellLines, customerValue, itemWorkers, loadPlaces, productLines, specLines } from './cell-text';

export interface WorkRow {
    group: false;
    is_as: boolean;
    customer: Customer;
    orderer: string[];
    product: string[];
    spec: string[];
    /** 품목마다 상차 공장 번호. */
    load: number[][];
    address: string[];
    construction_time: string[];
    drawing_managers: string[];
    construction_workers: string[];
    /** 품목마다 시공자가 갈린 주문만 품목 차례대로. 그 밖은 null. */
    item_workers: string[] | null;
    worker_bg_color: string;
    worker_text_color: string;
    manager: string[];
}

export type ExportRow = WorkRow | { group: true; label: string };

/** 화면 상차 요약 한 줄(.shipment-load-summary 의 data-ls 숫자). 없으면 ''. */
export function loadSummaryText(): string {
    const box = document.querySelector('[data-load-summary]');
    if (!box) return '';
    const n = (k: string): string => (box.querySelector('[data-ls="' + k + '"]')?.textContent ?? '').trim();
    const homes = n('homes');
    if (!homes) return '';
    return '상차 ' + homes + '건 · 제품 ' + n('items') + '개 · ① ' + n('one') + '건 · ② ' + n('two')
        + '건 · 두 곳 들르는 건 ' + n('both');
}

/** 그룹 밴드 행 라벨(시공팀 · 합계 · 건수 · 잔여). */
function groupLabel(tr: Element): string {
    const parts: string[] = [];
    ['.shipment-grp-team', '.shipment-grp-sum', '.shipment-grp-count', '.shipment-grp-other', '.shipment-grp-remain']
        .forEach((sel) => {
            tr.querySelectorAll(sel).forEach((el) => {
                const t = (el.textContent || '').replace(/\s+/g, ' ').trim();
                if (t) parts.push(t);
            });
        });
    return parts.join(' · ');
}

/** 데이터 행 1건의 캡처용 값. */
function extractRow(tr: Element): WorkRow {
    const isAs = tr.getAttribute('data-as') === '1';
    const workerTd = tr.querySelector('td[data-col-key="construction_workers"]');
    return {
        group: false,
        is_as: isAs,
        customer: customerValue(tr.querySelector('td[data-label="고객"]')),
        orderer: cellLines(tr.querySelector('td[data-label="대리점(발주사)"]')),
        product: productLines(tr.querySelector('td[data-label="제품"]'), isAs),
        spec: specLines(tr.querySelector('td[data-col-key="spec"]'), isAs),
        load: loadPlaces(tr.querySelector('td[data-col-key="load"]'), isAs),
        address: addressLines(tr.querySelector('td[data-col-key="address"]')),
        construction_time: cellLines(tr.querySelector('td[data-label="시공시간"]')),
        drawing_managers: cellLines(tr.querySelector('td[data-label="도면담당자"]')),
        construction_workers: cellLines(workerTd),
        item_workers: itemWorkers(workerTd),
        worker_bg_color: workerTd ? (workerTd.getAttribute('data-worker-bg-color') || '') : '',
        worker_text_color: workerTd ? (workerTd.getAttribute('data-worker-text-color') || '') : '',
        manager: cellLines(tr.querySelector('td[data-label="담당자"]'))
    };
}

/** 화면 행을 DOM 순서 그대로 수집(화면=이미지 동일 원칙, 재정렬 금지). */
function collectRows(table: Element, skipHidden: boolean): ExportRow[] {
    const items: ExportRow[] = [];
    table.querySelectorAll<HTMLElement>('tbody > tr').forEach((tr) => {
        // '별도 시공' 묶음 머리는 PC 화면에서 숨어도 그림에 늘 싣는다. 그 아래 줄이 우리 시공이 아님을 그림에서도 알아야 한다.
        if (skipHidden && tr.offsetParent === null && !tr.hasAttribute('data-ship-sep-head')) return;
        if (tr.classList.contains('shipment-grp-row')) {
            const label = groupLabel(tr);
            if (label) items.push({ group: true, label: label });
            return;
        }
        if (!tr.classList.contains('shipment-row')) return; // '데이터가 없습니다' 등
        items.push(extractRow(tr));
    });
    return items;
}

/**
 * 캡처 대상 행. 기본은 보이는 행만(필터·코호트 은닉 제외)이지만, 태블릿 가로
 * 코호트처럼 PC 테이블 래퍼째 숨겨진 상태에서는 전부 숨김으로 보여 0건이 되므로
 * 그때만 숨김 필터를 끄고 전체 행을 쓴다.
 */
export function collectExportRows(table: Element): ExportRow[] {
    const rows = collectRows(table, true);
    const hasData = rows.some((r) => !r.group);
    if (hasData) return rows;
    if (!table.querySelector('tbody > tr.shipment-row')) return rows;
    return collectRows(table, false);
}
