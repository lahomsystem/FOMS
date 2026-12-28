/**
 * 바로 반영할 도면마다 보낼 공장을 고르는 칸.
 *
 * 작업실 전달 창과 마법사 저장 · 전달 창이 함께 쓴다. 누르는 즉시 저장하지 않고, 보낼 때 도면과 함께 간다.
 */
import { ask } from '../../shell/hub';
import { attr, q, readJson, targetOf } from '../customer/dom';

type Factory = 1 | 2;
/** 도면마다 지금 공장. 2공장인 것만 적혀 있다. */
type Factories = Record<string, number | undefined>;

interface Uploaded {
  key?: string;
  filename?: string;
}

interface SheetPick {
  sheet_id: string;
  factory: Factory;
}

type Pick = SheetPick | { key: string; factory: Factory };

interface Sheet {
  id: string;
  name?: string;
}

interface WizardCore {
  state?: () => { sheets?: Sheet[] };
  sheet(): Sheet | null;
}

const NEW = 'NEW';
const TOUCHED = 'data-touched';

/** 올린 파일 가운데 직원이 공장을 누른 것. 누르지 않은 줄은 기본값을 따라간다. */
const fileChosen = new Map<string, Factory>();

/** 다시 그려지는 것을 이미 지켜보고 있는 칸. */
const watched = new WeakSet<Element>();

const factoryOf = (factories: Factories, id: string): Factory => (factories[id] === 2 ? 2 : 1);

function pressed(group: Element): Factory {
  return attr(q(group, '[data-fac][aria-pressed="true"]'), 'data-fac') === '2' ? 2 : 1;
}

function setPressed(group: Element, factory: string): void {
  group.querySelectorAll('[data-fac]').forEach((button) => {
    button.setAttribute('aria-pressed', String(attr(button, 'data-fac') === factory));
  });
}

/** [1공장 | 2공장] 한 벌. 서버가 그리는 칸과 모양이 같다. */
function makeSel(factory: Factory, attributes: Record<string, string>): HTMLElement {
  const group = document.createElement('div');
  group.className = 'dsf-sel';
  group.setAttribute('role', 'group');
  group.setAttribute('aria-label', '공장 지정');
  group.setAttribute('data-hfp', '');
  Object.entries(attributes).forEach(([name, value]) => group.setAttribute(name, value));
  [1, 2].forEach((number) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `dsf-sel__b is-${number}`;
    button.setAttribute('data-fac', String(number));
    button.textContent = `${number}공장`;
    group.append(button);
  });
  setPressed(group, String(factory));
  return group;
}

function row(name: string, group: HTMLElement): HTMLElement {
  const line = document.createElement('div');
  line.className = 'hfp-row';
  const label = document.createElement('span');
  label.className = 'hfp-name';
  label.textContent = name;
  label.title = name;
  line.append(label, group);
  return line;
}

/** 같은 파일을 두 번 올려도 줄마다 다른 열쇠. `seen` 에 몇 번째인지 센다. */
function fileKey(file: File, seen: Map<string, number>): string {
  const base = [file.name, file.size, file.lastModified].join('|');
  const count = (seen.get(base) ?? 0) + 1;
  seen.set(base, count);
  return `${base}#${count}`;
}

function filesBox(): HTMLElement | null {
  return q(document.getElementById('dwTransferModal'), '[data-hfp-files]');
}

