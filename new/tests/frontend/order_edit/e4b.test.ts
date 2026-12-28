/** 이어쓰기 · 화면 돌리기 · 칸 바로 저장이 옛 스크립트와 똑같이 움직이는지 본다. */
import { describe, expect, it, vi } from 'vitest';
import oldCohort from '../../../static/js/orders/erp-order-cohort.js?raw';
import oldInline from '../../../static/js/foms/inline-edit.js?raw';
import { nextTurn } from '../support/turn';
import { KEY, el, hide, press, same, tell } from './e4a-both';

const EDIT = { order: 31 };
const RESUME = '#erp-restore-resume';
const NOW = new Date(2026, 2, 5, 9, 20, 7).getTime();
const MINUTE = 60_000;
const HOUR = 60 * MINUTE;

describe('이어쓰기', () => {
  const draftAt = (updated_at_ms: number | null, updated_at?: string) => same({ order: 0 }, () => el('#erp-restore-time').textContent, (server) => {
    server.draft = { order_id: 501, draft_token: '서버', has_content: true, mutation_version: 3, structured_data: {}, updated_at, updated_at_ms: updated_at_ms as number };
  });

  it.each([
    [0, '방금 전'], [59_000, '방금 전'], [MINUTE, '1분 전'], [59 * MINUTE, '59분 전'], [HOUR, '1시간 전'], [23 * HOUR, '23시간 전'],
    [24 * HOUR, '어제'], [47 * HOUR, '어제'], [48 * HOUR, '3월 3일'], [-HOUR, '방금 전'],
  ])('%d 밀리초 전 글은 언제 쓴 것인지 짧게 적는다', async (ago, words) => {
    expect((await draftAt(NOW - ago)).result).toBe(words);
  });

  it.each([
    ['2026-03-05 08:50:00', '30분 전'], ['Thu, 05 Mar 2026 09:10:00', '10분 전'], ['언제인지 모름', ''], [undefined, '방금 전'],
  ])('숫자가 없으면 서버가 준 글 %s 로 읽는다', async (written, words) => {
    expect((await draftAt(null, written)).result).toBe(words);
  });

  it('입금 확인은 서버에서 막 받은 것을 두고, 손으로 넣은 견적 줄은 작업본에서 살린다', async () => {
    const work = (more: object) => localStorage.setItem(KEY.edit, JSON.stringify({
      format: 2, ts: NOW - HOUR, order_id: 31, edit: true, base_version: 5, base_stage: 'RECEIVED',
      payload: { draft_token: '', notes: '쓰던 메모', structured_data: { workflow: { stage: 'RECEIVED' }, ...more } },
    }));
    const { last, result } = await same(EDIT, async ({ wait }) => {
      const coin = el('.erp-payment-confirm-btn');
      coin.insertAdjacentHTML('beforeend', '<img class="erp-custom-payment-icon">');
      press(RESUME);
      await wait(10);
      return coin.dataset.confirmed;
    }, (server) => {
      Object.assign(server.orders[31]!.structured_data as object, { payment: { deposit: 1000, deposit_confirmed: true }, shipment: { item_workers: { a: ['김철수'] } } });
      work({ payment: { deposit: 2000, deposit_confirmed: false }, estimate_preview: { manual_rows: [{ name: '손으로 넣은 줄' }] }, shipment: { construction_workers: ['이영희'] } });
    });
    expect(result).toBe('1');
    expect(last.copy).toMatchObject({ payment: { deposit_confirmed: true }, shipment: { item_workers: { a: ['김철수'] } }, estimate_preview: { manual_rows: [{ name: '손으로 넣은 줄' }] } });
    expect(el('#erp-construction-workers').value).toBe('이영희');
    expect(el('#erp-notes').value).toBe('쓰던 메모');
  });

  it.each([[undefined, false], [2, true]])('꼴이 %s 인 단가 붙은 작업본을 %s 로 묻는다', async (format, asked) => {
    const { result } = await same(EDIT, () => el('#erp-restore-banner').style.display !== 'none', () => {
      localStorage.setItem(KEY.edit, JSON.stringify({
        format, ts: NOW - HOUR, order_id: 31, edit: true, base_version: 5, base_stage: 'RECEIVED',
        payload: { draft_token: '', notes: '쓰던 메모', structured_data: { items: [{ pricing: { unit: 1 } }] } },
      }));
    });
    expect(result).toBe(asked);
  });

  it('견적을 이어쓰면 받아 둔 견적을 비우게 한다', async () => {
    const { result } = await same(EDIT, async ({ wait }) => {
      const cleared = vi.fn();
      Object.assign(window, { erpInvalidateEstimateCache: cleared });
      Reflect.set(window, '__erpStructuredLoadSucceeded', false);
      press(RESUME);
      await wait(10);
      Reflect.deleteProperty(window, 'erpInvalidateEstimateCache');
      return [cleared.mock.calls.length, Reflect.get(window, '__erpStructuredLoadSucceeded')];
    }, () => {
      localStorage.setItem(KEY.edit, JSON.stringify({ format: 2, ts: NOW, order_id: 31, edit: true, base_version: 5, base_stage: 'RECEIVED', payload: { draft_token: '', notes: '쓰던 메모', structured_data: {} } }));
    });
    expect(result).toEqual([1, true]);
  });

  it('입금 확인을 눌러도 저장하고, 표시는 2.2초 뒤 감춘다', async () => {
    const { result } = await same({ order: 0 }, async ({ type, wait, shot }) => {
      type('#erp-customer-name', '홍길동');
      await wait(2600);
      const seen = [el('#erp-autosave-indicator').className];
      await wait(2300);
      seen.push(el('#erp-autosave-indicator').className);
      shot();
      el('#erp-notes').value = '누르기 전에 바뀐 값';
      press('#mark');
      await wait(3000);
      return seen;
    });
    expect(result).toEqual(['', 'd-none']);
  });

  it('고르기만 해도(change) 저장한다', async () => {
    const { last } = await same(EDIT, async ({ wait }) => {
      el('#erp-notes').value = '골라 넣은 값';
      el('#erp-notes').dispatchEvent(new Event('change', { bubbles: true }));
      await wait(700);
    });
    expect(JSON.stringify(last)).toContain('골라 넣은 값');
  });

  it('가려지면 바로 적고, 다시 이어지면 못 보낸 것을 보낸다', async () => {
    const { last } = await same({ order: 0 }, async ({ server, type, wait, shot }) => {
      type('#erp-customer-name', '홍길동');
      hide('hidden');
      await wait(10);
      shot();
      server.online = false;
      type('#erp-customer-name', '김철수');
      await wait(3000);
      server.online = true;
      tell('online', window);
      await wait(10);
    });
    expect(JSON.stringify(last.server)).toContain('김철수');
  });
});

