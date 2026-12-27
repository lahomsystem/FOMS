/** 태블릿을 가로로 들었을 때의 화면. 셈과 저장은 숨긴 원래 칸이 그대로 하고, 여기서는 보이는 모양만 바꾼다. */
import { baseRows } from '../form/base-row-read';
import { requestLayoutSync } from '../page/layout';
import { followProducts, rebuildBaseGrid, setBaseMode } from './base-rows';
import { drawCards } from './cards';
import { dock, undock } from './dock';
import { showBreakdown, showEstimateTotals, showFinal, showStrip } from './figures';
import { buildFrame } from './frame';
import { rebuildNoteGrid, rebuildOptionGrid } from './option-rows';
import { slot } from './parts';
import { buildPicker, closePicker } from './picker';

const TABLET = '(min-width: 992px) and (orientation: landscape) and (pointer: coarse)';
const DRESSED = 'wdc-tablet-v2';
const byId = (id: string): HTMLElement => document.getElementById(id)!;

function addCustomRow(): void {
  byId('addBaseComponentBtn').click();
  window.setTimeout(() => {
    const rows = baseRows();
    const last = rows[rows.length - 1];
    if (last) setBaseMode(last, 'manual', rows.length - 1);
  }, 0);
}

function listenToButtons(shell: HTMLElement): void {
  const adds: Record<string, () => void> = {
    base: () => byId('addBaseComponentBtn').click(),
    mine: addCustomRow,
    opt: () => byId('addOptionBtn').click(),
    note: () => byId('btnAddNote').click(),
  };
  const on = (selector: string, press: () => void) => shell.querySelector(selector)!.addEventListener('click', press);
  for (const [name, press] of Object.entries(adds)) on(`[data-add="${name}"]`, press);
  on('[data-add-estimate]', () => byId('addEstimateBtn').click());
  on('[data-save]', () => {
    if (byId('saveEstimateBtn').style.display !== 'none') byId('saveEstimateBtn').click();
  });
  // 저장된 견적을 연 적이 없으면 원래 화면에 '새 견적' 단추가 없다.
  on('[data-reset]', () => document.getElementById('resetEstimateBtn')?.click());
}

/** 저장된 견적 서랍. */
function buildDrawer(shell: HTMLElement): (open: boolean) => void {
  const search = shell.querySelector<HTMLElement>('.wdc2-topbar__search')!;
  const backdrop = shell.querySelector<HTMLElement>('.wdc2-saved-backdrop')!;
  const setOpen = (open: boolean) => {
    shell.classList.toggle('wdc2-saved-open', open);
    backdrop.hidden = !open;
    search.setAttribute('aria-expanded', String(open));
  };
  search.addEventListener('click', () => setOpen(!shell.classList.contains('wdc2-saved-open')));
  shell.querySelector('.wdc2-saved-overlay__close')!.addEventListener('click', () => setOpen(false));
  backdrop.addEventListener('click', () => setOpen(false));
  return setOpen;
}

/** 원래 결과 칸은 태블릿이 아닐 때도 따라 적는다. 돌렸을 때 바로 맞는 숫자가 보인다. */
function followFigures(): void {
  const watch = (id: string, change: () => void) => new MutationObserver(change)
    .observe(byId(id), { childList: true, characterData: true, subtree: true });
  watch('finalPrice', showFinal);
  watch('totalBasePrice', showBreakdown);
  watch('totalAdditionalPrice', showBreakdown);
  watch('estimatesListContainer', () => {
    showEstimateTotals();
    drawCards();
  });
  byId('baseComponentsContainer').addEventListener('change', followProducts);
  byId('globalCouponValue').addEventListener('input', showStrip);
  byId('shippingCost').addEventListener('input', showStrip);
  byId('shippingIncluded').addEventListener('change', showStrip);
  byId('wdUnitPriceMetaToggle').addEventListener('change', drawCards);
}

const GRIDS: readonly (readonly [string, string, () => void])[] = [
  ['baseComponentsContainer', 'basegrid', rebuildBaseGrid],
  ['additionalOptionsContainer', 'optgrid', rebuildOptionGrid],
  ['notesContainer', 'notegrid', rebuildNoteGrid],
];
const rowWatchers = GRIDS.map(([, , rebuild]) => new MutationObserver(rebuild));

function dress(setOpen: (open: boolean) => void): void {
  document.body.classList.add(DRESSED);
  dock();
  GRIDS.forEach(([source, , rebuild], index) => {
    rebuild();
    // 줄이 늘고 줄 때만 다시 그린다. 값까지 보면 적는 도중에 칸이 새로 그려진다.
    rowWatchers[index]!.observe(byId(source), { childList: true });
  });
  showFinal();
  showBreakdown();
  showStrip();
  showEstimateTotals();
  drawCards();
  setOpen(false);
}

function undress(setOpen: (open: boolean) => void): void {
  if (document.body.classList.contains(DRESSED)) {
    document.body.classList.remove(DRESSED);
    rowWatchers.forEach((watcher) => watcher.disconnect());
    for (const [, grid] of GRIDS) slot(grid).textContent = '';
    document.querySelector('.wdc2-qcards')!.textContent = '';
    undock();
  }
  setOpen(false);
  closePicker();
}

export function startTablet(): void {
  const shell = document.querySelector<HTMLElement>('.wdcalculator-shell');
  const main = shell?.querySelector<HTMLElement>('.wdcalculator-main-scroll');
  // 주문 화면 옆에 끼운 계산기는 저장된 견적 서랍을 스스로 가지고 있다.
  if (!shell || !main || shell.closest('.wdcalculator-container--embedded')) return;
  buildFrame(shell, main);
  buildPicker();
  listenToButtons(shell);
  followFigures();
  const setOpen = buildDrawer(shell);
  const tablet = window.matchMedia(TABLET);
  const follow = () => {
    // 휴대폰 화면으로 이미 갈아입었으면 그대로 둔다.
    if (tablet.matches && document.body.classList.contains('wd-builder')) return;
    if (!tablet.matches) undress(setOpen);
    else if (!document.body.classList.contains(DRESSED)) dress(setOpen);
    requestLayoutSync();
  };
  tablet.addEventListener('change', follow);
  follow();
}
