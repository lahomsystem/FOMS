/** 현장주소 아래에 덧붙인 글 한 줄. 글자색을 고를 수 있다. */
import type { Html } from '../../shell/html';
import { html, NOTHING, setHtml } from '../../shell/html';

export const EXTRA_ROW = 'li.shipment-site-extra-row';

const COLORS = {
  black: '검정', red: '빨강', blue: '파랑', green: '초록', orange: '주황', purple: '보라', brown: '갈색', navy: '남색',
};

export interface ExtraParts {
  row: HTMLElement;
  view: HTMLElement;
  input: HTMLInputElement;
  color: HTMLSelectElement;
}

/** 고칠 수 없는 사람의 줄에는 입력 칸이 없어 null 이다. */
export function partsOf(row: HTMLElement): ExtraParts | null {
  const view = row.querySelector<HTMLElement>('.site-extra-view');
  const input = row.querySelector<HTMLInputElement>('.site-extra-input');
  const color = row.querySelector<HTMLSelectElement>('.site-extra-color');
  return view && input && color ? { row, view, input, color } : null;
}

export const colorOf = ({ color }: ExtraParts): string => color.value || 'black';

export function paintView(parts: ExtraParts): void {
  parts.view.className = `site-extra-view site-extra-color-${colorOf(parts)}`;
}

export function paintInput(parts: ExtraParts): void {
  const { input } = parts;
  input.dataset.color = colorOf(parts);
  input.className = `${input.className.replace(/\bsite-extra-color-\w+\b/g, '')} site-extra-color-${colorOf(parts)}`;
}

const colorOption = ([value, name]: [string, string]): Html =>
  html`<option value="${value}"${value === 'black' ? html` selected` : NOTHING}>${name}</option>`;

/** 새 줄. 글이 비면 바로 적을 수 있게 입력 칸이 보인다. */
export function newExtraRow(orderId: string, text: string): HTMLLIElement {
  const row = document.createElement('li');
  row.className = `shipment-site-extra-row d-flex gap-1 align-items-center flex-wrap ${text ? 'has-value' : 'editing'}`;
  row.dataset.color = 'black';
  setHtml(row, html`
    <span class="site-extra-view site-extra-color-black">${text}</span>
    <button type="button" class="btn btn-sm btn-outline-danger line-remove-btn" title="삭제">&times;</button>
    <div class="site-extra-edit d-flex gap-1 align-items-center flex-wrap flex-grow-1">
      <input type="text" class="form-control form-control-sm shipment-input site-extra-input flex-grow-1 site-extra-color-black"
        data-key="erp_shipment_site_extra" data-color="black"${text ? html` value="${text}"` : NOTHING} placeholder="추가 주소" style="min-width: 80px;">
      <select class="form-select form-select-sm site-extra-color" style="width: 70px; flex-shrink: 0;" title="글자색">${Object.entries(COLORS).map(colorOption)}</select>
      <button type="button" class="btn btn-sm btn-outline-secondary shipment-btn-load-saved-site-extra-row" data-order-id="${orderId}" title="저장된 주소 불러오기"><i class="fas fa-list"></i></button>
      <button type="button" class="btn btn-sm btn-outline-danger btn-remove-site-extra" title="삭제">&times;</button>
    </div>`);
  return row;
}