/** 손으로 올린 파일마다 한 줄을 그린다. 바꿀 도면이 있으면 그 도면의 공장이, 새 도면이면 1공장이 기본값이다. */
export function renderFiles(): void {
  const box = filesBox();
  const rows = q(box, '[data-hfp-file-rows]');
  if (!box || !rows) return;
  const files = [...(q<HTMLInputElement>(document, '#dw-transfer-files')?.files ?? [])];
  const byKey = readJson<Factories>(attr(box, 'data-by-key')) ?? {};
  const targets = ask<{ picked?: () => string[] }>('FomsWorkbenchFix')?.picked?.() ?? [];
  const seen = new Map<string, number>();
  const kept = new Set<string>();
  rows.textContent = '';
  files.forEach((file, index) => {
    const key = fileKey(file, seen);
    kept.add(key);
    const target = targets[index];
    const usual = target && target !== NEW ? factoryOf(byKey, target) : 1;
    rows.append(row(file.name, makeSel(fileChosen.get(key) ?? usual, { 'data-file-index': String(index), 'data-file-key': key })));
  });
  [...fileChosen.keys()].filter((key) => !kept.has(key)).forEach((key) => fileChosen.delete(key));
  box.hidden = !files.length;
}

/** 전달하려고 골라 둔 시트 가운데 직원이 공장을 누른 것. */
function pendingPicks(root: Element): SheetPick[] {
  return [...root.querySelectorAll('[data-hfp][data-sheet-id]')].filter((group) => {
    const box = q<HTMLInputElement>(group.closest('.col-6'), '.dw-pending-checkbox');
    return (!box || box.checked) && group.hasAttribute(TOUCHED);
  }).map((group) => ({ sheet_id: attr(group, 'data-sheet-id'), factory: pressed(group) }));
}

/** 고른 파일이 올라간 뒤의 자료를 찾는다. 올라간 수가 고른 수와 다르면 이름으로 찾고, 한 번 찾은 것은 다시 쓰지 않는다. */
function uploadedFinder(created: (Uploaded | null)[], originals: File[]): (index: number) => Uploaded | null {
  const used = new Set<number>();
  return (index) => {
    const inPlace = created.length === originals.length ? created[index] : null;
    const original = originals[index];
    if (inPlace || !original) return inPlace ?? null;
    const at = created.findIndex((file, place) => !used.has(place) && file?.filename === original.name);
    if (at < 0) return null;
    used.add(at);
    return created[at] ?? null;
  };
}

/**
 * 작업실 전달 창에서 고른 공장을 모은다. 고르는 칸이 없으면 null 이다.
 *
 * 직원이 누른 줄만 보낸다. 누르지 않은 줄은 서버가 지금 공장을 이어받으므로, 그사이 다른 사람이 바꾼 값을 덮지 않는다.
 */
export function collect(root: Element | null, created?: (Uploaded | null)[] | null, originals?: ArrayLike<File> | null): Pick[] | null {
  if (!root?.querySelector('[data-hfp]')) return null;
  const picks: Pick[] = pendingPicks(root);
  const find = uploadedFinder(created ?? [], Array.from(originals ?? []));
  root.querySelectorAll('[data-hfp][data-file-index]').forEach((group) => {
    const key = find(parseInt(attr(group, 'data-file-index'), 10))?.key;
    if (key && fileChosen.has(attr(group, 'data-file-key'))) picks.push({ key, factory: pressed(group) });
  });
  return picks;
}

function wizardRows(): HTMLElement | null {
  return document.querySelector<HTMLElement>('#dws-savesend [data-hfp-rows]');
}

const bySheetOf = (rows: Element): Factories => readJson<Factories>(attr(rows, 'data-by-sheet')) ?? {};

/** 마법사가 이번에 보낼 시트. 모두 보낼 때는 그림이 없는 시트를 뺀다. */
function sheetsToSend(core: WizardCore, all: Sheet[]): Sheet[] {
  const isAll = (document.getElementById('dws-savesend-head')?.textContent ?? '').startsWith('모든');
  if (isAll) return ask<{ keep(sheets: Sheet[]): Sheet[] }>('FomsBlankSheet')?.keep(all) ?? all;
  const now = core.sheet();
  return now ? [now] : [];
}

