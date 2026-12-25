/** PC 도면 목록 창의 저장. [고치기]를 켠 화면에만 실린다. 막을지 말지는 서버가 정하고, 까닭도 서버 글 그대로 보인다. */

import { reasonText } from '../../shell/api';
import { offer } from '../../shell/hub';
import type { PartRow, PartSheet, PcSaved, PcSheetWrite } from '../lib/sheet-links';
import { OFFLINE, write, type Written } from '../lib/write';
import { refreshSteps } from './write-steps';

/** 물음이 뜬 자리를 이어서 눌러도 바로 제작 완료가 되지 않게 잠가 두는 시간. */
const LOCK_MS = 800;

interface Body {
  success?: boolean;
  data?: PcSaved['data'];
  error?: string;
  message?: string;
}

type Mark = NonNullable<NonNullable<PcSaved['data']>['mark']>;

/** 공용 저장 함수가 없는 화면에서는 `success` 가 참이라고 적힌 답만 저장된 것으로 본다. */
async function sendPlainly(url: string, body: object): Promise<Written<Body>> {
  const response = await fetch(url, {
    method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => null) as Body | null;
  const ok = response.ok && data?.success === true;
  return { ok, kind: ok ? 'ok' : 'error', status: response.status, data: data ?? {}, message: reasonText(data?.error) || data?.message || '' };
}

function failure({ kind, status, data, message }: Written<Body>): string {
  if (kind === 'network' || status === 0) return OFFLINE;
  return reasonText(data.error) || message || OFFLINE;
}

async function post(url: string, body: object): Promise<PcSaved> {
  try {
    const result = await ('fomsMutationFetch' in window ? write<Body>(url, body) : sendPlainly(url, body));
    const ok = result.ok && result.data.success !== false;
    return { ok, data: result.data.data ?? {}, message: ok ? '' : failure(result) };
  } catch {
    return { ok: false, message: OFFLINE };
  }
}

const orderUrl = (sheet: PartSheet, name: string): string => (
  `/api/orders/${encodeURIComponent(sheet.order_id)}/production/${name}`);

function mark(sheet: PartSheet, key: string, action: string, seen: string, extra: object = {}): Promise<PcSaved> {
  return post('/api/production/part-marks', {
    order_id: Number(sheet.order_id), drawing_key: key, part: sheet.part, action, seen, ...extra,
  });
}

/** 되돌린 뒤 작업하는 사람이 나 하나이고 아직 끝내지 않았다. */
function onlyMe({ holders = [] }: Mark, me: PartSheet['me']): boolean {
  const [first] = holders;
  return holders.length === 1 && first?.user_id != null && first.user_id === me && !first.done;
}

/** 빈 도면이면 서버가 시작과 완료를 함께 적고, 남이 작업 중이면 남은 몫을 대신 완료한다. */
const check = (sheet: PartSheet, row: PartRow): Promise<PcSaved> => mark(sheet, row.key, 'check', row.seen);

/** 완료를 취소한다. 이 창에서 시작과 완료를 한 번에 한 도면이면 시작까지 취소한다. */
async function uncheck(sheet: PartSheet, row: PartRow): Promise<PcSaved> {
  const undone = await mark(sheet, row.key, 'undo', row.seen);
  const now = (undone.ok && undone.data?.mark) || {};
  if (!row.undo_releases || now.state !== 'need' || !onlyMe(now, sheet.me)) return undone;
  return mark(sheet, row.key, 'release', 'need', { seen_by: Number(sheet.me) });
}

const stepSet = (sheet: PartSheet, done: boolean): Promise<PcSaved> => post(orderUrl(sheet, 'steps'), { key: sheet.part, done });

const askBox = (box: HTMLElement): HTMLElement | null => box.querySelector('[data-foms-pc-sheet-ask]');

function hideAsk(box: HTMLElement): void {
  const asking = askBox(box);
  if (asking) asking.hidden = true;
}

function ask(box: HTMLElement, sheet: PartSheet): boolean {
  const asking = askBox(box);
  const body = asking?.querySelector('[data-foms-pc-sheet-ask-body]');
  const yes = asking?.querySelector('[data-foms-pc-sheet-act="ask-yes"]');
  if (!asking || !body || !yes) return false;
  body.textContent = `${sheet.customer_name} #${sheet.order_id} · 도면 ${sheet.total}장이 모두 완료됐어요. 제작 완료하면 시공 대기로 넘어가요.`;
  asking.hidden = false;
  yes.setAttribute('aria-disabled', 'true');
  window.setTimeout(() => yes.removeAttribute('aria-disabled'), LOCK_MS);
  asking.scrollIntoView({ block: 'nearest' });
  asking.querySelector<HTMLElement>('[data-foms-pc-sheet-act="ask-no"]')?.focus();
  return true;
}

async function complete(box: HTMLElement, sheet: PartSheet): Promise<PcSaved> {
  const saved = await post(orderUrl(sheet, 'complete'), {});
  if (!saved.ok) return saved;
  hideAsk(box);
  return { ...saved, notice: '제작 완료했어요 — 시공 대기로 넘어갔어요', reload: true };
}

/** 첫 화면 줄은 저장할 때마다 이미 고쳤으므로, 주문이 생산을 벗어났을 때만 화면을 다시 받는다. */
function afterClose(root: HTMLElement, reload: boolean): void {
  if (root.hasAttribute('data-foms-prod-sheet-page')) {
    void refreshSteps(root);
    return;
  }
  if (!reload) return;
  const again = root.querySelector<HTMLElement>('[data-foms-home-reload]');
  if (again) again.click();
  else window.location.reload();
}

export function startPcSheetWrite(): void {
  offer<PcSheetWrite>('FomsPcSheetWrite', { check, uncheck, stepSet, ask, hideAsk, complete, afterClose });
}
