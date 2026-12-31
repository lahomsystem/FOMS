/** 이름판에서 고른 시공자를 저장한다. */
import { synced } from '../item-workers/refs';
import type { MovedRefs } from '../item-workers/refs-event';
import { raiseVersion, saveInLine } from '../lib/save-line';
import { drawCell, drawNames } from './name-buttons';
import { board, closeBoard, say, setBusy } from './name-panel';
import { applyCounts, cellNames } from './name-people';

/** 보낸 칸만 바뀐다. */
interface Change {
  /** 품목 참조마다의 시공자. */
  item_workers?: Record<string, string[]>;
  construction_workers?: string[];
}

interface Saved {
  version?: number | null;
  item_refs?: MovedRefs | null;
  item_workers?: Record<string, string[]>;
}

interface Reply {
  status: number;
  data: { success?: boolean; message?: string; data?: Saved | null };
}

/** 다른 사람이 먼저 고쳤다는 글을 읽을 틈(밀리초). */
const READING = 1200;

function newKey(): string {
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `ship-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

const versionOf = (cell: Element): string | null => cell.closest('[data-version]')?.getAttribute('data-version') ?? null;

/** 읽어 둔 판 번호를 함께 보낸다. 본 시공자를 보이는 줄이면 서버가 본 시공자만 고치게 한다. */
function bodyFor(cell: Element, change: Change, version: string | null): object {
  return {
    ...change,
    ...(cell.closest('[data-ship-main-row]') && { main_row: true }),
    ...(version && { settings_version: Number(version) }),
  };
}

const orderOf = (cell: Element): string => cell.closest('[data-order-id]')?.getAttribute('data-order-id') ?? '';

async function request(cell: Element, change: Change, version: string | null): Promise<Reply> {
  const orderId = orderOf(cell);
  const response = await fetch(`/api/erp/shipment/update/${encodeURIComponent(orderId)}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey() },
    body: JSON.stringify(bodyFor(cell, change, version)),
  });
  const data = await response.json().catch(() => ({ success: false, message: '서버 응답 형식 오류' })) as Reply['data'] | null;
  return { status: response.status, data: data || {} };
}

/** 알린 뒤 판을 닫는다. 그사이 직원이 판을 닫고 다른 판을 열었으면 그대로 둔다. */
function closeSoon(): void {
  say('다른 사람이 먼저 고쳤어요. 다시 받을게요');
  board.changed = true;
  const mine = board.opened;
  window.setTimeout(() => {
    if (board.opened === mine) closeBoard();
  }, READING);
}

/** 저장했으면 서버가 돌려준 값을, 저장하지 못했으면 까닭을 적고 `null` 을 준다. */
function settle(cell: Element, { status, data }: Reply): Saved | null {
  if (status === 409) {
    closeSoon();
    return null;
  }
  if (status === 403 || !data.success) {
    say(status === 403 ? data.message || '권한이 없습니다.' : `오류: ${data.message || '저장 실패'}`);
    return null;
  }
  board.changed = true;
  const saved = data.data || {};
  synced(cell, saved);
  raiseVersion(orderOf(cell));
  return saved;
}

export async function post(cell: Element, change: Change): Promise<Saved | null> {
  const seen = versionOf(cell);
  setBusy(true);
  say('');
  try {
    return await saveInLine(orderOf(cell), async (isEarly) => {
      const reply = await request(cell, change, isEarly ? seen : versionOf(cell));
      setBusy(false);
      return settle(cell, reply);
    }, true);
  } catch (error) {
    setBusy(false);
    console.error('[tablet-ship-assign] 시공자 저장 실패:', error);
    say('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
    return null;
  }
}

/** 품목으로 나누지 않은 칸을 저장한다. 그날 안 보이는 품목이 따로 있는 주문은 칸에 적힌 품목만 고친다. */
export async function save(cell: HTMLElement, names: string[]): Promise<void> {
  const before = cellNames(cell);
  if (board.busy || before.join('|') === names.join('|')) return;
  const ref = cell.getAttribute('data-item-ref');
  if (!await post(cell, ref ? { item_workers: { [ref]: names } } : { construction_workers: names })) return;
  applyCounts(cell, before, names);
  drawCell(cell, names);
  if (board.opened?.cell === cell) drawNames(board.opened.panel, cell);
}
