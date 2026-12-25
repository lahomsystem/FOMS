/** 실측 표의 담당자 묶기 · 동행 전달 단추 · 찾은 카드 돋보이기가 옛 스크립트와 같은지 본다. */

import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { initMeasurementMobile } from '../../../frontend/measure/board/focus-card';
import { apply } from '../../../frontend/measure/board/manager-rows';
import type { ManagerOrder } from '../../../frontend/measure/board/manager-rows';
import { startSalesDelivery } from '../../../frontend/measure/board/sales-delivery';
import { need, settled } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Reply } from '../support/server';

const old = (name: string): string => readFileSync(`static/js/measurement/${name}`, 'utf8').replace(/\r\n/g, '\n');
const globals = window as unknown as Record<string, unknown>;

/** 옛 스크립트를 돌린다. 문서에 건 것은 돌려준 신호로 거둔다. */
function runOld(name: string): AbortController {
  const leaving = new AbortController();
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener')
    .mockImplementation((kind: string, act: EventListenerOrEventListenerObject) => {
      listen(kind, act, { signal: leaving.signal });
    });
  for (const flag of ['__fomsMeasurementSalesDeliveryBound', '__FOMS_MEAS_MOBILE_BOUND']) Reflect.deleteProperty(globals, flag);
  (0, eval)(old(name));
  spy.mockRestore();
  return leaving;
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.replaceChildren();
  window.history.replaceState(null, '', '/');
});

const row = (id: string, manager: string, more = ''): string =>
  `<tr class="measurement-row" data-order-id="${id}"><td class="manager-cell" ${more}>${manager}</td></tr>`;
const detail = (id: string, attrs: string): string => `<tr class="measurement-detail-row" ${attrs}><td>${id}</td></tr>`;
const delivery = (id: string): string => `<tr class="meas-sd-row" data-ref-order-id="${id}"><td class="meas-sd-row__manager">옛</td></tr>
  <tr class="meas-sd-row" data-ref-order-id="${id}"><td></td></tr>`;
const manual = (seq: string, manager: string): string =>
  `<tr class="measurement-row measurement-row-manual" data-manual-seq="${seq}"><td class="manager-cell" data-bg="#111111">${manager}</td></tr>`;

describe('담당자끼리 모으기', () => {
  const TABLES: Record<string, string> = {
    '빈 표': '',
    '섞인 줄': delivery('3') + row('12', '나', 'data-bg="#abcdef" data-color="#123456"') + detail('12', 'data-order-id="12"')
      + row('3', ' Lee ') + detail('3', 'id="detail-3"') + row('5', '-') + row('4', 'lee', 'data-bg="#ff0000"') + detail('9', 'data-order-id="9"')
      + manual('2', '나') + manual('1', 'LEE') + manual('글', '') + row('', '다') + row('2', '')
      + row('7', '라', 'data-bg="#00ff00" data-bg-source="fallback"') + '<tr class="measurement-row" data-order-id="8"><td>담당 칸 없음</td></tr>',
    '색이 모자란 많은 담당자': Array.from({ length: 13 }, (_, i) => row(String(20 - i), `담당${String(i)}`) + delivery(String(20 - i))).join(''),
    '손 줄 뒤 펼친 줄': manual('1', '가') + detail('', '') + row('', '가') + detail('', 'data-order-id=""') + row('1', '가'),
  };

  it.each(Object.keys(TABLES).flatMap((name) => ([{}, { 나: 0, lee: 2, 라: 1 }, { 다: 0 }] as ManagerOrder[])
    .map((order) => [name, order] as const)))('담당자 차례와 색이 같다: %s %s', (name, order) => {
    runOld('manager-rows.js');
    const oldApply = (globals.FomsMeasManagerRows as { apply: typeof apply }).apply;
    const seen = [oldApply, apply].map((run) => {
      document.body.innerHTML = `<table><tbody>${TABLES[name] ?? ''}</tbody></table>`;
      const body = need(document, 'tbody');
      return [run(body, order), body.innerHTML, run(body, order), body.innerHTML];
    });
    expect(seen[1]).toEqual(seen[0]);
    expect(seen[1]?.[0]).toBe(name !== '빈 표');
  });
});

const CARD = `<div class="meas-sd-card"><span class="meas-sd-state meas-sd-state--assigned">배정</span><b data-meas-sd-who-name>가</b>
  <select data-meas-sd-manager-select="7/1" data-meas-sd-manager-current="가"><option value="">고르기</option><option>가</option><option>나</option></select>
  <button data-meas-sd-deliver="7/1"><i>전달 완료</i></button><p data-meas-sd-msg class="is-error">옛 글</p></div>`;
