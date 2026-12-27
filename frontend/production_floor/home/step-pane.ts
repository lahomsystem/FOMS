/**
 * 공정 줄에서 고른 주문의 판을 받는다.
 * 숨은 판까지 다 그리면 화면이 무거워 서버는 공정마다 판 하나만 그린다. 나머지는 줄을 누를 때 받고, 받은 판은 남겨 둔다.
 */

import { offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import type { StepPaneMaker, StepPanes } from '../lib/sheet-links';
import { addPane, hasPane, isGone, setWait, showPane, type Wait } from './step-pane-view';

type AddressOf = (row: Element) => string;

interface Request {
  id: string;
  stop: AbortController;
}

/** 공정마다 지금 받는 판. 새로 누르면 앞의 것은 버린다. */
const receiving = new Map<string, Request>();

const stepOf = (queue: Element): string => attr(queue, 'data-foms-home-stepq');
const idOf = (row: Element): string => attr(row, 'data-foms-home-qrow');
const chosenRow = (queue: Element): Element | null => queue.querySelector('[data-foms-home-qrow].is-on');

function dropRequest(step: string): void {
  receiving.get(step)?.stop.abort();
  receiving.delete(step);
}

function paneAddress(href: string, step: string, id: string): string {
  const url = new URL(href || window.location.href, window.location.href);
  url.searchParams.set('view', 'panel');
  url.searchParams.set('step', step);
  url.searchParams.set('order', id);
  return url.toString();
}

/** 받은 판의 글이나, 받지 못한 까닭. */
async function requestPane(url: string, { id, stop }: Request): Promise<{ html: string } | { failed: Wait }> {
  const response = await fetch(url, {
    credentials: 'same-origin', cache: 'no-store', signal: stop.signal, headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
  });
  if (response.status === 404) return { failed: 'gone' };
  if (!response.ok || response.headers.get('X-FOMS-HOME-PANEL') !== id) return { failed: 'bad' };
  return { html: await response.text() };
}

async function receivePane(queue: Element, row: Element, addressOf: AddressOf): Promise<void> {
  const step = stepOf(queue);
  const request: Request = { id: idOf(row), stop: new AbortController() };
  const isLast = (): boolean => receiving.get(step) === request;
  dropRequest(step);
  receiving.set(step, request);
  setWait(queue, 'load');
  let failed: Wait = '';
  try {
    const answer = await requestPane(paneAddress(addressOf(row), step, request.id), request);
    if (!isLast()) return;
    if ('html' in answer) addPane(queue, request.id, answer.html);
    else failed = answer.failed;
  } catch (error) {
    if (!isLast() || (error as Error).name === 'AbortError') return;
    failed = 'bad';
  }
  receiving.delete(step);
  setWait(queue, failed);
  if (!failed) showPane(queue, request.id);
}

/** 고른 줄의 판을 보인다. 다른 주문을 잘못 완료하지 않게 앞의 판부터 숨긴다. */
function select(row: Element, addressOf: AddressOf): void {
  const queue = row.closest('[data-foms-home-stepq]');
  if (!queue) return;
  const step = stepOf(queue);
  const id = idOf(row);
  showPane(queue, id);
  if (hasPane(queue, id)) {
    dropRequest(step);
    setWait(queue, '');
  } else if (receiving.get(step)?.id !== id) void receivePane(queue, row, addressOf);
}

/** 고른 줄의 판이 없고 받는 중도 아니면 받는다. */
function ensure(queue: Element, addressOf: AddressOf): void {
  if (!queue.querySelector('[data-foms-step-panes]')) return;
  const row = chosenRow(queue);
  if (row && !hasPane(queue, idOf(row)) && !receiving.has(stepOf(queue))) void receivePane(queue, row, addressOf);
}

function create(addressOf: AddressOf): StepPanes {
  return {
    select: (row) => select(row, addressOf),
    ensure: (queue) => ensure(queue, addressOf),
    isGone,
  };
}

/** 고른 줄이 목록 밖에 있으면 보이는 자리로 굴린다. 태블릿을 세워 판이 보이지 않으면 그대로 둔다. */
function reveal(queue: Element): void {
  if (!queue.querySelector('[data-foms-step-panes]')?.getClientRects().length) return;
  chosenRow(queue)?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

export function startStepPanes(): void {
  offer<StepPaneMaker>('FomsProdStepPanes', { create, reveal });
}
