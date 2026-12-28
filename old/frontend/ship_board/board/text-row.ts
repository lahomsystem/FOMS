/** 시공시간 · 도면담당자 · 시공자 칸의 한 줄. 글을 누르면 입력 칸으로 바뀐다. */
import { html, NOTHING, setHtml } from '../../shell/html';

/** 저장할 주문과 칸이 적힌 목록. */
export const LIST = '.shipment-edit-list[data-order-id][data-field]';
export const ROW = '.shipment-text-row';
export const INPUT = '.shipment-text-input';
export const LOAD = '.shipment-btn-load-saved-text-row';
export const REMOVE = '.btn-remove-shipment-text-row';

const VIEW_CLASSES: Record<string, string> = {
  construction_workers: 'shipment-text-view worker-view',
  drawing_managers: 'shipment-text-view drawing-manager-view',
};

/** 시공시간처럼 값을 하나만 적는 칸. 비어도 줄이 남는다. */
export const isSingle = (list: HTMLElement): boolean => list.dataset.single === 'true';

/** 오전은 파랑, 오후는 분홍으로 보인다. '종일'처럼 때를 알 수 없으면 색이 없다. */
function timeTone(text: string): string {
  if (text.includes('오후')) return 'pm';
  if (text.includes('오전')) return 'am';
  const hour = Number(/(\d{1,2})\s*(?::|시)/.exec(text)?.[1] ?? NaN);
  if (Number.isNaN(hour) || hour > 23) return '';
  return hour < 12 ? 'am' : 'pm';
}

/** 서버가 그린 시공시간에 색을 다시 정한다. 서버는 '14:00' 같은 숫자를 보지 않는다. */
export function tintTimes(): void {
  for (const view of document.querySelectorAll('.shipment-text-view[data-time-tone]')) {
    view.setAttribute('data-time-tone', timeTone(view.textContent ?? ''));
  }
}

/** 입력 칸에 적은 값을 보이는 글로 옮기고 그 값을 돌려준다. */
export function showTyped(list: HTMLElement, row: HTMLElement, input: HTMLInputElement): string {
  const value = input.value.trim();
  const view = row.querySelector('.shipment-text-view');
  if (view) view.textContent = value;
  if (view?.hasAttribute('data-time-tone')) view.setAttribute('data-time-tone', timeTone(value));
  row.classList.toggle('has-value', Boolean(value));
  row.classList.toggle('editing', !value && !isSingle(list));
  row.classList.toggle('is-empty', !value && isSingle(list));
  return value;
}

/** [+] 를 누르면 생기는 빈 줄. */
export function emptyRow({ dataset }: HTMLElement): HTMLLIElement {
  const { orderId, field = '', emptyPlaceholder, placeholder, datalistId } = dataset;
  const row = document.createElement('li');
  row.className = 'shipment-text-row editing';
  setHtml(row, html`
    <span class="${VIEW_CLASSES[field] ?? 'shipment-text-view'}"${emptyPlaceholder ? html` data-empty-placeholder="${emptyPlaceholder}"` : NOTHING}></span>
    <div class="shipment-text-edit input-group input-group-sm flex-nowrap">
      <input type="text" class="form-control form-control-sm shipment-text-input" data-order-id="${orderId}" data-field="${field}" value=""
        placeholder="${placeholder}"${datalistId ? html` list="${datalistId}"` : NOTHING}>
      <button type="button" class="btn btn-sm btn-outline-secondary shipment-btn-load-saved-text-row" title="저장된 값 불러오기"><i class="fas fa-list"></i></button>
      <button type="button" class="btn btn-sm btn-outline-danger btn-remove-shipment-text-row" title="삭제">&times;</button>
    </div>`);
  return row;
}
