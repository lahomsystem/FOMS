/**
 * 도면 장의 공장. 탭에는 2공장 시트만 표시하고, 탭 줄 아래 줄에서 지금 시트의 공장을 고른다.
 * 고르면 바로 서버에 저장한다. 서버가 모르는 새 시트는 여기서 저장하지 않고 안내만 한다. 남이 새로 고친 것을 덮지 않게 하는 일은 [저장]이 맡는다.
 */
import { ask } from '../../shell/hub';
import { CONFIG } from '../core/config';
import type { Sheet } from '../core/types';
import type { AsCore } from './as';

/** 마법사 창구(`core/core.ts`) 가운데 공장 줄이 쓰는 것. */
export type FactoryCore = Pick<AsCore, 'orderId' | 'on' | 'state' | 'sheet' | 'tabbar' | 'hydrated' | 'toast'>;

interface Refused { code: string; data: { sheet_id?: unknown } }

/** 시트를 공장에 옮기고 묻는 창을 띄우는 일(`drawing_base/fix/sheet-factory.ts`). */
interface SheetFactory {
  label(factory: number): string;
  showBlocked(about: { to: number; message: string; sub: string; anchor: Element | null }): unknown;
  move(options: {
    orderId: number;
    item: { sheet_id: string; factory: number };
    to: number;
    sub: string;
    anchor: Element | null;
    before(isWaiting: boolean): void;
    after(result: { data: { factory_by_sheet?: Record<string, number> } }): void;
    onBlocked(result: Refused): boolean;
  }): unknown;
}

const fac = CONFIG.factory || null;
let bySheet: Record<string, number> = (fac && fac.by_sheet) || {};
const UNSAVED = '아직 저장되지 않은 시트예요. [저장]한 뒤 공장을 지정해 주세요.';

/** `initFactory` 가 넣는다. */
let core!: FactoryCore;
let bar: HTMLElement | null = null;
let busy = false;
// 처음 펼침 = 이 주문에 2공장 시트가 있을 때. 화면 상태라 어디에도 저장하지 않는다.
let unfolded = Object.keys(bySheet).some(function (k) { return Number(bySheet[k]) === 2; });

function factoryOf(sheet: Sheet | null | undefined): 1 | 2 { return sheet && Number(bySheet[String(sheet.id)]) === 2 ? 2 : 1; }

function decorateTabs(): void {
  const tabbar = core.tabbar();
  if (!tabbar) return;
  const sheets = core.state().sheets || [];
  tabbar.querySelectorAll('.dws-tab').forEach(function (tab, i) {
    tab.classList.toggle('dws-tab-has-fac', factoryOf(sheets[i]) === 2);   // 글자 '2공장' 은 CSS 가 그린다. 이름을 바꿀 때 탭의 첫 글을 갈아 끼우므로 글을 넣지 않는다
  });
}

function syncBar(): void {
  if (!bar) return;
  const sheet = core.sheet();
  const now = factoryOf(sheet);
  bar.querySelectorAll<HTMLButtonElement>('[data-fac]').forEach(function (btn) {
    btn.setAttribute('aria-pressed', Number(btn.getAttribute('data-fac')) === now ? 'true' : 'false');
    btn.disabled = !sheet || busy;
  });
  bar.setAttribute('aria-busy', busy ? 'true' : 'false');
}

function render(): void { decorateTabs(); syncBar(); }

function span(className: string, text: string): HTMLElement {
  const el = document.createElement('span');
  el.className = className;
  el.textContent = text;
  return el;
}

/** [1공장 | 2공장] 단추 묶음. */
function buildChoice(): HTMLElement {
  const group = document.createElement('div');
  group.className = 'dsf-sel';
  group.setAttribute('role', 'group');
  group.setAttribute('aria-labelledby', 'dsf-bar-label');
  ([1, 2] as const).forEach(function (f) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'dsf-sel__b is-' + f;
    btn.setAttribute('data-fac', String(f));
    btn.setAttribute('aria-pressed', 'false');
    btn.textContent = f + '공장';
    btn.addEventListener('click', function () { choose(f); });
    group.appendChild(btn);
  });
  return group;
}

function buildBar(): void {
  const tabrow = document.querySelector('.dws-tabrow');
  if (!fac || !fac.can_set || !tabrow) return;
  const row = document.createElement('div');
  row.className = 'dsf-toolrow dws-ui';
  row.id = 'dsf-toolrow';
  bar = document.createElement('div');
  bar.className = 'dsf-bar';
  const name = span('dsf-bar__label', '공장 지정');
  name.id = 'dsf-bar-label';
  bar.append(name, buildChoice(), span('dsf-bar__hint', '고르면 바로 저장돼요. [저장]을 안 눌러도 돼요.'));
  row.appendChild(bar);
  tabrow.after(row);   // 탭이 열 장까지 늘어도 자리를 빼앗지 않게 탭 줄 아래에 따로 둔다
  buildFold(row);
}

/** 탭 줄 오른쪽에 [공장 지정] 펼침 단추. 새 줄을 만들지 않는다. */
function buildFold(row: HTMLElement): void {
  const side = document.getElementById('dws-v2-tabstatus');
  if (!side) return;   // 둘 자리가 없으면 지금처럼 펼친 채
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'dsf-fold';
  btn.id = 'dsf-fold';
  btn.textContent = '공장 지정';
  btn.setAttribute('aria-controls', row.id);
  btn.addEventListener('click', function () { setOpen(row, btn, !unfolded); });
  side.insertBefore(btn, side.firstChild);
  setOpen(row, btn, unfolded);
}

function setOpen(row: HTMLElement, btn: HTMLElement, on: boolean): void {
  unfolded = on;
  row.hidden = !unfolded;
  btn.setAttribute('aria-expanded', unfolded ? 'true' : 'false');
}

function refocus(to: number): void {
  const btn = bar && bar.querySelector<HTMLElement>('[data-fac="' + to + '"]');
  if (btn) btn.focus();   // 기다리는 동안 단추가 잠겨 초점이 빠졌다 — 누른 단추로 돌려놓는다
}

/** 서버가 모르는 새 시트라 막혔으면 [저장]부터 하라고 알리고 true 를 준다. 그 밖의 까닭은 공장 창이 알린다. */
function explainUnsaved(factory: SheetFactory, res: Refused, to: number, sheetId: string, sub: string): boolean {
  render();
  if (res.code !== 'DRAWING_NOT_CURRENT' || String(res.data.sheet_id || '') !== sheetId) return false;
  factory.showBlocked({ to: to, message: UNSAVED, sub: sub, anchor: bar });
  return true;
}

function choose(to: number): void {
  const sheet = core.sheet();
  const factory = ask<SheetFactory>('FomsSheetFactory');
  if (!sheet || busy || !factory || factoryOf(sheet) === to) return;
  const sid = String(sheet.id);
  void factory.move({
    orderId: core.orderId, item: { sheet_id: sid, factory: to }, to: to, sub: sheet.name || '', anchor: bar,
    before: function (on) { setBusy(on); if (!on) refocus(to); },
    after: function (res) {
      bySheet = res.data.factory_by_sheet || {};
      render();
      core.toast(factory.label(to) + '으로 지정했어요.');
    },
    onBlocked: function (res) { return explainUnsaved(factory, res, to, sid, sheet.name || ''); }
  });
}

function setBusy(on: boolean): void { busy = on; syncBar(); }

export function initFactory(given: FactoryCore): void {
  if (!fac) return;
  core = given;
  buildBar();
  core.on('sheet', render);
  core.on('loaded', render);
  if (core.hydrated()) render();
}
