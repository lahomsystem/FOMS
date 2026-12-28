/** 손으로 넣은 줄 하나를 그리고, 그 줄에 적힌 글을 다시 읽는다. */

import { html, setHtml } from '../../shell/html';

/** 손 줄의 칸 글. 브라우저에 남긴 옛 기록에는 빠진 칸이 있을 수 있다. */
export type ManualFields = {
    customer?: string;
    orderer?: string;
    address?: string;
    phone?: string;
    measTime?: string;
    product?: string;
    manager?: string;
};

/** 손 줄이 놓일 자리: 줄 번호 · 넣은 차례 · 바로 위 주문 번호. */
export type ManualPlace = { id?: string | null; seq: number; afterOrderId?: string };

export function scrapeManualRow(tr: Element): Required<ManualFields> {
    function txt(sel: string): string {
        const el = tr.querySelector(sel);
        return el ? (el.textContent || '').trim() : '';
    }
    return {
        customer: txt('td[data-field="customer"]'),
        orderer: txt('td[data-field="orderer"]'),
        address: txt('td[data-field="address"]'),
        phone: txt('td[data-field="phone"]'),
        measTime: txt('td[data-field="meas_time"]'),
        product: txt('td[data-field="product"]'),
        manager: txt('td[data-field="manager"]')
    };
}

function newManualId(): string {
    return typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : String(Date.now()) + '-' + String(Math.random());
}

function orDash(text: string | null | undefined): string {
    return text != null && text !== '' ? text : '-';
}

export function createManualRowElement(fields: ManualFields, place: ManualPlace): HTMLTableRowElement {
    const tr = document.createElement('tr');
    tr.className = 'measurement-row measurement-row-manual';
    tr.dataset.manualRow = 'true';
    tr.dataset.manualId = place.id || newManualId();
    tr.dataset.manualSeq = String(place.seq);
    tr.dataset.afterAnchorOrderId = place.afterOrderId || '';
    tr.dataset.isErp = 'false';
    tr.dataset.orderId = '';
    tr.dataset.manager = '';
    setHtml(tr, html`
        <td class="text-center meas-cell-line" data-label="상세"><button type="button" class="btn btn-sm btn-outline-danger measurement-manual-delete" title="수동 행 삭제"><i class="fas fa-times"></i></button></td>
        <td data-field="customer" data-label="고객" class="editable-cell meas-cell-line meas-cell-customer">${orDash(fields.customer)}</td>
        <td data-field="orderer" data-label="발주사" class="editable-cell meas-cell-line">${orDash(fields.orderer)}</td>
        <td data-field="address" data-label="주소" class="editable-cell cell-wrap measurement-address-cell meas-cell-line">${orDash(fields.address)}</td>
        <td data-field="phone" data-label="전화번호" class="editable-cell meas-cell-line">${orDash(fields.phone)}</td>
        <td data-field="meas_time" data-label="시간" class="editable-cell meas-cell-line">${orDash(fields.measTime)}</td>
        <td data-field="product" data-label="제품" class="editable-cell cell-wrap measurement-product-cell meas-cell-line">${orDash(fields.product)}</td>
        <td data-field="manager" data-label="담당자" class="editable-cell manager-cell" data-bg="#CCCCCC" data-color="#000000">${orDash(fields.manager)}</td>
    `);
    return tr;
}
