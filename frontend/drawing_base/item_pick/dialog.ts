/** 도면을 크게 보며 어느 제품 도면인지 고르는 창. 창은 처음 열 때 문서에 붙인다. */
import { type Html, html, NOTHING, setHtml } from '../../shell/html';
import { showModal } from '../../shell/shared-scripts';
import { type Item, items, type Old, olds } from '../compare/form';
import { attr, targetOf } from '../customer/dom';
import { changeOrder, reloadWithToast } from '../items/change-order';
import { modalRoot } from '../items/modal-root';

const MODAL_ID = 'dwItemPickModal';

const picking = { orderId: '', key: '', number: '', version: '', refs: [] as string[] };
let isBusy = false;
let error = '';

const modal = (): HTMLElement => modalRoot(MODAL_ID, 'dwItemPickTitle');

const file = (): Old | undefined => olds().find(({ key }) => key === picking.key);

function picture(): Html {
  const shown = file();
  if (!shown) return NOTHING;
  if (shown.isPicture) return html`<img class="dip-picture" src="${shown.big}" alt="도면 ${picking.number}">`;
  return html`<p class="dip-picture is-file"><a class="btn btn-outline-primary" href="${shown.big}" target="_blank" rel="noopener">도면 열어 보기</a></p>`;
}

function chip({ ref, name, day }: Item): Html {
  const isOn = picking.refs.includes(ref);
  return html`<button type="button" class="dip-chip${isOn ? ' is-on' : ''}" data-dip-item="${ref}" aria-pressed="${String(isOn)}">${name}${day ? html`<small> 시공 ${day}</small>` : NOTHING}</button>`;
}

function draw(): void {
  const isReady = picking.refs.length > 0 && !isBusy;
  setHtml(modal(), html`<div class="modal-dialog modal-lg modal-dialog-centered modal-dialog-scrollable modal-fullscreen-sm-down"><div class="modal-content"><div class="modal-header">
    <h5 class="modal-title" id="dwItemPickTitle">도면 ${picking.number} · 어느 제품 도면인가요?</h5>
    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="닫기"></button>
  </div><div class="modal-body">${picture()}
    <div class="dip-items">${items().map(chip)}</div>
    <p class="dip-hint">도면 한 장에 제품이 여러 개 있으면 모두 골라 주세요.</p>
    ${error ? html`<div class="alert alert-danger py-2 mb-0" role="alert" data-foms-no-autodismiss>${error}</div>` : NOTHING}
  </div><div class="modal-footer">
    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">취소</button>
    <button type="button" class="btn btn-primary" data-dip-save${isReady ? NOTHING : html` disabled`}>저장</button>
  </div></div></div>`);
}

function open(opener: Element): void {
  Object.assign(picking, {
    orderId: attr(opener, 'data-order-id'),
    key: attr(opener, 'data-key'),
    number: attr(opener, 'data-number'),
    version: attr(opener, 'data-mutation-version'),
  });
  picking.refs = [...file()?.refs ?? []];
  isBusy = false;
  error = '';
  draw();
  showModal(modal());
}

function toggle(ref: string): void {
  picking.refs = picking.refs.includes(ref) ? picking.refs.filter((one) => one !== ref) : [...picking.refs, ref];
  draw();
  [...modal().querySelectorAll<HTMLElement>('[data-dip-item]')].find(({ dataset }) => dataset.dipItem === ref)?.focus({ preventScroll: true });
}

async function save(): Promise<void> {
  if (isBusy) return;
  isBusy = true;
  draw();
  const { orderId, key, refs, version, number } = picking;
  error = await changeOrder(`/api/orders/${encodeURIComponent(orderId)}/drawing/files/item`, { key, items: refs }, version, 'dip');
  if (!error) {
    reloadWithToast(`도면 ${number}의 제품을 저장했습니다`);
    return;
  }
  isBusy = false;
  draw();
}

function onClick(event: Event): void {
  const clicked = targetOf(event);
  const opener = clicked?.closest('[data-dip]');
  if (opener) {
    event.preventDefault();
    open(opener);
    return;
  }
  const item = clicked?.closest<HTMLElement>('[data-dip-item]');
  if (item) toggle(item.dataset.dipItem ?? '');
  else if (clicked?.closest('[data-dip-save]')) void save();
}

export function startItemPick(): void {
  document.addEventListener('click', onClick);
}
