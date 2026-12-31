/** 설정 한 벌을 칸으로 그리고, 칸에 적은 것을 저장할 모양으로 다시 모은다. */

import { add } from '../dom';
import type { AsItem, CategoryRule, ExtraItem, PriceVersion, Settings } from '../types';
import type { Draft, ExtraBoxes, ExtraValues } from './extra-boxes';
import { collectExtras, extraBox, newExtraRow } from './extras';
import { collectPhone, phoneBox } from './phone';
import { collectMinUnits, collectRates, newRateRow, rateBox } from './rates';
import { NOT_PAID, collectRules, moveRule, newRuleRow, refreshCategories, ruleBox } from './rules';
import { valueOf } from './kit';

/** 단가표에 늘 이 차례로 먼저 보이는 분류. */
const MAIN_CATEGORIES = ['붙박이장', '하프장', '상부장', '주문가구', '냉장고장', '부엌가구', '아일랜드'];

/** 단가가 있거나 규칙에 적힌 분류를 모두 단가표에 보인다. */
function categoriesOf(version: PriceVersion, rules: readonly CategoryRule[]): string[] {
  const named = rules.map((rule) => rule.category).filter(Boolean);
  const names = new Set([...MAIN_CATEGORIES, ...Object.keys(version.rates ?? {}), ...named]);
  names.delete(NOT_PAID);
  return [...names];
}

export function drawForm(form: HTMLElement, draft: Draft, boxes: ExtraBoxes): void {
  const { settings, version } = draft;
  const rules = settings.category_rules ?? [];
  const categories = categoriesOf(version, rules);
  form.textContent = '';
  add(
    form,
    rateBox(version, !!settings.price_versions?.length, categories, settings.height_rules ?? []),
    extraBox(version.extras ?? []),
    boxes.freight(draft),
    ruleBox(rules, categories),
    boxes.asItems(draft),
    boxes.workers(draft),
    boxes.branch(draft),
    phoneBox(settings),
  );
  boxes.drawn(draft);
}

/** 새 줄을 표 끝에 붙이고 이름 칸으로 간다. */
function append(form: HTMLElement, tableMark: string, row: HTMLTableRowElement): void {
  form.querySelector(`[${tableMark}]`)?.appendChild(row);
  row.querySelector<HTMLInputElement>('input[type=text]')?.focus();
}

function onClick(form: HTMLElement, target: Element): void {
  const pressed = (mark: string): boolean => !!target.closest(`[${mark}]`);
  if (pressed('data-ip-del')) target.closest('tr')?.remove();
  else if (pressed('data-ip-add-rate')) append(form, 'data-ip-rates', newRateRow());
  else if (pressed('data-ip-add-extra')) append(form, 'data-ip-extras', newExtraRow());
  else if (pressed('data-ip-add-rule')) append(form, 'data-ip-rules', newRuleRow(form));
  const arrow = target.closest<HTMLElement>('[data-ip-up], [data-ip-down]');
  if (arrow) moveRule(arrow);
}

/** 칸을 다시 그려도 그대로 듣도록 칸이 들어가는 자리에 한 번만 건다. */
export function listenToForm(form: HTMLElement): void {
  form.addEventListener('click', (event) => { onClick(form, event.target as Element); });
  form.addEventListener('focusin', (event) => {
    const select = (event.target as Element).closest<HTMLSelectElement>('[data-ip-rcat]');
    if (select) refreshCategories(select, form);
  });
  form.addEventListener('change', (event) => {
    const free = (event.target as Element).closest<HTMLInputElement>('[data-ip-free]');
    const from = free?.closest('tr')?.querySelector<HTMLElement>('[data-ip-from]');
    if (free && from) from.hidden = !free.checked;
  });
}

function requireAmounts(extras: readonly ExtraItem[], asItems: readonly AsItem[]): void {
  const blank = extras.find((item) => Number.isNaN(item.unit_price)) ?? asItems.find((item) => Number.isNaN(item.amount));
  if (blank) throw new Error(`'${blank.label}' 금액을 적어 주세요.`);
}

type Written = Required<Pick<PriceVersion, 'min_day_units' | 'rates' | 'extras'>>;

/** 적은 단가표를 넣은 목록. 적용 시작일이 같은 옛 단가표는 새것으로 바뀐다. 처음이고 적은 것이 없으면 넣지 않는다. */
function versionsWith(form: HTMLElement, saved: readonly PriceVersion[], written: Written, extra: ExtraValues): PriceVersion[] {
  const date = valueOf(form, 'data-ip-date');
  const others = saved.filter((version) => version.effective_date !== date);
  const hasContent = Object.keys(written.rates).length || written.extras.length || extra.as_items.length;
  if (!saved.length && !hasContent) return others;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('① 단가표의 적용 시작일을 골라 주세요.');
  const freight = Object.keys(extra.freight).length ? { freight: extra.freight } : {};
  return [...others, { effective_date: date, ...written, as_items: extra.as_items, ...freight }];
}

/** 틀린 칸이 있으면 직원이 읽을 글을 단 Error 를 던진다. 위에 있는 칸부터 본다. */
export function collectForm(form: HTMLElement, settings: Settings, boxes: ExtraBoxes): Settings {
  const rates = collectRates(form);
  const extras = collectExtras(form);
  const extra = boxes.collect(settings);
  requireAmounts(extras, extra.as_items);
  const written = { min_day_units: collectMinUnits(form), rates, extras };
  return {
    price_versions: versionsWith(form, settings.price_versions ?? [], written, extra),
    category_rules: collectRules(form),
    height_rules: settings.height_rules, // 화면에서 고치지 않으므로 받은 그대로 보낸다
    workers: extra.workers,
    origin: extra.origin,
    ...collectPhone(form),
  };
}