/** 떠날 때 떼려고 문서에 묶는 듣기를 적어 둔다. */
function watchDocument(): () => void {
  const undo: (() => void)[] = [];
  const own = document.addEventListener;
  document.addEventListener = (name: string, heard: EventListenerOrEventListenerObject, options?: boolean | AddEventListenerOptions) => {
    undo.push(() => { document.removeEventListener(name, heard, options); });
    own.call(document, name, heard, options);
  };
  return () => { document.addEventListener = own; for (const one of undo) one(); };
}

const runOld = (script: string) => () => { new Function(script.replace(/\r\n/g, '\n'))(); };

/** 같은 일을 옛것과 새것에 시키고 적은 것이 같은지 본 뒤 새것이 적은 것을 준다. */
async function both(old: string, load: () => Promise<() => void>, act: (start: () => void, log: unknown[]) => Promise<void>): Promise<unknown[]> {
  const logs: unknown[][] = [];
  for (const kind of ['old', 'new']) {
    vi.resetModules();
    vi.useFakeTimers({ now: NOW, toFake: ['setTimeout', 'clearTimeout', 'Date'] });
    Reflect.deleteProperty(window, 'fomsHub');
    document.body.innerHTML = '';
    document.body.className = '';
    document.documentElement.className = '';
    const leave = watchDocument();
    const log: unknown[] = [];
    try {
      await act(kind === 'old' ? runOld(old) : await load(), log);
      logs.push(log);
    } finally {
      leave();
      vi.useRealTimers();
      vi.restoreAllMocks();
    }
  }
  expect(logs[1]).toEqual(logs[0]);
  return logs[1]!;
}

