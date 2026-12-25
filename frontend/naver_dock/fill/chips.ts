/** 원본의 값을 제품 칸에 넣는다. 적힌 값이 있으면 먼저 물어본다. */

import type { Chip, Row } from '../types';
import { fieldFor, fieldLabel, isBlank, itemLabel, pickItemRow, specRowCount } from './items';

type Confirm = (text: string) => boolean;

/** 넣을 칸 하나. */
interface Entry {
  field: HTMLInputElement;
  label: string;
  value: string;
  note: string;
  needsAsk: boolean;
}

export type Filled =
  | { ok: true; itemLabel: string; filled: string[]; skipped: string[] }
  | { ok: false; reason: string };

function textOf(value: unknown): string {
  return value === undefined || value === null ? '' : String(value);
}

/** 넣을 칸을 적지 않은 답이면 모두 복사만 하는 값으로 본다. */
export function dockChipsOf(row: Row): Chip[] {
  if (Array.isArray(row.copy_chips)) {
    return row.copy_chips.map((chip) => ({ value: textOf(chip?.value), target: chip?.target || '' }));
  }
  return (row.copies || []).map((value) => ({ value: String(value), target: '' }));
}

/** 물어볼 때 적을 지금 값. */
function currentValue(field: HTMLInputElement): string {
  return field.value.trim() || '(비어 있음)';
}

function fillConfirmText(name: string, { field, label, value, note }: Entry): string {
  return [
    `${name} · ${label}`,
    `지금 값: ${currentValue(field)}`,
    `넣을 값: ${value}`,
    ...(note ? [note] : []),
    '',
    field.value.trim() ? '덮어쓸까요? (취소하면 그대로 둡니다)' : '여기에 넣을까요? (취소하면 그대로 둡니다)',
  ].join('\n');
}

/** 칸마다 묻지 않고 한 번에 묻는다. 취소해도 빈칸은 잃을 것이 없으므로 채운다. */
function bulkConfirmText(name: string, asks: readonly Entry[], blankCount: number): string {
  return [
    `${name} — 사람이 볼 칸 ${asks.length}개`,
    ...asks.map((entry) => `· ${entry.label}: ${currentValue(entry.field)} → ${entry.value}${entry.note ? ` (${entry.note})` : ''}`),
    '',
    blankCount
      ? `넣을까요? (취소하면 비어 있는 칸 ${blankCount}개만 넣습니다)`
      : '넣을까요? (취소하면 그대로 둡니다)',
  ].join('\n');
}

/** 저절로 저장하기와 계산기가 알아채도록 사람이 친 것처럼 알린다. */
function applyValue(field: HTMLInputElement, value: string): void {
  field.value = value;
  for (const name of ['input', 'change']) field.dispatchEvent(new Event(name, { bubbles: true }));
}

/** 어디에 넣었는지 보이도록 그 칸으로 데려간다. */
function bringTo(field: HTMLInputElement): void {
  field.scrollIntoView({ block: 'center', behavior: 'smooth' });
  field.focus({ preventScroll: true });
}

/** 규격 줄이 여럿이면 어느 줄에 넣을지 사람이 봐야 하므로 빈칸이어도 묻는다. */
function entryFor(itemRow: HTMLElement, { target, value }: Chip): Entry | null {
  const field = fieldFor(itemRow, target);
  if (!field) return null;
  const specRows = target === 'spec_width' ? specRowCount(itemRow) : 0;
  const note = specRows > 1 ? `규격 행이 ${specRows}개입니다 — 1행에 넣습니다.` : '';
  return { field, label: fieldLabel(target), value, note, needsAsk: !isBlank(field.value) || !!note };
}

/** 단추 하나의 값을 넣는다. 복사만 하는 단추이면 까닭 없이 돌아온다. */
export function fillFromChip(chip: Chip, rows: readonly HTMLElement[], lastRow: HTMLElement | null, confirm: Confirm): Filled {
  if (!chip.target) return { ok: false, reason: '' };
  const itemRow = pickItemRow(rows, lastRow);
  if (!itemRow) return { ok: false, reason: '넣을 항목이 없습니다' };
  const entry = entryFor(itemRow, chip);
  if (!entry) return { ok: false, reason: '넣을 칸을 못 찾았습니다' };
  const name = itemLabel(itemRow);
  if (entry.needsAsk && !confirm(fillConfirmText(name, entry))) return { ok: false, reason: '넣지 않았습니다' };
  applyValue(entry.field, chip.value);
  bringTo(entry.field);
  return { ok: true, itemLabel: name, filled: [entry.label], skipped: [] };
}

/** 한 칸에 넣을 값이 둘이면 먼저 나온 것만 남긴다. 네이버는 제품 이름을 사이즈보다 먼저 준다. */
export function bulkTargets(chips: readonly Chip[]): Chip[] {
  const plan = new Map<string, Chip>();
  for (const chip of chips) if (chip.target && chip.value && !plan.has(chip.target)) plan.set(chip.target, chip);
  return [...plan.values()];
}

/** 제품 하나의 칸들을 한 번에 채운다. 화면이 흔들리지 않게 첫 칸으로만 데려간다. */
export function fillAll(plan: readonly Chip[], rows: readonly HTMLElement[], lastRow: HTMLElement | null, confirm: Confirm): Filled {
  if (!plan.length) return { ok: false, reason: '넣을 칩이 없습니다' };
  const itemRow = pickItemRow(rows, lastRow);
  if (!itemRow) return { ok: false, reason: '넣을 항목이 없습니다' };
  const entries = plan.map((chip) => entryFor(itemRow, chip)).filter((entry) => entry !== null);
  if (!entries.length) return { ok: false, reason: '넣을 칸을 못 찾았습니다' };
  const name = itemLabel(itemRow);
  const asks = entries.filter((entry) => entry.needsAsk);
  const allowed = asks.length > 0 && confirm(bulkConfirmText(name, asks, entries.length - asks.length));
  const approved = entries.filter((entry) => allowed || !entry.needsAsk);
  if (!approved.length) return { ok: false, reason: '넣지 않았습니다' };
  approved.forEach((entry, index) => {
    applyValue(entry.field, entry.value);
    if (index === 0) bringTo(entry.field);
  });
  return { ok: true, itemLabel: name, filled: approved.map((entry) => entry.label), skipped: allowed ? [] : asks.map((entry) => entry.label) };
}
