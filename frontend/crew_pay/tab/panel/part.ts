/** 표에서 기사님을 누르면 열리는 오른쪽 내역 창. */

import { onNotification } from '../../../shell/live';
import { syncAddress } from '../address';
import { drawBranch } from '../branch/panel';
import { add, chip, make } from '../dom';
import type { Parts } from '../parts';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Person } from '../types';
import { adjustBox, panelNotices } from './adjust';
import { drawAdvances } from './advance';
import { askWithoutPanel } from './alone';
import { dayTable } from './day-table';
import { CLOSE, panelHead, STEP } from './head';
import { drawInquiries, followInquiries } from './inquiry';
import { drawManualLines } from './manual';
import { keepPlace, placeTop } from './place';
import { gatherButtons, listenToMenus } from './row-menu';
import { addTickColumn } from './ticks';

/** 기사님이 시공비를 물었다는 알림의 종류. */
const NEW_INQUIRY = 'INSTALLER_PAY_INQUIRY';
/** 여기를 누르면 창을 닫지 않는다. 그 밖의 빈 곳을 누르면 닫는다. */
const KEEP_OPEN = '[data-settlement-ip-panel], [data-settlement-ip-dbackdrop], tr[data-settlement-ip-row], '
  + 'button, a, input, select, textarea, label, option';
const OPEN_DIALOG = '[data-settlement-ip-dbackdrop]:not([hidden])';
/** 지금 그려 둔 기사님의 열쇠. 같은 기사님을 다시 그릴 때만 스크롤 자리를 지킨다. */
const WHO = 'data-who';

const help = (text: string): HTMLParagraphElement => make('p', 's-ipp-phelp', text);

function checkList(tab: Tab, { checks = [] }: Person): HTMLElement[] {
  if (tab.state.data?.closed || !checks.length) return [];
  return [
    help('확인이 필요한 곳이 있습니다. 고치기 전에는 합계에 넣지 않는 줄이 있을 수 있습니다.'),
    add(make('div', 's-ipp-checks'), ...checks.map((reason) => chip(reason, 'warn'))),
  ];
}

function panelBody(tab: Tab, person: Person): HTMLDivElement {
  return add(make('div', 's-ipp-panelbody'),
    canWrite(tab) && help('밑줄 그은 금액이나 [5자까지] 표시를 누르면 고치는 창이 열리고, 시공자 바꾸기 · 품목 빼기 · 되돌리기는 [⋯] 안에 있습니다. 추가 금액은 옆의 [빼기]로 뺍니다. 고치거나 추가하면 이 기사님의 확인 끝이 풀립니다.'),
    ...panelNotices(tab, person),
    ...checkList(tab, person),
    dayTable(tab, person) ?? help(tab.state.day ? '고른 날에는 시공 내역이 없습니다.' : '이 달에는 시공 내역이 없습니다.'),
    adjustBox(person));
}

/** 문의와 가불과 직접 넣은 줄은 창에 붙은 표를 찾아 제 줄을 끼우므로 창을 다 그린 뒤에 부른다. */
function fillPanel(tab: Tab, person: Person): HTMLDivElement {
  const { panel } = tab.boxes;
  const body = panelBody(tab, person);
  panel.textContent = '';
  panel.classList.add('s-ipp');
  add(panel, panelHead(tab, person), body);
  drawInquiries(tab, person, body);
  drawAdvances(tab, person, body);
  drawManualLines(tab, person, body);
  gatherButtons(body);
  addTickColumn(tab, person);
  drawBranch(tab, person, body);
  return body;
}

function draw(tab: Tab): void {
  const { panel } = tab.boxes;
  const { data, panelKey } = tab.state;
  const person = panelKey ? data?.people?.find(({ worker_key: key }) => key === panelKey) : null;
  if (!person) {
    close(tab);
    return;
  }
  const isSame = panel.getAttribute(WHO) === panelKey;
  const scrolled = isSame ? panel.querySelector('.s-ipp-panelbody')?.scrollTop ?? 0 : 0;
  const body = fillPanel(tab, person);
  panel.setAttribute(WHO, person.worker_key);
  panel.classList.add('is-on');
  panel.setAttribute('aria-hidden', 'false');
  body.scrollTop = scrolled;
}

function close(tab: Tab): void {
  const { panel } = tab.boxes;
  tab.state.panelKey = null;
  panel.classList.remove('is-on');
  panel.setAttribute('aria-hidden', 'true');
  panel.removeAttribute(WHO);
  panel.textContent = '';
  tab.parts.table.markOpen();
  syncAddress(tab);
}

function open(tab: Tab, workerKey: string): void {
  tab.state.panelKey = workerKey;
  placeTop(tab);
  draw(tab);
  tab.parts.table.markOpen();
  syncAddress(tab);
}

/** 표에 보이는 차례대로 앞뒤 사람을 연다. 지금 사람이 표에 없으면 끝에서부터 연다. */
function step(tab: Tab, by: number): void {
  const { order, panelKey } = tab.state;
  const at = order.indexOf(panelKey ?? '');
  const start = by > 0 ? 0 : order.length - 1;
  const next = order[at < 0 ? start : at + by];
  if (next !== undefined) open(tab, next);
}

function onPanelClick(tab: Tab, target: Element): void {
  if (target.closest(`[${CLOSE}]`)) {
    close(tab);
    return;
  }
  const button = target.closest<HTMLButtonElement>(`[${STEP}]`);
  if (button && !button.disabled) step(tab, Number(button.getAttribute(STEP)));
}

function listen(tab: Tab): void {
  const { boxes, root, state, stops } = tab;
  const onClick = (event: MouseEvent) => {
    const target = event.target as Element;
    // 누른 것이 다시 그려져 이미 떨어져 나갔으면 어디를 눌렀는지 알 수 없다.
    if (state.panelKey && target.isConnected && !target.closest(KEEP_OPEN)) close(tab);
  };
  const onKey = (event: KeyboardEvent) => {
    if (event.key === 'Escape' && state.panelKey && !root.querySelector(OPEN_DIALOG)) close(tab);
  };
  boxes.panel.addEventListener('click', (event) => onPanelClick(tab, event.target as Element));
  document.addEventListener('click', onClick);
  document.addEventListener('keydown', onKey);
  stops.push(() => {
    document.removeEventListener('click', onClick);
    document.removeEventListener('keydown', onKey);
  });
}

export function detailPart(tab: Tab): Parts['detail'] {
  listenToMenus(tab);
  listen(tab);
  keepPlace(tab);
  tab.stops.push(onNotification(({ notification_type: type }) => {
    if (type === NEW_INQUIRY && tab.state.loaded) followInquiries(tab);
  }));
  return {
    open: (workerKey) => open(tab, workerKey),
    draw: () => draw(tab),
    close: () => close(tab),
    followInquiries: () => followInquiries(tab),
    askWithoutPanel: () => askWithoutPanel(tab),
    placeTop: () => placeTop(tab),
  };
}
