/** 표 아래의 마감 기록: 받아서 그리고, 지급 완료와 마감 취소를 보낸다. */

import { find, make, need, refill } from '../lib/dom';
import { detailButton } from './closing-detail';
import { shortDay, won } from './format';
import { load } from './load';
import { request } from './server';
import { notice, type Closing, type Tab } from './state';

const STATUS_LABELS: Readonly<Record<string, string>> = { CLOSED: '마감', PAID: '지급 완료' };

function actionButton(text: string, attribute: string, id: number | string): HTMLButtonElement {
  const button = make('button', 's-ops-btn s-ops-btn--xs', text);
  button.type = 'button';
  button.setAttribute(attribute, String(id));
  return button;
}

function statusCell(item: Closing): HTMLTableCellElement {
  const paid = item.status === 'PAID';
  const status = item.status ?? '';
  const cell = make('td', paid ? 's-cm-paid' : '', STATUS_LABELS[status] || status);
  if (paid && item.paid_at) cell.append(make('span', 's-cm-dim', ` ${shortDay(item.paid_at)}`));
  return cell;
}

function downloadLink(tab: Tab, item: Closing): HTMLAnchorElement {
  const link = make('a', 's-ops-btn s-ops-btn--xs', '내려받기');
  const query = new URLSearchParams({ user_id: String(item.user_id), month: String(item.month) });
  link.href = `${tab.urls.exportCsv}?${query}`;
  link.setAttribute('download', '');
  return link;
}

/** 지급 완료는 마감한 달만, 마감 취소는 가장 최근 마감만 할 수 있다. */
function closingRow(tab: Tab, item: Closing, latest: boolean): HTMLTableRowElement {
  const open = item.status !== 'PAID';
  const actions = make('td', 's-cm-closing-actions', [detailButton(item), downloadLink(tab, item)]);
  if (open) actions.append(actionButton('지급 완료', 'data-settlement-cm-closing-paid', item.id));
  if (open && latest) actions.append(actionButton('마감 취소', 'data-settlement-cm-closing-cancel', item.id));
  return make('tr', '', [
    make('td', '', String(item.month ?? '')),
    make('td', 's-ops-num', String(item.line_count || 0)),
    make('td', 's-ops-num', won(item.gross)),
    make('td', 's-ops-num', won(item.net)),
    statusCell(item),
    actions,
  ]);
}

function boxOf(root: HTMLElement, box: HTMLElement) {
  return {
    box,
    body: need(root, '[data-settlement-cm-closings-rows]'),
    empty: need(root, '[data-settlement-cm-closings-empty]'),
    wrap: need(root, '[data-settlement-cm-closings-wrap]'),
  };
}

function showClosings(tab: Tab, view: ReturnType<typeof boxOf>): void {
  const list = tab.state.closings;
  refill(view.body, list.map((item, index) => closingRow(tab, item, index === 0)));
  view.empty.textContent = '아직 마감한 달이 없어요.';
  view.empty.hidden = list.length > 0;
  view.wrap.hidden = !list.length;
  view.box.hidden = false;
}

function showFailure(view: ReturnType<typeof boxOf>, text: string): void {
  view.empty.textContent = text;
  view.empty.hidden = false;
  view.wrap.hidden = true;
  view.box.hidden = false;
}

/** 고른 프리랜서의 마감 기록을 다시 읽는다. 차례는 서버가 준 그대로이고, 늦게 온 옛 답은 버린다. */
export async function loadClosings(tab: Tab): Promise<void> {
  const box = find(tab.root, '[data-settlement-cm-closings]');
  const state = tab.state;
  if (!box || !state.userId) return;
  const seq = ++state.closingSeq;
  const view = boxOf(tab.root, box);
  const query = new URLSearchParams({ user_id: String(state.userId) });
  try {
    const body = await request<{ closings?: Closing[] }>('GET', `${tab.urls.closings}?${query}`);
    if (seq !== state.closingSeq) return;
    const list = (body.data || {}).closings;
    state.closings = Array.isArray(list) ? list : [];
    showClosings(tab, view);
  } catch (error) {
    if (seq !== state.closingSeq) return;
    showFailure(view, (error as Error).message);
  }
}

function closingOf(tab: Tab, id: string): Closing | null {
  return tab.state.closings.find((each) => String(each.id) === id) ?? null;
}

export async function markPaid(tab: Tab, id: string): Promise<void> {
  const item = closingOf(tab, id);
  if (!item || !window.confirm(`${item.month} 지급 완료로 바꿀까요? 바꾼 뒤에는 마감을 취소할 수 없어요.`)) return;
  try {
    await request('POST', `${tab.urls.closings}/${encodeURIComponent(id)}/paid`);
    notice(tab, `${item.month} 지급 완료로 바꿨어요.`, false);
  } catch (error) {
    notice(tab, (error as Error).message, true);
  }
  void loadClosings(tab);
}

/** 취소하면 그 달의 줄이 표에 돌아오므로 표도 다시 읽는다. */
export async function cancelClosing(tab: Tab, id: string): Promise<void> {
  const item = closingOf(tab, id);
  if (!item) return;
  const answer = window.prompt(`${item.month} 마감을 취소하는 이유를 적어 주세요.`);
  if (answer === null) return;
  const reason = String(answer).trim();
  if (!reason) {
    notice(tab, '취소 이유를 적어 주세요.', true);
    return;
  }
  try {
    await request('DELETE', `${tab.urls.closings}/${encodeURIComponent(id)}`, { reason });
    notice(tab, `${item.month} 마감을 취소했어요.`, false);
    tab.state.rows = [];
    void load(tab);
  } catch (error) {
    notice(tab, (error as Error).message, true);
  }
  void loadClosings(tab);
}