const BARE = '<button data-meas-sd-deliver="8">단추만</button><select data-meas-sd-manager-select="8"><option>가</option><option>나</option></select>';
const SCREENS: Record<string, string> = {
  카드: CARD, '카드 밖': BARE, '빈 카드': `<div class="meas-sd-card">${BARE}</div>`,
  '번호 없음': BARE.replace(/"8"/g, '""'), '없어진 담당': CARD.replace('current="가"', 'current="옛사람"'),
  '담당 모름': CARD.replace(' data-meas-sd-manager-current="가"', ''),
};
const REPLIES: Record<string, Reply> = {
  됨: () => json({ success: true }), '됨과 이름': () => json({ success: true, link: { ref_manager: '다른이' } }),
  '말로 거절': () => json({ success: false, message: '안 됩니다' }, 400), '오류 칸': () => json({ success: false, error: '오류' }),
  '까닭 없음': () => json({ success: false }), '됐다는데 번호가 500': () => json({ success: true }, 500),
  '빈 답': () => json(null), '글 아닌 답': () => page(502), 끊김: () => cut,
};
const CASES = Object.keys(SCREENS).flatMap((screen) => Object.keys(REPLIES).map((reply) => `${screen} / ${reply}`));

/** 옛것과 새것으로 같은 일을 하고 바로 뒤 화면 · 끝난 화면 · 나간 요청을 견준다. */
async function sameDelivery(name: string, act: () => unknown): Promise<string> {
  const [screen = '', reply = ''] = name.split(' / ');
  const seen: unknown[][] = [];
  for (const kind of ['old', 'new']) {
    const server = startServer();
    for (const id of ['7%2F1', '8']) server.on(`POST /api/orders/${id}/sales-delivery`, REPLIES[reply] ?? (() => cut));
    document.body.innerHTML = SCREENS[screen] ?? '';
    const leaving = kind === 'old' ? runOld('measurement-sales-delivery.js') : new AbortController();
    if (kind === 'new') startSalesDelivery(leaving.signal);
    const told: unknown[] = [act(), document.body.innerHTML, need<HTMLSelectElement>(document, 'select').disabled];
    act();
    await settled();
    const select = need<HTMLSelectElement>(document, 'select');
    told.push(document.body.innerHTML, select.value, select.disabled, server.requests);
    leaving.abort();
    act();
    await settled();
    expect(server.requests).toHaveLength((told[6] as unknown[]).length);
    seen.push(told);
  }
  expect(seen[1]).toEqual(seen[0]);
  return JSON.stringify(seen[1]);
}

describe('동행 전달', () => {
  it.each(CASES)('전달 완료: %s', async (name) => {
    const told = await sameDelivery(name, () => {
      const spot = document.querySelector('[data-meas-sd-deliver] i, [data-meas-sd-deliver]');
      return spot?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
    });
    expect(told.includes('"action":"deliver"')).toBe(!name.startsWith('번호 없음'));
  });

  it.each(CASES.flatMap((name) => [`${name} / 나`, `${name} / 가`, `${name} / `]))('담당 바꾸기: %s', async (name) => {
    const picked = name.split(' / ')[2] ?? '';
    const told = await sameDelivery(name, () => {
      const select = need<HTMLSelectElement>(document, 'select');
      select.value = picked;
      select.dispatchEvent(new Event('change', { bubbles: true }));
    });
    if (picked === '나' && !name.startsWith('번호 없음')) expect(told).toContain('"manager_name":"나"');
  });

  it('다른 곳을 누르면 아무 일도 없다', async () => {
    await sameDelivery('카드 / 됨', () => {
      need(document, 'b').click();
      need(document, 'b').dispatchEvent(new Event('change', { bubbles: true }));
      document.dispatchEvent(new Event('click'));
      document.dispatchEvent(new Event('change'));
    });
  });
});

describe('찾은 카드', () => {
  const card = '<div data-measurement-mobile-order-id="7">카드</div>';
  const root = (inside: string, on = 'true'): string => `<div class="erp-measurement-dashboard" data-erp-mobile-v2="${on}">${inside}</div>`;

  it.each([
    [root(card), '?focus_order=7', true], [root(card), '', false], [root(card), '?focus_order=8', false],
    [root(card, 'false'), '?focus_order=7', false], [root(card + '<i data-meas-glance></i>'), '?focus_order=7', false],
  ])('찾은 카드를 2.4초 돋보이게 한다 %#', (html, search, shines) => {
    vi.useFakeTimers();
    window.history.replaceState(null, '', `/${search}`);
    const seen = [(): void => { runOld('mobile.js').abort(); }, initMeasurementMobile].map((run) => {
      document.body.innerHTML = html;
      const moved = vi.fn();
      Element.prototype.scrollIntoView = moved;
      const told: unknown[] = [];
      run();
      for (const ms of [20, 2300, 200]) {
        vi.advanceTimersByTime(ms);
        told.push(document.body.innerHTML);
      }
      return [...told, moved.mock.calls];
    });
    expect(seen[1]).toEqual(seen[0]);
    expect(String(seen[1]?.[0]).includes('is-focused')).toBe(shines);
  });
});
