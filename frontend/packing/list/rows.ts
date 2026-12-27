/** 포장 항목 줄. */
import { raw, whenText } from '../lib/words';
import { q, span } from './parts';
import { state } from './requests';
import type { PackingItem } from './requests';

export const ISSUE_LABELS = { missing: '미입고', damaged: '파손', short: '수량 부족' };

/** 체크한 직원과 때. */
function rowMeta(item: PackingItem): string {
  if (!item.checked || !item.by_name) return '';
  const when = whenText(item.at);
  return item.by_name + (when ? ' · ' + when : '');
}

function issueTemplateContent(el: Element): DocumentFragment | null {
  const template = q<HTMLTemplateElement>(el, '[data-foms-packing-issue-template]');
  return template && template.content ? template.content : null;
}

function checkBox(item: PackingItem): HTMLInputElement {
  const input = document.createElement('input');
  input.type = 'checkbox';
  input.className = 'foms-packing-row__check';
  input.checked = !!item.checked;
  input.disabled = !state.canCheck;
  input.setAttribute('data-foms-packing-check', '');
  raw(input).setAttribute('aria-label', item.label);
  return input;
}

function rowBody(item: PackingItem): HTMLDivElement {
  const body = document.createElement('div');
  body.className = 'foms-packing-row__body';
  body.appendChild(rawSpan('foms-packing-row__label', item.label));
  if (item.issue && ISSUE_LABELS[item.issue]) {
    body.appendChild(span('foms-packing-row__issue-label', '누락 · ' + ISSUE_LABELS[item.issue]));
  }
  const meta = rowMeta(item);
  if (meta) body.appendChild(rawSpan('foms-packing-row__meta', meta));
  return body;
}

/** 번역 표시를 먼저 달아 속성의 차례를 지킨다. */
function rawSpan(className: string, text: string): HTMLSpanElement {
  const node = raw(document.createElement('span'));
  node.className = className;
  node.textContent = text;
  return node;
}

function issueButtons(template: DocumentFragment, item: PackingItem): Node {
  const buttons = template.cloneNode(true) as DocumentFragment;
  if (item.issue) {
    const active = buttons.querySelector('[data-foms-packing-issue-chip="' + item.issue + '"]');
    if (active) active.classList.add('foms-packing-issue-chip--active');
  }
  return buttons;
}

function itemRow(item: PackingItem, template: DocumentFragment | null): HTMLLIElement {
  const row = document.createElement('li');
  row.className = 'foms-packing-row'
    + (item.checked ? ' foms-packing-row--checked' : '')
    + (item.issue ? ' foms-packing-row--issue' : '');
  row.dataset.key = item.key;
  const main = document.createElement('div');
  main.className = 'foms-packing-row__main';
  main.appendChild(checkBox(item));
  main.appendChild(rowBody(item));
  main.appendChild(span('foms-packing-row__qty', '×' + (item.qty || 1)));
  row.appendChild(main);
  if (template && state.canCheck) row.appendChild(issueButtons(template, item));
  return row;
}

export function renderRows(el: Element, items: PackingItem[]): void {
  const list = q(el, '[data-foms-packing-list]');
  if (!list) return;
  const template = issueTemplateContent(el);
  list.textContent = '';
  items.forEach((item) => list.appendChild(itemRow(item, template)));
}
