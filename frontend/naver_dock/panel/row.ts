/** 원본 상품 한 줄. */

import { effectiveMain, householdFact } from '../dock';
import type { Dock } from '../dock';
import { dockChipsOf } from '../fill/chips';
import { mainsInItemOrder } from '../fill/items';
import { button, el } from '../lib/dom';
import type { Row } from '../types';
import { buildAmountChip } from './amounts';

/** 어느 네이버 주문의 것인지 적는다. 주문번호가 하나뿐이면 적지 않는다. */
export function buildHouseholdChip(dock: Dock, orderNo: string | null | undefined): HTMLElement | null {
  if (dock.households.length < 2) return null;
  const fact = householdFact(dock, orderNo);
  if (!fact) return null;
  const tail = fact.order_no ? ` …${fact.order_no.slice(-4)}` : '';
  const chip = el('span', 'naver-dock-hh' + (fact.superseded ? ' is-superseded' : ''), (fact.label || '주문번호') + tail);
  if (fact.order_no) chip.title = `네이버 주문번호 ${fact.order_no}`;
  return chip;
}

function buildCheckbox(row: Row): HTMLInputElement {
  const checkbox = document.createElement('input');
  checkbox.type = 'checkbox';
  checkbox.checked = !!row.checked;
  checkbox.setAttribute('aria-label', '반영 표시');
  checkbox.setAttribute('data-naver-dock-check', String(row.link_id));
  return checkbox;
}

/** 묶음 머리에 적힌 주문과 다른 주문의 줄에만 주문번호를 단다. */
function buildTitle(dock: Dock, row: Row, groupNo: string | null | undefined): HTMLElement {
  const title = el('div', 'naver-dock-row-title', row.role === 'main' ? '본품 옵션 원문' : (row.product_name || '(이름 없음)'));
  title.appendChild(buildAmountChip(row));
  const house = row.external_order_no !== groupNo ? buildHouseholdChip(dock, row.external_order_no) : null;
  if (house) title.appendChild(house);
  return title;
}

function sourceText(row: Row): string {
  if (row.role === 'main') return row.option_text || '(옵션 없음)';
  return [row.product_name, row.option_text].filter(Boolean).join(' — ') || '(원문 없음)';
}

function option(value: string, text: string): HTMLOptionElement {
  const node = el('option', '', text) as HTMLOptionElement;
  node.value = value;
  return node;
}

/** 이름이 같은 본품은 꼬리표를 앞에 붙인다. 뒤에 붙이면 좁은 칸에서 잘려 구별되지 않는다. */
function buildAssign(dock: Dock, row: Row): HTMLSelectElement {
  const select = document.createElement('select');
  select.className = 'naver-dock-assign' + (effectiveMain(row) ? '' : ' is-unset');
  select.setAttribute('data-naver-dock-assign', String(row.link_id));
  select.appendChild(option('', '⚠ 본품 선택…'));
  for (const main of mainsInItemOrder(document, dock.mains)) {
    const choice = option(main.external_id, main.qualifier ? `${main.qualifier} · ${main.label}` : main.label);
    if (main.qualifier) choice.title = main.label;
    select.appendChild(choice);
  }
  select.appendChild(option(dock.assignCommon, '공통(주문 전체)'));
  select.value = effectiveMain(row) || '';
  return select;
}

/** `⤵` 는 칸에 넣는 단추이고 `📋` 는 복사만 하는 단추다. */
function buildActions(dock: Dock, row: Row): HTMLElement {
  const actions = el('div', 'naver-dock-acts');
  for (const chip of dockChipsOf(row)) {
    const copy = button('naver-dock-copy', (chip.target ? '⤵ ' : '📋 ') + chip.value);
    copy.setAttribute('data-naver-dock-copy', chip.value);
    if (chip.target) copy.setAttribute('data-naver-dock-target', chip.target);
    actions.appendChild(copy);
  }
  if (row.role !== 'addon') return actions;
  actions.appendChild(buildAssign(dock, row));
  if (!row.assigned_main && row.guess_reason) actions.appendChild(el('span', 'naver-dock-guess', row.guess_reason));
  return actions;
}

/** 취소된 옛 주문의 줄은 흐리게만 하고 그대로 쓸 수 있게 둔다. 새 주문과 견줘 봐야 무엇이 바뀌었는지 안다. */
export function buildRow(dock: Dock, row: Row, groupNo: string | null | undefined): HTMLElement {
  const wrap = el('div', 'naver-dock-row' + (row.checked ? ' is-checked' : '') + (row.superseded ? ' is-superseded' : ''));
  wrap.setAttribute('data-naver-dock-row', String(row.link_id));
  wrap.appendChild(buildCheckbox(row));
  const body = el('div', 'naver-dock-row-body');
  body.appendChild(buildTitle(dock, row, groupNo));
  body.appendChild(el('div', 'naver-dock-src', sourceText(row)));
  body.appendChild(buildActions(dock, row));
  wrap.appendChild(body);
  return wrap;
}
