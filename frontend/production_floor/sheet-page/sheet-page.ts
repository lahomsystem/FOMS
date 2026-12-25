/** 작업 시트를 시작한다. 따로 연 시트와 첫 화면의 공정 탭에 끼운 시트가 함께 쓴다. */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { listen, whileShown } from '../common/while-shown';
import { attr } from '../lib/dom';
import type { SheetPage } from '../lib/sheet-links';
import { explainWhenGray } from './complete';
import { reportDefect, toggleReasons } from './defect';
import { openDrawing, showDrawing, turnWithArrows } from './drawings';
import { readSheet, type Sheet, watchConnection } from './sheet';
import { toggleStep } from './steps';

const THUMB = 'data-foms-sheet-dwg-th';
/** 단추를 이미 맡은 시트. 두 번 맡으면 한 번 눌러 두 번 저장된다. */
const STARTED = 'data-foms-sheet-init';

/** 누른 자리마다 할 일. 겹쳐 있으면 위의 것만 한다. */
const ACTIONS: readonly (readonly [selector: string, run: (sheet: Sheet, node: HTMLElement) => unknown])[] = [
  [`[${THUMB}]`, (sheet, thumb) => showDrawing(sheet, parseInt(attr(thumb, THUMB), 10) || 0)],
  ['[data-foms-sheet-dwg-prev]', (sheet) => showDrawing(sheet, sheet.shown - 1)],
  ['[data-foms-sheet-dwg-next]', (sheet) => showDrawing(sheet, sheet.shown + 1)],
  ['[data-foms-sheet-dwg-open]', openDrawing],
  ['[data-foms-sheet-step]', (sheet, button) => toggleStep(sheet, button as HTMLButtonElement)],
  ['[data-foms-sheet-defect-toggle]', toggleReasons],
  ['[data-foms-sheet-defect-reason]', reportDefect],
];

function press(sheet: Sheet, target: Element): void {
  for (const [selector, run] of ACTIONS) {
    const node = target.closest<HTMLElement>(selector);
    if (!node) continue;
    run(sheet, node);
    return;
  }
}

function startSheet(page: HTMLElement): void {
  if (page.hasAttribute(STARTED)) return;
  page.setAttribute(STARTED, '1');
  const sheet = readSheet(page);
  explainWhenGray(sheet);
  page.addEventListener('click', (event) => press(sheet, event.target as Element));
  const stops = [...watchConnection(sheet), ...turnWithArrows(sheet)];
  if (stops.length) stopWhenRemoved(page, stops);
}

const startSheets = (): void => document.querySelectorAll<HTMLElement>('[data-foms-prod-sheet-page]').forEach(startSheet);

/** 첫 화면에서 왔으면 보던 날과 탭으로 돌아가게 한다. 다른 화면에서 왔으면 첫 화면을 그대로 연다. */
function keepBackAddress(): void {
  const back = document.querySelector('[data-foms-prod-back]');
  if (!back || !document.referrer) return;
  try {
    const from = new URL(document.referrer);
    const home = new URL(attr(back, 'href'), window.location.href);
    if (from.origin === window.location.origin && from.pathname === home.pathname) back.setAttribute('href', from.pathname + from.search);
  } catch {
    // 앞 주소를 읽지 못하면 첫 화면으로 돌아간다.
  }
}

export function startSheetPage(): void {
  keepBackAddress();
  startSheets();
  whileShown(['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'].map((name) => listen(document, name, startSheets)));
  offer<SheetPage>('FomsProductionSheetPage', { init: startSheets });
}
