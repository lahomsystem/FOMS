/**
 * 도면 전달 창의 '지금 도면'. 제품마다 시공일이 다른 주문에서, 남는 도면 가운데 제품이 정해지지 않은 것을 묻는다.
 *
 * 새로 보내는 도면의 제품은 비교 칸(drawing_base)이 묻는다.
 */
import { type Html, html, NOTHING, setHtml } from '../../shell/html';
import { type Chosen, currentRows, linked, type LinkView, type Row } from './item-link-rows';

const chosen: Chosen = new Map();

/** 마지막으로 그린 모양. 같으면 다시 그리지 않는다. */
let drawn = '';

/** [전달하기]를 눌러 봤으면 제품을 고르지 않은 줄을 빨갛게 한다. */
let tried = false;

function thumb({ src, name }: Row): Html {
  if (src) return html`<span class="dfx-thumb"><img src="${src}" alt="${name}"></span>`;
  return html`<span class="dfx-thumb">${(/\.([a-z0-9]+)$/i.exec(name)?.[1] ?? '파일').toUpperCase()}</span>`;
}

function chips({ items }: LinkView, { refs }: Row): Html {
  return html`<div class="dfx-pick-chips">${items.map(({ ref, name, day }) => {
    const isOn = refs.includes(ref);
    return html`<button type="button" class="dfx-chip dip-chip${isOn ? ' is-on' : ''}" data-dip-ref="${ref}" aria-pressed="${String(isOn)}">${name}<small>시공 ${day}</small></button>`;
  })}</div>`;
}

function rowHtml(view: LinkView, row: Row): Html {
  const isMissing = tried && !row.refs.length;
  return html`<div class="dip-row${isMissing ? ' is-missing' : ''}" data-dip-key="${row.key}">${thumb(row)}<div class="dip-main">
    <div class="dip-name">${row.name}</div><div class="dip-ask">어느 제품 도면인가요?</div>${chips(view, row)}
    ${isMissing ? html`<div class="dfx-error">제품을 골라 주세요.</div>` : NOTHING}</div></div>`;
}

export const active = (): boolean => linked() !== null;

export function render(): void {
  const now = linked();
  const wrap = document.querySelector<HTMLElement>('#dwTransferModal [data-dip-current]');
  const box = wrap?.querySelector('[data-dip-current-rows]');
  if (!now || !wrap || !box) return;
  const rows = currentRows(now, chosen);
  wrap.hidden = !rows.length;
  const content = html`${rows.map((row) => rowHtml(now.item_link, row))}`;
  if (content.text === drawn && box.childElementCount) return;
  drawn = content.text;
  setHtml(box, content);
}

/** 보내기 전에 본다. 제품을 고르지 않은 줄이 있으면 빨갛게 하고 그 줄로 옮긴 뒤 false 를 준다. */
export function check(): boolean {
  const now = linked();
  if (!now) return true;
  tried = true;
  render();
  if (currentRows(now, chosen).every(({ refs }) => refs.length)) return true;
  document.querySelector('#dwTransferModal .dip-row.is-missing')?.scrollIntoView({ block: 'center' });
  return false;
}

/** 남는 도면마다 고른 제품. 묻지 않는 주문이면 undefined 다. */
export function links(): Record<string, string[]> | undefined {
  const now = linked();
  return now ? Object.fromEntries(currentRows(now, chosen).map(({ key, refs }) => [key, refs])) : undefined;
}

function onClick({ target }: Event): void {
  const chip = target instanceof Element ? target.closest<HTMLElement>('[data-dip-current] [data-dip-ref]') : null;
  const key = chip?.closest<HTMLElement>('[data-dip-key]')?.dataset.dipKey;
  const ref = chip?.dataset.dipRef;
  if (!key || !ref) return;
  const refs = chosen.get(key) ?? [];
  chosen.set(key, refs.includes(ref) ? refs.filter((one) => one !== ref) : [...refs, ref]);
  render();
}

function onOpen({ target }: Event): void {
  if (!(target instanceof Element) || target.id !== 'dwTransferModal') return;
  chosen.clear();
  tried = false;
  drawn = '';
}

/** 비교 칸이 바꿀 도면을 정할 때마다 남는 도면이 달라진다. */
export function startItemLink(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('show.bs.modal', onOpen);
  document.addEventListener('foms:transfer-compare', render);
}