describe('화면 돌리기', () => {
  const PHONE = '<div id="erp-order-form-mobile"><form class="erp-order-mobile-form"><input id="name"></form></div>';
  const PC = '<div id="erp-order-form-legacy"><form class="foms-page-form"></form></div>';

  interface Tablet { turn: () => void; show: (html: string) => void; save: () => void; dirty: { now: boolean }; log: unknown[] }

  const turning = (first: string, step: (tablet: Tablet) => void, { old = false, autosave = true } = {}) => both(
    oldCohort,
    async () => (await import('../../../frontend/order_edit/autosave/cohort')).startOrderCohort,
    async (start, log) => {
      Reflect.deleteProperty(window, '__ERP_COHORT_CTRL_BOUND');
      Reflect.deleteProperty(window, 'fomsErpAutosave');
      const heard: (() => void)[] = [];
      const add = (one: () => void) => { heard.push(one); };
      vi.spyOn(window, 'matchMedia').mockImplementation((query) => {
        log.push(['너비를 물음', query]);
        return (old ? { addListener: add } : { addEventListener: (name: string, one: () => void) => { log.push(name); add(one); } }) as never;
      });
      vi.spyOn(window.location, 'reload').mockImplementation(() => { log.push('새로 고침'); });
      const dirty = { now: false };
      if (autosave) Object.assign(window, { fomsErpAutosave: { isDirty: () => dirty.now } });
      const look = () => { log.push([document.body.innerHTML, document.documentElement.className, Reflect.get(window, '__ERP_COHORT_CTRL_BOUND')]); };
      const show = (html: string) => { document.body.innerHTML = html; start(); look(); };
      show(first);
      step({ show, dirty, log, turn: () => { for (const one of heard) one(); look(); }, save: () => { tell('erp:order-saved'); look(); } });
    },
  );
  const reloads = (log: unknown[]) => log.filter((one) => one === '새로 고침').length;

  it('고친 것이 없으면 바로 새로 고친다', async () => {
    expect(reloads(await turning(PHONE, ({ turn }) => { turn(); }))).toBe(1);
    expect(reloads(await turning(PC, ({ turn, save }) => { save(); turn(); }, { old: true }))).toBe(1);
    expect(reloads(await turning(PC, ({ turn }) => { turn(); }, { autosave: false }))).toBe(1);
  });

  it.each([PHONE, PC, '<div id="erp-order-form-mobile"></div>'])('고친 것이 있으면 그대로 두고, 저장한 뒤 새로 고친다 %#', async (html) => {
    const log = await turning(html, ({ turn, dirty, save }) => { dirty.now = true; turn(); dirty.now = false; turn(); save(); });
    expect(reloads(log)).toBe(1);
    expect(document.querySelectorAll('#erp-cohort-freeze-banner')).toHaveLength(1);
  });

  it('두 폼을 싣지 않는 화면에서는 지켜보지 않다가, 주문서로 옮기면 한 번만 묶는다', async () => {
    const log = await turning('<p>목록</p>', ({ show, turn }) => { turn(); show(PC); show(PHONE); turn(); });
    expect(reloads(log)).toBe(1);
    expect(log.filter((one) => one === 'change')).toHaveLength(1);
  });

  it('띠가 떠 있을 때 다른 주문으로 옮기면 띠는 사라지고, 저장하면 새로 고친다', async () => {
    const log = await turning(PHONE, ({ show, turn, dirty, save }) => { dirty.now = true; turn(); show(PC); turn(); save(); });
    expect(reloads(log)).toBe(1);
    expect(document.querySelector('#erp-cohort-freeze-banner')).toBeNull();
  });

  it('이미 띠가 있으면 하나 더 만들지 않는다', async () => {
    await turning(`${PC}<p id="erp-cohort-freeze-banner"></p>`, ({ turn, dirty }) => { dirty.now = true; turn(); });
    expect(document.querySelectorAll('#erp-cohort-freeze-banner')).toHaveLength(1);
  });
});

