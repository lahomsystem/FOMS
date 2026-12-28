/** 설정의 분류 규칙: 제품 이름에 든 글자를 보고 분류를 정한다. 위에 있는 규칙을 먼저 쓴다. */

import { add, make } from '../dom';
import { textInput } from '../fields';
import type { CategoryRule } from '../types';
import { actions, button, cell, marked, markedRow, settingBox, settingTable, valueOf } from './kit';
import { categoriesIn } from './rates';

/** 시공비를 세지 않는 제품에 고르는 분류. 단가표에는 없다. */
export const NOT_PAID = '시공비 아님';

function option(value: string, text = value): HTMLOptionElement {
  const node = make('option', '', text);
  node.value = value;
  return node;
}

/** 고른 분류가 목록에 없으면 맨 뒤에 더해 잃지 않는다. */
function fillCategories(select: HTMLSelectElement, categories: readonly string[], picked: string): void {
  const names = picked && !categories.includes(picked) ? [...categories, picked] : categories;
  select.textContent = '';
  add(select, picked ? null : option('', '분류를 고르세요'), ...names.map((name) => option(name)));
  select.value = picked;
}

/** 단가표에 막 넣은 분류도 고를 수 있게 목록을 다시 채운다. */
export function refreshCategories(select: HTMLSelectElement, form: ParentNode): void {
  fillCategories(select, [...categoriesIn(form), NOT_PAID], select.value);
}

function ruleRow(rule: Partial<CategoryRule>, categories: readonly string[]): HTMLTableRowElement {
  const select = make('select', 's-ip-in s-ip-set-in s-ip-set-sel');
  select.setAttribute('data-ip-rcat', '1');
  select.setAttribute('aria-label', '분류');
  fillCategories(select, categories, rule.category || '');
  const tool = (text: string, mark: string): HTMLButtonElement => button(text, mark, { tone: 'sm', edits: true });
  return add(
    markedRow('data-ip-rule-row'),
    cell('', marked(textInput(rule.contains, '글자'), 'data-ip-contains', '들어 있는 글자')),
    cell('', select),
    cell('s-ip-set-tools', tool('↑', 'data-ip-up'), tool('↓', 'data-ip-down'), tool('지우기', 'data-ip-del')),
  );
}

export function newRuleRow(form: ParentNode): HTMLTableRowElement {
  return ruleRow({}, [...categoriesIn(form), NOT_PAID]);
}

export function ruleBox(rules: readonly CategoryRule[], categories: readonly string[]): HTMLElement {
  const { table, body } = settingTable(['들어 있는 글자', '분류', ''], 'data-ip-rules');
  add(body, ...rules.map((rule) => ruleRow(rule, [...categories, NOT_PAID])));
  return add(
    settingBox('④ 제품 이름 → 분류 규칙', '제품 이름에 이 글자가 들어 있으면 그 분류로 셉니다. 위에서부터 먼저 맞는 규칙을 씁니다.'),
    table,
    actions(button('+ 규칙 추가', 'data-ip-add-rule', { edits: true })),
  );
}

/** 규칙을 한 칸 위나 아래로 옮기고, 누른 단추에 그대로 머문다. */
export function moveRule(arrow: HTMLElement): void {
  const row = arrow.closest('tr');
  const next = row?.nextElementSibling;
  if (arrow.hasAttribute('data-ip-up')) row?.previousElementSibling?.before(row);
  else if (next) row.before(next);
  arrow.focus();
}

export function collectRules(form: ParentNode): CategoryRule[] {
  return Array.from(form.querySelectorAll('[data-ip-rule-row]'), (row) => {
    const contains = valueOf(row, 'data-ip-contains');
    const category = valueOf(row, 'data-ip-rcat');
    if (!contains || !category) throw new Error('분류 규칙의 글자와 분류를 모두 넣어 주세요.');
    return { contains, category };
  });
}
