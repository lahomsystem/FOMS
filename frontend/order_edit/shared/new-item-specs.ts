/** 품목 줄의 규격 칸을 그리고, 줄을 더하고 빼고, 붙여 넣은 규격을 나눈다. */
import { html, type Html, setHtml } from '../../shell/html';
import { htmlAsWritten } from './html-as-written';
import type { OrderItem, SpecRow } from './types';

/** 옛 주문은 규격 줄의 칸 이름이 `w` · `d` · `h` 로 들어 있다. */
interface SavedSpecRow extends SpecRow {
    w?: string | number | null;
    d?: string | number | null;
    h?: string | number | null;
}

/** 저장된 규격 줄. 줄 목록이 없으면 따로 적힌 가로 · 깊이 · 높이를, 그것도 없으면 '가로x깊이x높이' 글을 나눠 쓴다. */
function savedSpecRows(item: OrderItem): SavedSpecRow[] {
    if (Array.isArray(item.spec_rows) && item.spec_rows.length > 0) return item.spec_rows;
    const width = String(item.spec_width || '').trim();
    const depth = String(item.spec_depth || '').trim();
    const height = String(item.spec_height || '').trim();
    if (width || depth || height || !item.spec) {
        return [{ spec_width: width, spec_depth: depth, spec_height: height }];
    }
    const [first = '', second = '', third = ''] = String(item.spec).trim().split(/[xX*×]/).map((part) => part.trim());
    return [{ spec_width: first, spec_depth: second, spec_height: third }];
}

function specFieldHtml(isMobileForm: boolean, name: string, placeholder: string, saved: string | number | null | undefined): Html {
    const value = String(saved ?? '').trim();
    return isMobileForm
        ? html`<textarea class="foms-input foms-tabular erp-autosize-textarea erp-flex-textarea" data-erp="${name}" data-spec-row rows="1" data-erp-min-height="40" placeholder="${placeholder}" lang="ko">${value}</textarea>`
        : html`<input class="form-control form-control-sm" data-erp="${name}" data-spec-row placeholder="${placeholder}" value="${value}" lang="ko">`;
}

/** 규격 한 줄. 가로 칸은 '5700(2402+…)' 처럼 더한 식도 적은 그대로 받는다. */
function specRowHtml(isMobileForm: boolean, saved: SavedSpecRow, showRemove: boolean): Html {
    const widthPlaceholder = isMobileForm
        ? '예: 5700(2402+…) 또는 2352+…'
        : '예: 5700(2402+1864+1638) 또는 2352+2100+2860';
    const width = specFieldHtml(isMobileForm, 'spec_width', widthPlaceholder, saved.spec_width ?? saved.w);
    const depth = specFieldHtml(isMobileForm, 'spec_depth', '깊이', saved.spec_depth ?? saved.d);
    const height = specFieldHtml(isMobileForm, 'spec_height', '높이', saved.spec_height ?? saved.h);
    return htmlAsWritten`<div class="erp-spec-row d-flex flex-wrap gap-2 align-items-end mb-1">
<div class="col-12 erp-spec-w-col"><label class="form-label mb-0 small text-muted">W(가로·총폭)</label>${width}</div>
<div class="col erp-spec-d-col"><label class="form-label mb-0 small text-muted">D(깊이)</label>${depth}</div>
<div class="col erp-spec-h-col"><label class="form-label mb-0 small text-muted">H(높이)</label>${height}</div>
<button type="button" class="btn btn-sm btn-outline-secondary erp-remove-spec-row-btn"${showRemove ? '' : html` style="display:none;"`}><i class="fas fa-minus"></i></button>
</div>`;
}

export function specRowsHtml(isMobileForm: boolean, item: OrderItem): Html {
    const rows = savedSpecRows(item);
    return html`${rows.map((saved) => specRowHtml(isMobileForm, saved, rows.length > 1))}`;
}

/** 가로 칸에 '가로*깊이*높이' 를 붙여 넣으면 세 칸에 나눠 적는다. */
function splitPastedSpec(e: ClipboardEvent, widthInput: HTMLInputElement): void {
    const raw = (e.clipboardData?.getData('text/plain') || '').trim();
    if (!/[*×]/.test(raw)) return;
    const [width, depth, height] = raw.split(/[*×]/).map((part) => part.trim());
    if (!width) return;
    e.preventDefault();
    const specRow = widthInput.closest('.erp-spec-row');
    const put = (name: string, value: string | undefined): void => {
        const field = specRow?.querySelector<HTMLInputElement>(`[data-erp="${name}"]`);
        if (field && value) field.value = value;
    };
    put('spec_width', width);
    put('spec_depth', depth);
    put('spec_height', height);
    widthInput.dispatchEvent(new Event('input', { bubbles: true }));
}

function bindSpecPaste(scope: ParentNode): void {
    scope.querySelectorAll<HTMLInputElement>('[data-erp="spec_width"]').forEach((widthInput) => {
        if (widthInput.dataset.erpSpecPasteBound === '1') return;
        widthInput.dataset.erpSpecPasteBound = '1';
        widthInput.addEventListener('paste', (e: ClipboardEvent) => splitPastedSpec(e, widthInput));
    });
}

/** 규격이 한 줄만 남으면 빼기 단추를 감춘다. */
function showSpecRemoveButtons(container: ParentNode): void {
    const many = container.querySelectorAll('.erp-spec-row').length > 1;
    container.querySelectorAll<HTMLElement>('.erp-remove-spec-row-btn').forEach((button) => {
        button.style.display = many ? '' : 'none';
    });
}

function bindSpecRemove(scope: ParentNode, container: ParentNode): void {
    scope.querySelectorAll('.erp-remove-spec-row-btn').forEach((button) => {
        button.addEventListener('click', () => {
            button.closest('.erp-spec-row')?.remove();
            showSpecRemoveButtons(container);
        });
    });
}

export function bindSpecRows(row: HTMLElement, isMobileForm: boolean): void {
    const container = row.querySelector('.erp-spec-rows');
    if (!container) return;
    row.querySelector('.erp-add-spec-row-btn')?.addEventListener('click', () => {
        const template = document.createElement('div');
        setHtml(template, specRowHtml(isMobileForm, {}, true));
        const added = template.firstElementChild;
        if (!added) return;
        bindSpecRemove(added, container);
        bindSpecPaste(added);
        container.appendChild(added);
        showSpecRemoveButtons(container);
    });
    bindSpecRemove(container, container);
    bindSpecPaste(row);
}