describe('칸 바로 저장', () => {
  const row = (at: number) => `<div class="card" id="row${at}"><input data-erp="color"><input data-erp="price"><input data-erp="width">
    <button data-foms-inline-save-item><i></i></button><button class="other"></button></div>`;
  const page = ({ order = '31', on = 'true' } = {}) => `<div id="erp-order-config" data-order-id="${order}" data-foms-inline-enabled="${on}"></div>
    <div id="erp-order"><div id="erp-form"><div class="col-12"><input id="erp-customer-phone" value="처음 번호"></div>
    <div><input id="erp-address" value="처음 주소"></div><div class="col-md-4"><input id="erp-measurement-date"><input id="erp-construction-date"></div>
    <div id="erp-items">${row(0)}${row(1)}<div data-item-index="2"><textarea data-erp="misc"></textarea></div></div></div></div>`;

  type Answer = { status?: number; body?: unknown; wait?: number } | 'cut';
  interface Page {
    log: unknown[];
    /** 저장할 때마다 차례로 줄 답. 다 쓰면 잘 저장됐다고 답한다. */
    answers: Answer[];
    show: (html: string) => Promise<void>;
    write: (selector: string, value: string) => void;
    leave: (selector: string) => void;
    wait: (ms: number) => Promise<void>;
    online: (now: boolean) => void;
    queue: () => void;
    toast: () => string | null;
  }

  const settle = async () => { for (let i = 0; i < 4; i += 1) await nextTurn(); };

  const inline = (step: (page: Page) => Promise<void>, html = page(), known: unknown = { success: true, structured_updated_at: '처음' }) => both(
    oldInline,
    async () => (await import('../../../frontend/order_edit/autosave/inline')).startInlineEdit,
    async (start, log) => {
      for (const name of ['fomsOfflineEnqueueRequest', 'fomsProductItem']) Reflect.deleteProperty(window, name);
      const answers: Answer[] = [];
      let saved = 0;
      let connected = true;
      vi.spyOn(navigator, 'onLine', 'get').mockImplementation(() => connected);
      const fetch = async (url: string, options: RequestInit) => {
        log.push(['보냄', url, options]);
        if (options.method !== 'PATCH') {
          if (known === 'cut') throw new TypeError('끊김');
          return new Response(JSON.stringify(known));
        }
        const answer = answers.shift() ?? {};
        if (answer === 'cut') throw new TypeError('끊김');
        if (answer.wait) await new Promise((resolve) => { setTimeout(resolve, answer.wait); });
        saved += 1;
        return new Response(JSON.stringify('body' in answer ? answer.body : { success: true, structured_updated_at: `저장${saved}` }), { status: answer.status ?? 200 });
      };
      Object.assign(window, { fetch, alert: (words: string) => { log.push(['창', words]); } });
      for (const name of ['foms:change-reason-required', 'foms-inline-saved']) document.addEventListener(name, (ev) => { log.push([name, (ev as CustomEvent).detail]); });
      const look = () => { log.push([document.body.className, document.body.innerHTML]); };
      const show = async (next: string) => {
        document.querySelector('#screen')?.remove();
        document.body.insertAdjacentHTML('afterbegin', `<div id="screen">${next}</div>`);
        start();
        await settle();
        look();
      };
      await show(html);
      await step({
        log, answers, show,
        write: (selector, value) => { el(selector).dispatchEvent(new Event('focus')); el(selector).dispatchEvent(new Event('focusin', { bubbles: true })); el(selector).value = value; },
        leave: (selector) => { el(selector).dispatchEvent(new Event('blur')); },
        wait: async (ms) => { await settle(); await vi.advanceTimersByTimeAsync(ms); await settle(); look(); },
        online: (now) => { connected = now; },
        queue: () => { Object.assign(window, { fomsOfflineEnqueueRequest: async (...given: unknown[]) => { log.push(['줄 세움', given]); } }); },
        toast: () => document.querySelector('#foms-inline-toast.is-visible')?.textContent ?? null,
      });
      look();
    },
  );
  type Sent = [string, string, RequestInit];
  const patches = (log: unknown[]) => (log as Sent[]).filter((one) => one[0] === '보냄' && one[2].method === 'PATCH')
    .map(([, url, { headers, body }]) => [url.split('/')[3], (headers as Record<string, string>)['X-If-Match'], ...Object.values(JSON.parse(String(body)) as object)]);
  const said = (log: unknown[], name: string) => (log as unknown[][]).filter((one) => one[0] === name).map((one) => one[1]);
  const PHONE = '#erp-customer-phone';
  const PHONE_SAVE = '.col-12 .foms-inline-save-btn';
  const COLOR = '#row1 [data-erp=color]';
  const UNDO = '.foms-inline-toast__undo';

  it('칸을 떠나면 0.4초 뒤 저장하고, 그 안에 다시 떠나면 한 번만 보낸다', async () => {
    const log = await inline(async ({ write, leave, wait, toast }) => {
      write(COLOR, '흰색');
      leave(COLOR);
      await wait(399);
      write(COLOR, '회색');
      leave(COLOR);
      await wait(399);
      expect(toast()).toBeNull();
      await wait(1);
      expect(toast()).toBe('저장됨');
      write('textarea', '메모');
      leave('textarea');
      await wait(400);
      await wait(2199);
      expect(toast()).toBeNull();
    });
    expect(patches(log)).toEqual([['31', '처음', 'items.1.color', '회색'], ['31', '저장1', 'items.2.misc', '메모']]);
    expect(said(log, 'foms-inline-saved')[0]).toEqual({ field: 'items.1.color', itemIndex: 1 });
  });

  it('[저장]을 누르면 저장하고 5초 안에 되돌릴 수 있다', async () => {
    const log = await inline(async ({ write, leave, wait, toast }) => {
      write(PHONE, '새 번호');
      leave(PHONE);
      await wait(1000);
      press(PHONE_SAVE);
      await wait(4999);
      expect(toast()).toBe('저장됨실행 취소');
      press(UNDO);
      await wait(0);
      expect(toast()).toBe('저장됨');
      press(PHONE_SAVE);
      await wait(5000);
      expect(toast()).toBeNull();
      write('#erp-measurement-date', '2026-03-09');
      press('.col-md-4 .foms-inline-save-btn');
      await wait(0);
    });
    expect(patches(log)).toEqual([
      ['31', '처음', 'parties.customer.phone', '새 번호'], ['31', '저장1', 'parties.customer.phone', '처음 번호'],
      ['31', '저장2', 'parties.customer.phone', '새 번호'], ['31', '저장3', 'schedule.measurement.date', '2026-03-09'],
    ]);
  });

  it('띠는 2.2초 동안 떠 있고, 실행 취소는 칸에 막 들어갔을 때의 값으로 되돌린다', async () => {
    const log = await inline(async ({ write, wait, toast }) => {
      write(PHONE, '둘째 번호');
      write(PHONE, '셋째 번호');
      press(PHONE_SAVE);
      await wait(0);
      press(UNDO);
      await wait(5000);
      write('#row0 [data-erp=price]', '100');
      write('#row0 [data-erp=price]', '200');
      press('#row0 [data-foms-inline-save-item]');
      await wait(0);
      press(UNDO);
      await wait(5000);
      write(COLOR, '흰색');
      el(COLOR).dispatchEvent(new Event('blur'));
      await wait(400);
      await wait(2199);
      expect(toast()).toBe('저장됨');
      await wait(1);
      expect(toast()).toBeNull();
    });
    expect(patches(log).map((one) => one[3])).toEqual(['셋째 번호', '둘째 번호', '200', '100', '흰색']);
  });

  it('품목 줄의 [저장]은 그 줄의 금액과 날짜만 저장한다', async () => {
    const log = await inline(async ({ write, leave, wait }) => {
      write('#row1 [data-erp=price]', '5000');
      leave('#row1 [data-erp=price]');
      write('#row1 [data-erp=width]', '30');
      leave('#row1 [data-erp=width]');
      press('#row1 .other');
      await wait(1000);
      press('#row1 [data-foms-inline-save-item] i');
      await wait(0);
      press(UNDO);
      await wait(0);
    });
    expect(patches(log)).toEqual([['31', '처음', 'items.1.price', '5000'], ['31', '저장1', 'items.1.price', '']]);
  });

  it('겹쳤거나 거절당하면 알리고, 고친 때는 그대로 둔다', async () => {
    const log = await inline(async ({ answers, wait, toast }) => {
      answers.push({ status: 409, body: { success: false } }, { status: 400, body: { success: false } }, { body: null }, { body: { success: true } });
      press(PHONE_SAVE);
      await wait(0);
      expect(toast()).toBeNull();
      for (const words of ['저장 실패', '저장 실패', '저장됨실행 취소', '저장됨실행 취소']) {
        press(PHONE_SAVE);
        await wait(0);
        expect(toast()).toBe(words);
      }
    });
    expect(said(log, '창')).toEqual(['다른 기기에서 변경되었습니다. 새로고침 후 다시 시도해주세요.']);
    expect(patches(log).map((one) => one[1])).toEqual(['처음', '처음', '처음', '처음', '처음']);
  });

  it('바꾼 까닭이 있어야 하면 알린다', async () => {
    const log = await inline(async ({ answers, wait }) => {
      answers.push({ body: { success: true, change_reason_required: true, change_set: { id: 7 } } }, { body: { success: true, change_reason_required: true } }, { body: { success: true, change_set: { id: 8 } } });
      for (let i = 0; i < 3; i += 1) { press(PHONE_SAVE); await wait(0); }
    });
    expect(said(log, 'foms:change-reason-required')).toEqual([{ orderId: 31, changeSet: { id: 7 }, mode: 'inline' }]);
  });

  it('끊기면 줄을 세우고, 줄이 없으면 실패를 알린다', async () => {
    const log = await inline(async ({ answers, online, queue, wait, toast }) => {
      answers.push('cut');
      press(PHONE_SAVE);
      await wait(0);
      expect(toast()).toBe('저장 실패');
      online(false);
      answers.push('cut');
      press(PHONE_SAVE);
      await wait(0);
      expect(toast()).toBe('저장 실패');
      queue();
      press(PHONE_SAVE);
      await wait(0);
      expect(toast()).toBe('오프라인 저장됨 · 연결 시 동기화');
      online(true);
      answers.push('cut');
      press(PHONE_SAVE);
      await wait(0);
      expect(toast()).toBe('오프라인 저장됨 · 연결 시 동기화');
    });
    expect(said(log, '줄 세움')).toHaveLength(2);
    expect(patches(log)).toHaveLength(3);
  });

  it.each([['cut'], [null], [{ success: false, structured_updated_at: '안 씀' }], [{ success: true }]])('고친 때를 못 받아도 저장한다 %#', async (known) => {
    const log = await inline(async ({ wait }) => { press(PHONE_SAVE); await wait(0); }, page(), known);
    expect(patches(log)[0]?.[1]).toBe('');
  });

  it('바로 저장을 끄거나 주문 번호가 없으면 아무것도 하지 않는다', async () => {
    for (const html of [page({ on: 'false' }), page({ order: '0' }), page({ order: '' }), '<p>목록</p>']) {
      expect(said(await inline(async () => {}, html), '보냄')).toEqual([]);
      expect(document.body.className).toBe('');
    }
  });

  it('안내는 한 번만 적고, 늦게 온 품목 스크립트도 부른다', async () => {
    const log = await inline(async ({ log: seen, show }) => {
      Object.assign(window, { fomsProductItem: { init: (root: Element) => { seen.push(['품목 시작', root.id]); } } });
      await show(page());
      await show('<div id="erp-order-config" data-order-id="31" data-foms-inline-enabled="true"></div><div id="erp-form"><p id="foms-inline-onboarding"></p></div>');
      expect(document.querySelectorAll('#foms-inline-onboarding')).toHaveLength(1);
      Object.assign(window, { fomsProductItem: {} });
      await show(page());
    });
    expect(said(log, '품목 시작')).toEqual(['erp-order', undefined]);
    expect(document.querySelectorAll('#erp-form > #foms-inline-onboarding')).toHaveLength(1);
  });

  it('저장이 끝나기 전에 다른 주문으로 옮겨도 늦은 답과 실행 취소는 처음 주문의 것이다', async () => {
    const log = await inline(async ({ answers, show, wait }) => {
      answers.push({ wait: 1000 });
      press(PHONE_SAVE);
      await show(page({ order: '32' }));
      await wait(1000);
      press(PHONE_SAVE);
      await wait(0);
      await show(page({ order: '33' }));
      press(UNDO);
      await wait(0);
    });
    expect(patches(log)).toEqual([
      ['31', '처음', 'parties.customer.phone', '처음 번호'], ['32', '처음', 'parties.customer.phone', '처음 번호'], ['32', '저장2', 'parties.customer.phone', '처음 번호'],
    ]);
  });

  it('칸을 떠나자마자 옮겼다가 돌아와 같은 칸을 고쳐도 둘 다 보낸다', async () => {
    const log = await inline(async ({ show, write, leave, wait }) => {
      write(COLOR, '흰색');
      leave(COLOR);
      await show(page({ order: '32' }));
      await show(page());
      write(COLOR, '회색');
      leave(COLOR);
      await wait(400);
    });
    expect(patches(log)).toEqual([['31', '처음', 'items.1.color', '흰색'], ['31', '처음', 'items.1.color', '회색']]);
  });
});