function renderWizard(): void {
  const rows = wizardRows();
  const core = ask<WizardCore>('FomsWizardCore');
  if (!rows || !core?.state) return;
  const bySheet = bySheetOf(rows);
  const sheets = sheetsToSend(core, core.state().sheets ?? []);
  rows.textContent = '';
  sheets.forEach((sheet, index) => {
    rows.append(row(sheet.name || `시트 ${index + 1}`, makeSel(factoryOf(bySheet, sheet.id), { 'data-sheet-id': sheet.id })));
  });
  rows.hidden = !sheets.length;
}

/**
 * 마법사가 보내는 시트 가운데 공장을 바꾼 것. 없으면 undefined 라 보내는 글에 실리지 않는다.
 *
 * 화면을 연 뒤 다른 사람이 공장을 바꿨어도 누르지 않은 줄이 그 값을 덮지 않는다.
 */
export function wizardPicks(sheetIds?: unknown[] | null): SheetPick[] | undefined {
  const rows = wizardRows();
  if (!rows) return undefined;
  const bySheet = bySheetOf(rows);
  const wanted = new Set((sheetIds ?? []).map(String));
  const picks = [...rows.querySelectorAll('[data-hfp][data-sheet-id]')]
    .map((group) => ({ sheet_id: attr(group, 'data-sheet-id'), factory: pressed(group) }))
    .filter(({ sheet_id: id, factory }) => wanted.has(id) && factory !== factoryOf(bySheet, id));
  return picks.length ? picks : undefined;
}

/** 보낸 공장을 기억한다. 화면을 새로 읽지 않고 또 보낼 때 방금 바꾼 공장이 보인다. */
export function wizardSent(picks?: SheetPick[] | null): void {
  const rows = wizardRows();
  if (!rows || !picks) return;
  const bySheet = bySheetOf(rows);
  picks.forEach(({ sheet_id: id, factory }) => {
    if (factory === 2) bySheet[id] = 2;
    else delete bySheet[id];
  });
  rows.setAttribute('data-by-sheet', JSON.stringify(bySheet));
}

/** 끌어 놓기 · 붙여넣기 · 지우기와 바꿀 도면 고르기가 모두 줄을 새로 그리므로, 누름이 아니라 새로 그린 것을 본다. */
function watchFiles(): void {
  const preview = document.getElementById('dw-transfer-preview');
  if (!preview || !filesBox() || watched.has(preview)) return;
  watched.add(preview);
  const redraw = new MutationObserver(() => renderFiles());
  redraw.observe(preview, { childList: true });
  const targets = document.querySelector('#dwTransferModal [data-dfx-pick-rows]');
  if (targets) redraw.observe(targets, { childList: true });
}

/** 마법사 창과 그 안의 바로 반영 칸이 모두 보이게 될 때마다 줄을 그린다. */
function watchWizard(): void {
  const dialog = document.getElementById('dws-savesend');
  const box = q(dialog, '[data-savesend-fix]');
  if (!dialog || !box || !wizardRows() || watched.has(dialog)) return;
  watched.add(dialog);
  const shown = new MutationObserver(() => {
    if (!dialog.hidden && !box.hidden) renderWizard();
  });
  shown.observe(dialog, { attributes: true, attributeFilter: ['hidden'] });
  shown.observe(box, { attributes: true, attributeFilter: ['hidden'] });
}

function bind(): void {
  watchFiles();
  watchWizard();
}

function onClick(event: Event): void {
  const button = targetOf(event)?.closest('[data-hfp] [data-fac]');
  const group = button?.closest('[data-hfp]');
  if (!button || !group) return;
  setPressed(group, attr(button, 'data-fac'));
  group.setAttribute(TOUCHED, '');
  const key = attr(group, 'data-file-key');
  if (key) fileChosen.set(key, pressed(group));
}

export function startFactoryPick(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('show.bs.modal', (event) => {
    if (targetOf(event)?.id !== 'dwTransferModal') return;
    fileChosen.clear();
    bind();
    renderFiles();
  });
  document.addEventListener('change', (event) => {
    if (targetOf(event)?.id === 'dw-transfer-mode') window.setTimeout(renderFiles, 0);
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind);
  else bind();
}
