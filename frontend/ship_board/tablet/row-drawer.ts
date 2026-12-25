/** 태블릿에서 누른 줄의 세부 서랍을 돕는다. 고른 날의 품목만 받게 하고, 시간 단추와 AS 기록을 맡는다. 저장은 공용 태블릿 서랍이 한다. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { listenOnDocument, pressFirst, stopWhenReplaced } from '../lib/listen';
import { serverPart } from '../lib/server-part';
import type { PartSwapped } from './swap-events';

const LOG = 'data-ship-as-log-url';
const LOG_STATE = 'data-ship-as-log-state';

/** 출고 서랍에는 금액을 보이지 않는다. AS 기록에서 금액이 실릴 수 있는 칸. */
const MONEY = '.as-rchart-field--billing, .as-billing-state';

interface PhotoViewer {
  open(photos: { url: string; name: string; type: string }[], index: number): void;
}

/** 줄을 누르면 서랍이 열리기 전에 고른 날짜를 서랍 주소에 붙인다. */
function addDay({ target }: Event): void {
  const row = target instanceof Element && target.closest('.foms-tablet-shipgrid-wrap tr[data-foms-sheet-url]');
  if (!row) return;
  const [url] = (row.getAttribute('data-foms-sheet-url') ?? '').split('?');
  if (!url) return;
  const day = document.getElementById('shipment-dashboard-config')?.getAttribute('data-selected-date') ?? '';
  row.setAttribute('data-foms-sheet-url', /^\d{4}-\d{2}-\d{2}$/.test(day) ? `${url}?date=${day}` : url);
}

/** AS 화면을 한 번 연 탭에서는 그 화면의 스크립트가 남아 파일을 열어 주므로, 두 번 열리지 않게 비킨다. */
function openFile(file: Element): void {
  if (ask('__FOMS_AS_TIMELINE_BOUND')) return;
  const url = file.getAttribute('data-file-url');
  if (!url) return;
  const viewer = file.getAttribute('data-file-image') === '1' && ask<PhotoViewer>('GlobalImageViewer');
  if (viewer) viewer.open([{ url, name: file.getAttribute('data-file-name') ?? '', type: 'image' }], 0);
  else window.open(url, '_blank', 'noopener');
}

function onClick({ target }: Event): void {
  const sheet = target instanceof Element && target.closest('.foms-ship-sheet');
  if (!sheet) return;
  const input = sheet.querySelector<HTMLInputElement>('input[data-tablet-assign-time]');
  const isTimePressed = input && pressFirst(target, {
    '[data-tablet-time-chip]': (chip) => { input.value = chip.value || chip.textContent.trim(); },
    '[data-tablet-time-custom-trigger]': () => {
      input.value = '';
      input.focus();
    },
  });
  if (!isTimePressed) pressFirst(target, { '.as-rchart-file': openFile });
}

function say(box: Element, text: string): void {
  setHtml(box, html`<p class="foms-ship-sheet__muted">${text}</p>`);
}

function offerRetry(box: Element): void {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'foms-ship-sheet__btn foms-ship-sheet__btn--wide';
  button.textContent = '다시 불러오기';
  button.addEventListener('click', () => void loadLog(box));
  box.append(button);
}

async function fetchLog(url: string): Promise<Html> {
  const response = await fetch(url, { credentials: 'same-origin', headers: { 'X-Requested-With': 'foms-ship-sheet' } });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return serverPart(response);
}

function showLog(box: Element, log: Html): void {
  setHtml(box, log);
  for (const field of box.querySelectorAll(MONEY)) field.remove();
  if (!box.querySelector('.as-rchart')) say(box, 'AS 기록이 없어요');
  box.setAttribute(LOG_STATE, 'done');
}

/** 받는 사이에 다른 줄의 서랍으로 바뀌었으면 그만둔다. */
async function loadLog(box: Element): Promise<void> {
  const url = box.getAttribute(LOG);
  if (!url) return;
  box.setAttribute(LOG_STATE, 'loading');
  say(box, 'AS 기록을 불러오는 중이에요…');
  try {
    const log = await fetchLog(url);
    if (box.isConnected) showLog(box, log);
  } catch (error) {
    console.error('AS 기록을 불러오지 못했습니다.', error);
    if (!box.isConnected) return;
    box.setAttribute(LOG_STATE, 'error');
    say(box, 'AS 기록을 못 불러왔어요');
    offerRetry(box);
  }
}

function onSwapped({ detail }: PartSwapped): void {
  if (detail?.source !== 'tablet-sheet') return;
  const box = document.querySelector('.foms-tablet-sheet__body')?.querySelector(`[${LOG}]:not([${LOG_STATE}])`);
  if (box) void loadLog(box);
}

export function startRowDrawer(root: HTMLElement): void {
  document.addEventListener('click', addDay, true);
  listenOnDocument(root, { click: onClick, 'foms:erp-shell-fragment-swapped': onSwapped });
  stopWhenReplaced(root, [() => document.removeEventListener('click', addDay, true)]);
}
