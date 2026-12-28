/** 단가표가 생기기 전 주문의 품목마다 단가표 제품과 옵션을 고른다. 이미 옵션이 있는 품목은 그대로 둔다. */
import { ask } from '../../shell/hub';
import { button, el, part } from '../lib/dom';
import { openOptions, specPicker, type CatalogGroup } from '../lib/option-pick';
import { drawChosen, fixState, hasBlankCustom, toSend, type Chosen } from '../lib/option-rows';

export type Item = Chosen & {
  uid: string; no: number; title?: string; spec?: string; quantity?: number | string; texts?: [string, string][]; filled?: boolean; base: string;
};
export type Order = {
  customer_name?: string; stage: string; confirmed?: boolean; items: Item[];
  catalog?: CatalogGroup[]; products?: { label: string; items?: string[] }[]; tree?: unknown[];
};
type ProductPicker = {
  open(opts: { tree: unknown[]; current: string; onPick: (value: string) => void; title: string; allowCustom: boolean }): void;
};

const SPECIAL = { none: '옵션 없음', later: '상담 후 정함' };

export function draw(root: HTMLElement, order: Order): void {
  const list = part(root, '[data-pof-items]');
  const redraw = function (): void { draw(root, order); };
  list.textContent = '';
  order.items.forEach(function (item) { list.appendChild(itemNode(order, item, redraw)); });
}

function itemNode(order: Order, item: Item, redraw: () => void): HTMLElement {
  const wrap = el('div', 'pp-opt-item foms-pof__item');
  const head = [item.title || '(제품명 없음)', item.spec, item.quantity ? item.quantity + '개' : ''].filter(Boolean).join(' · ');
  wrap.appendChild(el('div', 'pp-opt-item__head', '항목 ' + item.no + ' · ' + head));
  (item.texts || []).forEach(function (t) { wrap.appendChild(el('div', 'pp-opt-legacy', t[0] + ': ' + t[1])); });
  if (item.filled) {
    wrap.appendChild(el('div', 'pp-opt-note', '이미 옵션이 있는 품목입니다(그대로 둡니다).'));
    return wrap;
  }
  const base = button('foms-pof__base' + (item.base ? '' : ' is-empty'), '단가표 제품: ' + (item.base || '골라 주세요 ▾'));
  base.addEventListener('click', function () { pickBase(order, item, base, redraw); });
  wrap.appendChild(base);
  const box = wrap.appendChild(el('div', 'pp-optbox'));
  drawChosen(box, item, SPECIAL, redraw, function () { pickOptions(order, item, redraw); });
  return wrap;
}

/** 협력사가 주문할 때와 같은 세 단 고르기 창을 연다. 분류가 없으면 한 단으로 고른다. */
function pickBase(order: Order, item: Item, anchor: HTMLElement, redraw: () => void): void {
  const title = '단가표 제품 — 항목 ' + item.no;
  const onPick = function (value: string): void {
    item.base = value;
    item.lines = item.lines.filter(function (l) { return !l.only?.length || l.only.includes(value); });
    fixState(item);
    redraw();
  };
  const products = ask<ProductPicker>('PartnerProductPicker');
  if (products && order.tree?.length) {
    products.open({ tree: order.tree, current: item.base, onPick, title, allowCustom: false });
    return;
  }
  specPicker()?.openSingle({ title, anchor, current: item.base, onPick,
    groups: (order.products || []).map(function (g) {
      return { label: g.label, items: (g.items || []).map(function (n) { return { value: n, text: n }; }) };
    }) });
}

function pickOptions(order: Order, item: Item, redraw: () => void): void {
  const picker = specPicker();
  if (!picker) return;
  const special = [{ kind: 'none', label: SPECIAL.none, meta: '' }];
  if (!order.confirmed) special.push({ kind: 'later', label: SPECIAL.later, meta: '협력사가 도면 확인 때 고름' });
  openOptions(picker, item, { no: item.no, product: item.base, catalog: order.catalog, specialLabel: '없거나 아직 모를 때', special }, redraw);
}

/** 보낼 값을 모은다. 덜 고른 품목이 있으면 첫 번째 것의 까닭을 준다. */
export function collect(order: Order): { error: string } | { data: Record<string, object> } {
  const data: Record<string, object> = {};
  for (const item of order.items.filter(function (it) { return !it.filled; })) {
    const error = problem(item);
    if (error) return { error: '항목 ' + item.no + error };
    data[item.uid] = { base: item.base, ...toSend(item) };
  }
  return { data };
}

function problem(item: Item): string {
  if (!item.base) return ': 단가표 제품을 골라 주세요.';
  if (!item.state) return ' 옵션을 골라 주세요. 없으면 "옵션 없음"을 고르면 됩니다.';
  return hasBlankCustom(item) ? ' 커스텀 내용을 적어 주세요.' : '';
}
