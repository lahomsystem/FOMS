/** 설정 화면 시험의 도우미. 옛 설정 화면과 새 설정 화면에 같은 일을 시키고 견준다. */

import { expect, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import type { Reply, Sent } from '../support/server';
import { good, openNew, openOld, outcomeOf } from './support';
import type { Opened, Setup } from './support';

export const SETTINGS_API = '/api/installer-pay/settings';
const PREVIEW_API = `${SETTINGS_API}/freight-preview`;
export const BODY = '[data-settlement-ip-settings-body]';
export const OPEN = '[data-settlement-ip-settings-open]';
export const BACK = '[data-settlement-ip-settings-back]';
export const SAVE = '[data-ip-save]';
/** 아직 옮기지 않은 상자의 제목 첫머리. extra-boxes.ts 를 채우면 여기서 지운다. */
const NOT_MOVED_BOXES = ['③', '⑤', '기사님별'];
/** 옛 화면이 귀를 한 번만 달려고 적어 두던 표시. */
const OLD_MARKS = ['data-ip-bound', 'data-ip-fr-bound', 'data-ip-ex-bound'];

/** 칸을 모두 채운 설정. 이름과 번호는 지어낸 것이다. */
export function settingsData(extra: object = {}): Record<string, unknown> {
  return {
    price_versions: [
      { effective_date: '2026-01-01', min_day_units: 5, rates: { 붙박이장: 40000 }, extras: [], as_items: [], freight: {} },
      {
        effective_date: '2026-10-01', min_day_units: 4.5, rates: { 붙박이장: 45000, 하프장: 0, 특수장: 30000 },
        extras: [
          { key: 'k1', label: '사다리차', unit_price: 120000, unit: '회', free_amount: false },
          { key: 'k2', label: '폐기물', unit_price: 0, unit: '', free_amount: true },
        ],
        as_items: [{ key: 'a1', label: '문짝 조정', amount: 30000 }, { key: 'a2', label: '무상', amount: 0 }],
        freight: { free_km: 80, base: 20000, step_km: 10, step_pay: 0, round_up_km: 5 },
      },
    ],
    category_rules: [
      { contains: '붙박이', category: '붙박이장' }, { contains: '손잡이', category: '시공비 아님' }, { contains: '선반', category: '선반장' },
    ],
    height_rules: [{ from: '붙박이장', to: '하프장', max_height: 1500 }],
    workers: [
      { name: '가나다', aliases: ['가나'], tax_type: 'WITHHOLD_3_3', user_id: 11, freight_regions: [{ region: '대구', amount: 0 }] },
      { name: '마바사', aliases: [], tax_type: null, user_id: null, freight_regions: [] },
    ],
    origin: { address: '가상시 시험로 1', lat: 37.5, lng: 127.1 },
    phone_level: 'basic', office_phone: '02-0000-0000', pay_day: 10,
    ...extra,
  };
}

export const answer = (settings: unknown = settingsData(), version = 7): Reply => () => good({
  version, settings, accounts: [{ id: 11, name: '가나다', username: 'test-a' }],
});

const isMovedBox = (box: Element): boolean => {
  const title = box.querySelector('h3')?.textContent ?? '';
  return !NOT_MOVED_BOXES.some((start) => title.startsWith(start));
};

/** 칸에 적힌 값과 잠긴 단추처럼 태그에는 남지 않는 것. */
function fieldsOf(root: Element): unknown[] {
  const boxes = [...root.querySelectorAll(`${BODY} > section`)].filter(isMovedBox);
  const fields = boxes.flatMap((box) => [...box.querySelectorAll<HTMLInputElement>('input, select, button')]);
  return fields.map(({ type, value, checked, disabled, hidden }) => [type, value, !!checked, disabled, hidden]);
}

/** 지금 어느 칸에 있는지. */
function focusOf(): string {
  const node = document.activeElement;
  return node ? `${node.tagName}#${node.id} ${node.getAttribute('aria-label') ?? ''} ${node.textContent?.slice(0, 20) ?? ''}` : '';
}

/** 지금 보이는 설정 화면과 보낸 요청. */
export function look(opened: Opened): object {
  const root = opened.root.cloneNode(true) as HTMLElement;
  for (const box of root.querySelectorAll(`${BODY} > section`)) if (!isMovedBox(box)) box.remove();
  for (const mark of OLD_MARKS) need(root, BODY).removeAttribute(mark);
  const outcome = outcomeOf({ ...opened, root }) as { requests: Sent[] };
  const requests = outcome.requests.filter((sent) => sent.path !== PREVIEW_API);
  return { ...outcome, requests, fields: fieldsOf(opened.root), focus: focusOf() };
}

type Act = (opened: Opened) => Promise<unknown> | void;

/** 옛것과 새것을 차례로 열어 같은 일을 시키고, 새것의 끝 모습을 준다. `setup` 이 함수면 열 때마다 새로 만든다. */
export async function expectSame(setup: Setup | (() => Setup), act: Act): Promise<{ requests: Sent[]; seen: unknown }> {
  const results: unknown[] = [];
  vi.spyOn(Math, 'random').mockReturnValue(0.5);
  for (const open of [openOld, openNew]) {
    const { replies, ...rest } = typeof setup === 'function' ? setup() : setup;
    const defaults = { [`GET ${SETTINGS_API}`]: answer(), [`POST ${PREVIEW_API}`]: () => good({ km: 86, freight: 20000 }) };
    const opened = await open({ ...rest, replies: { ...defaults, ...replies } });
    const seen = await act(opened);
    await settled();
    results.push({ ...look(opened), seen });
    // 옛 화면은 창을 떠날 때 묻는 귀를 떼지 않으므로, 닫힌 것으로 해 둔다.
    need(opened.root, '[data-settlement-ip-settings-view]').hidden = true;
    opened.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  }
  expect(results[1]).toEqual(results[0]);
  return results[1] as { requests: Sent[]; seen: unknown };
}

/** 설정 화면을 연 다음 시킬 일. */
export const opened = (act: Act): Act => async (screen) => {
  await press(screen.root, OPEN);
  return act(screen);
};

/** 칸에 적는다. `at` 은 같은 칸이 여럿일 때 몇 번째인지다(뒤에서 세면 음수). */
export function write({ root }: Opened, selector: string, value: string, at = 0): void {
  const fields = [...need(root, BODY).querySelectorAll<HTMLInputElement>(selector)];
  const field = fields[at < 0 ? fields.length + at : at] as HTMLInputElement;
  field.value = value;
  field.dispatchEvent(new Event('input', { bubbles: true }));
  field.dispatchEvent(new Event('change', { bubbles: true }));
}

export function tick({ root }: Opened, selector: string, checked: boolean, at = 0): void {
  const field = root.querySelectorAll<HTMLInputElement>(`${BODY} ${selector}`)[at] as HTMLInputElement;
  field.checked = checked;
  field.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 저장할 때 보낸 것. */
export const savedBy = ({ requests }: { requests: Sent[] }): unknown[] => requests.filter((sent) => sent.method === 'PUT').map((sent) => sent.body);

/** 값을 주거나, 틀렸으면 직원이 읽을 까닭을 준다. */
export function outcome(run: () => unknown): object {
  try {
    return { value: run() };
  } catch (error) {
    return { error: (error as Error).message };
  }
}
