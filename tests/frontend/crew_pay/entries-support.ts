/** 추가 금액 창과 시공비 고치기 창 시험의 도우미. 옛 창과 새 창을 차례로 열어 같은 일을 시키고 견준다. */

import { expect, vi } from 'vitest';
import type { Tab } from '../../../frontend/crew_pay/tab/state';
import { need, press, settled } from '../support/screen';
import { startServer } from '../support/server';
import type { Reply, Sent } from '../support/server';
import { MONTH_API, good, monthData, openBoth } from './support';
import type { OldNames, OldTab } from './support';

export const ENTRIES_API = '/api/installer-pay/entries';
export const OK = '[data-settlement-ip-dok]';
export const ALT = '[data-settlement-ip-dalt]';
const BOX = '[data-settlement-ip-dbackdrop]';

vi.setConfig({ testTimeout: 30_000 });

/** 창에 보이는 것, 칸에 적힌 값, 지금 있는 칸. */
export function look(root: HTMLElement): unknown {
  const box = need(root, BOX);
  const fields = [...box.querySelectorAll<HTMLInputElement>('input, select, textarea, button')];
  return {
    html: box.outerHTML.replace(/ class=""/g, '').replace(/foms-settle-ip-f\d+/g, 'field'),
    fields: fields.map(({ type, value, checked, disabled, hidden }) => [type, value, !!checked, disabled, hidden]),
    focus: document.activeElement?.className,
  };
}

/** 창의 칸에 적는다. `at` 은 그 칸이 몇 번째인지다. */
export function write(root: HTMLElement, selector: string, value: string, at = 0): void {
  const field = need(root, BOX).querySelectorAll<HTMLInputElement>(selector)[at];
  if (!field) throw new Error(`창에 ${selector} 칸이 ${at + 1}개 없습니다.`);
  field.value = value;
  for (const name of ['input', 'change']) field.dispatchEvent(new Event(name, { bubbles: true }));
}

export function choose(root: HTMLElement, value: string): void {
  const radio = need<HTMLInputElement>(root, `${BOX} input[type=radio][value="${value}"]`);
  radio.checked = true;
  for (const name of ['input', 'change']) radio.dispatchEvent(new Event(name, { bubbles: true }));
}

export interface Ways {
  old(names: OldNames, tab: OldTab): unknown;
  now(tab: Tab): unknown;
}
type Act = (root: HTMLElement) => Promise<unknown> | void;

/** 옛 창과 새 창에 `act` 를 시켜 보이는 것과 보낸 요청이 같은지 보고, 새 창의 것을 준다. */
export async function windowsSame(ways: Ways, replies: () => Record<string, Reply>, act: Act): Promise<{ sent: Sent[]; seen: unknown; text: string }> {
  const { old, now } = await openBoth();
  const run = async (root: HTMLElement, open: () => unknown) => {
    const server = startServer();
    server.on(`GET ${MONTH_API}`, () => good(monthData()));
    server.on('GET /api/installer-pay/issues', () => good({ items: [], counts: {} }));
    server.on(`POST ${ENTRIES_API}`, () => good({ id: 1 }));
    for (const [route, reply] of Object.entries(replies())) server.on(route, reply);
    await open();
    await settled();
    const first = look(root);
    const seen = await act(root);
    for (let turn = 0; turn < 3; turn += 1) await settled();
    // 확인 필요 목록은 아직 옮기지 않아 새 탭이 부르지 않는다.
    const requests = server.requests.filter((sent) => !sent.path.endsWith('/issues'));
    return { first, seen, last: look(root), requests, text: need(root, '[data-settlement-ip-dmsg]').textContent };
  };
  // 한 시험에서 여러 번 열면 옛 이름공간에 앞의 탭도 남아 있다.
  const oldTab = old.names.mounts[old.names.mounts.length - 1] as OldTab;
  const oldSeen = await run(old.opened.root, () => ways.old(old.names, oldTab));
  old.opened.shell.remove();
  const nowSeen = await run(now.opened.root, () => ways.now(now.tab));
  expect(nowSeen).toEqual(oldSeen);
  return { sent: nowSeen.requests, seen: nowSeen.seen, text: nowSeen.text ?? '' };
}

/** 기록을 넣은 요청의 내용. */
export const entriesIn = ({ sent }: { sent: Sent[] }): unknown[] => sent.filter(({ method }) => method === 'POST').map(({ body }) => body);

/** 저장을 누르고, 누르기 바로 앞의 창 모습을 준다. */
export async function save(root: HTMLElement): Promise<unknown> {
  const before = look(root);
  await press(root, OK);
  return before;
}
