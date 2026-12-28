/** 휴지통과 휴대폰 주문 삭제. 옛 스크립트와 새 모듈을 같은 화면에서 눌러 보고 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldReason from '../../../static/js/orders/order-delete-reason.js?raw';
import oldMobile from '../../../static/js/foms/mobile-detail-delete.js?raw';
import oldTrash from '../../../templates/orders/trash.html?raw';
import { nextTurn } from '../support/turn';
import { json, page, cut } from '../support/server';

type Which = 'old' | 'new';

const listeners: Array<[string, EventListenerOrEventListenerObject]> = [];
let trace: unknown[] = [];

beforeEach(() => {
  trace = [];
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame', 'performance', 'Date'] });
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject) => {
    listeners.push([type, listener]);
    add(type, listener);
  });
});

function clean(): void {
  listeners.splice(0).forEach(([type, listener]) => document.removeEventListener(type, listener));
  document.body.innerHTML = '';
  document.body.className = '';
  window.sessionStorage.clear();
  delete (window as { FomsChangeReason?: unknown }).FomsChangeReason;
  delete (window as { fomsHub?: unknown }).fomsHub;
}

afterEach(() => {
  clean();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const run = (code: string): void => { new Function(code)(); };
const settle = async (): Promise<void> => { for (let i = 0; i < 5; i += 1) await nextTurn(); };
const q = <T extends Element = HTMLElement>(sel: string): T => {
  const found = document.querySelector<T>(sel);
  if (!found) throw new Error(`없는 요소: ${sel}`);
  return found;
};
const note = (label: string): void => {
  trace.push([label, document.body.innerHTML, document.body.className, window.sessionStorage.getItem('foms:mdel:undo')]);
};

/** 같은 일을 옛것과 새것에 차례로 시키고 남은 자취를 돌려준다. */
async function both(act: (which: Which) => Promise<void>): Promise<unknown[][]> {
  const out: unknown[][] = [];
  for (const which of ['old', 'new'] as const) {
    clean();
    trace = [];
    vi.setSystemTime(1_000_000);
    vi.resetModules();
    await act(which);
    out.push(trace);
  }
  return out;
}

const SHEETS = `
<button data-foms-more-open aria-expanded="false">⋯</button>
<div id="foms-mobile-delete-root" data-order-id="7" data-mutation-version="3" data-guard-level="LEVEL"
  data-guard-label="도면이 나갔어요" data-target-name="홍길동" data-target-meta="#7" data-return-to="/back"></div>
<template id="foms-mdel-menu-tpl"><div data-mdel-close>바탕</div><button data-mdel-open-confirm>주문 삭제</button><button data-mdel-blocked hidden>못 지움</button></template>
<template id="foms-mdel-confirm-tpl"><div data-mdel-close>바탕</div><p data-mdel-target-name></p><p data-mdel-target-meta></p>
<div data-mdel-warn hidden><span data-mdel-warn-text></span></div><b data-mdel-reason-label>삭제 이유</b>
<button data-mdel-reason="duplicate" aria-checked="false">중복</button><button data-mdel-reason="other" aria-checked="false">기타</button>
<input data-mdel-note hidden><button data-mdel-hold disabled><span data-mdel-fill></span><span data-mdel-hold-label>이유를 먼저 선택하세요</span></button></template>`;

interface Call { url: string; init?: RequestInit }
let calls: Call[] = [];

function serve(answer: () => Response): void {
  calls = [];
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    return answer();
  });
}

async function startMobile(which: Which, level = 'warn'): Promise<void> {
  document.body.innerHTML = SHEETS.replace('LEVEL', level);
  if (which === 'old') run(oldMobile);
  else (await import('../../../frontend/order_trash/page/mobile-delete')).startMobileDelete();
}

function openConfirm(): void {
  q('[data-foms-more-open]').click();
  note('menu');
  q('[data-mdel-open-confirm]').click();
  note('confirm');
}

const pointer = (type: string): void => { q('[data-mdel-hold]').dispatchEvent(new PointerEvent(type, { pointerId: 1, cancelable: true })); };

async function holdFully(): Promise<void> {
  pointer('pointerdown');
  await vi.advanceTimersByTimeAsync(1600);
  await settle();
}

function watchWindow(): void {
  vi.spyOn(window.location, 'assign').mockImplementation((to) => { trace.push(['assign', String(to)]); });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { trace.push(['reload']); });
  vi.spyOn(console, 'warn').mockImplementation((...args) => { trace.push(['warn', ...args]); });
}

const ANSWERS: Array<[string, () => Response]> = [
  ['지움', json({ success: true, data: { order_id: 7, customer_name: '홍길동', undo_seconds: 4 } })],
  ['지웠는데 내용이 없음', json({ success: true })],
  ['까닭을 주며 거절', json({ success: false, error: '권한이 없습니다.' }, 400)],
  ['message 만 줌', json({ success: false, message: '잠겨 있어요.' }, 400)],
  ['아무 말 없이 거절', json({ success: false }, 400)],
  ['그새 바뀜', json({ success: false, code: 'REVISION_CONFLICT', error: 'x' }, 409)],
  ['403', json({ success: false, error: '안 돼요' }, 403)],
  ['JSON 이 아님', page(500)],
  ['끊김', cut],
];

describe('휴대폰 삭제', () => {
  it.each(ANSWERS)('길게 눌러 지운 답이 %s 일 때 옛것과 같다', async (_name, answer) => {
    const [before, after] = await both(async (which) => {
      watchWindow();
      serve(answer);
      await startMobile(which);
      openConfirm();
      q('[data-mdel-reason="duplicate"]').click();
      note('picked');
      await holdFully();
      trace.push(['calls', ...calls]);
      note('done');
      await vi.advanceTimersByTimeAsync(4000);
      note('later');
    });
    expect(after).toEqual(before);
    expect(calls).toHaveLength(1);
  });

  it.each(['warn', 'free', 'blocked', ''])('막는 정도가 "%s" 인 화면을 옛것과 같게 띄운다', async (level) => {
    const [before, after] = await both(async (which) => {
      await startMobile(which, level);
      q('[data-foms-more-open]').click();
      note('menu');
      if (level !== 'blocked') { q('[data-mdel-open-confirm]').click(); note('confirm'); }
      q('[data-mdel-close]').click();
      note('closed');
    });
    expect(after).toEqual(before);
  });

  it('거절당한 뒤에 다시 길게 누르면 한 번 더 보낸다', async () => {
    const [before, after] = await both(async (which) => {
      watchWindow();
      serve(json({ success: false, error: '잠겨 있어요.' }, 400));
      await startMobile(which);
      // 창 바깥에 같은 표시가 있어도 창 안의 것을 고친다.
      document.body.insertAdjacentHTML('afterbegin', '<p data-mdel-target-name>바깥</p>');
      openConfirm();
      q('.foms-mdel-layer [data-mdel-reason="duplicate"]').click();
      await holdFully();
      await holdFully();
      trace.push(['calls', calls.length]);
      note('두 번');
    });
    expect(after).toEqual(before);
    expect(calls).toHaveLength(2);
  });

  it('기타 이유는 적어야 눌리고 적은 글이 함께 간다', async () => {
    const [before, after] = await both(async (which) => {
      watchWindow();
      serve(json({ success: true }));
      await startMobile(which);
      q('#foms-mobile-delete-root').removeAttribute('data-mutation-version');
      openConfirm();
      q('[data-mdel-reason="other"]').click();
      note('other');
      trace.push(['focus', document.activeElement?.getAttribute('data-mdel-note')]);
      const input = q<HTMLInputElement>('[data-mdel-note]');
      input.value = '  두 번 넣음 ';
      input.dispatchEvent(new Event('input'));
      note('typed');
      q('[data-mdel-reason="duplicate"]').click();
      note('dup');
      q('[data-mdel-reason="other"]').click();
      await holdFully();
      trace.push(['calls', ...calls]);
    });
    expect(after).toEqual(before);
    expect(String(calls[0]!.init?.body)).toContain('두 번 넣음');
  });

  it.each(['pointerup', 'pointercancel', 'pointerleave'])('다 차기 전에 %s 하면 보내지 않는다', async (end) => {
    const [before, after] = await both(async (which) => {
      serve(json({ success: true }));
      watchWindow();
      await startMobile(which);
      openConfirm();
      pointer('pointerdown');
      note('막힌 채 누름');
      q('[data-mdel-reason="duplicate"]').click();
      const menu = new MouseEvent('contextmenu', { cancelable: true });
      q('[data-mdel-hold]').dispatchEvent(menu);
      trace.push(['menu', menu.defaultPrevented]);
      pointer('pointerdown');
      await vi.advanceTimersByTimeAsync(700);
      note('반쯤');
      pointer(end);
      await vi.advanceTimersByTimeAsync(2000);
      note('뗀 뒤');
      trace.push(['calls', calls.length]);
    });
    expect(after).toEqual(before);
    expect(calls).toHaveLength(0);
  });

  it('보내는 동안 다시 눌러도 한 번만 보내고 진동은 한 번이다', async () => {
    const [before, after] = await both(async (which) => {
      const vibrate = vi.fn();
      Object.defineProperty(navigator, 'vibrate', { value: vibrate, configurable: true });
      calls = [];
      vi.stubGlobal('fetch', (url: string) => { calls.push({ url }); return new Promise(() => undefined); });
      await startMobile(which);
      openConfirm();
      q('[data-mdel-reason="duplicate"]').click();
      await holdFully();
      await holdFully();
      pointer('pointerup');
      note('보내는 중');
      trace.push(['vibrate', ...vibrate.mock.calls], ['calls', calls.length]);
    });
    expect(after).toEqual(before);
    expect(calls).toHaveLength(1);
  });

  const UNDO = { order_id: 7, customer_name: '홍길동', undo_seconds: 5, until: 1_004_000 };
  const RESTORE: Array<[string, () => Response]> = [
    ['되돌림', json({ success: true })],
    ['까닭을 주며 거절', json({ success: false, error: '이미 지워졌어요.' }, 400)],
    ['message 로 거절', json({ success: false, message: '안 돼요' }, 400)],
    ['말없이 거절', json({ success: false }, 400)],
    ['끊김', cut],
  ];

  it.each(RESTORE)('되돌리기 답이 %s 일 때 옛것과 같다', async (_name, answer) => {
    const [before, after] = await both(async (which) => {
      watchWindow();
      serve(answer);
      window.sessionStorage.setItem('foms:mdel:undo', JSON.stringify(UNDO));
      await startMobile(which);
      await vi.advanceTimersByTimeAsync(20);
      note('띠');
      q('.foms-mdel-toast__action').click();
      await settle();
      trace.push(['calls', ...calls]);
      note('누른 뒤');
      await vi.advanceTimersByTimeAsync(10000);
      note('나중');
    });
    expect(after).toEqual(before);
    expect(calls).toHaveLength(1);
  });

  it.each([
    ['남은 시간이 거의 없으면', JSON.stringify({ ...UNDO, until: 1_000_300 })],
    ['주문 번호가 없으면', JSON.stringify({ until: 1_004_000 })],
    ['값이 깨졌으면', '{'],
    ['이름과 시간이 없으면', JSON.stringify({ order_id: 7, until: 1_009_000 })],
    ['남은 시간이 조금이면', JSON.stringify({ ...UNDO, until: 1_000_301 })],
  ])('되돌리기 값이 %s 옛것과 같다', async (_name, stored) => {
    const [before, after] = await both(async (which) => {
      window.sessionStorage.setItem('foms:mdel:undo', stored);
      await startMobile(which);
      note('처음');
      for (const step of [100, 250, 4500, 250, 300]) {
        await vi.advanceTimersByTimeAsync(step);
        note(`+${step}`);
      }
    });
    expect(after).toEqual(before);
  });

  it('두 번 켜도 창은 하나만 뜨고, 화면이 바뀐 뒤 다시 켜면 새 단추가 눌린다', async () => {
    const { startMobileDelete } = await import('../../../frontend/order_trash/page/mobile-delete');
    document.body.innerHTML = SHEETS.replace('LEVEL', 'warn');
    startMobileDelete();
    startMobileDelete();
    q('[data-foms-more-open]').click();
    expect(document.querySelectorAll('.foms-mdel-layer')).toHaveLength(1);
    document.body.innerHTML = SHEETS.replace('LEVEL', 'warn');
    startMobileDelete();
    q('[data-foms-more-open]').click();
    expect(document.querySelectorAll('.foms-mdel-layer')).toHaveLength(1);
  });
});

describe('주문을 지우는 까닭', () => {
  const FORM = `<form id="f"></form><button type="submit" form="f" data-foms-delete-reason="7"><i>삭제</i></button><button id="x">딴 단추</button>`;

  it.each([
    ['고르면', { code: 'dup', note: '두 번' }],
    ['메모 없이 고르면', { code: 'dup' }],
    ['닫으면', null],
    ['코드가 비면', { code: '' }],
  ])('까닭을 %s 옛것과 같다', async (_name, picked) => {
    const [before, after] = await both(async (which) => {
      document.body.innerHTML = FORM;
      q<HTMLFormElement>('form').addEventListener('submit', (e) => { e.preventDefault(); trace.push(['submit']); });
      (window as { FomsChangeReason?: unknown }).FomsChangeReason = {
        prompt: (options: unknown) => { trace.push(['prompt', options]); return Promise.resolve(picked); },
      };
      if (which === 'old') run(oldReason);
      else {
        const { startDeleteReason } = await import('../../../frontend/order_trash/page/delete-reason');
        startDeleteReason();
        startDeleteReason();
      }
      const press = (sel: string): void => {
        const event = new MouseEvent('click', { bubbles: true, cancelable: true });
        q(sel).dispatchEvent(event);
        trace.push([sel, event.defaultPrevented]);
      };
      press('#x');
      press('[data-foms-delete-reason] i');
      await settle();
      note('고른 뒤');
      trace.push([...new FormData(q<HTMLFormElement>('form')).entries()]);
      press('[data-foms-delete-reason]');
      await settle();
      note('또 누름');
    });
    expect(after).toEqual(before);
  });

  it.each(['창이 없으면', '폼이 없으면'])('%s 막지 않는다', async (when) => {
    const [before, after] = await both(async (which) => {
      document.body.innerHTML = when === '폼이 없으면' ? '<button data-foms-delete-reason="7" type="button">삭제</button>' : FORM;
      if (when === '폼이 없으면') (window as { FomsChangeReason?: unknown }).FomsChangeReason = { prompt: () => Promise.resolve(null) };
      if (which === 'old') run(oldReason);
      else (await import('../../../frontend/order_trash/page/delete-reason')).startDeleteReason();
      const event = new MouseEvent('click', { bubbles: true, cancelable: true });
      q('[data-foms-delete-reason]').addEventListener('click', () => undefined);
      document.querySelector('form')?.addEventListener('submit', (e) => e.preventDefault());
      let prevented = true;
      document.body.addEventListener('click', (e) => { queueMicrotask(() => undefined); prevented = e.defaultPrevented; }, { once: true });
      document.addEventListener('click', (e) => { prevented = e.defaultPrevented; });
      q('[data-foms-delete-reason]').dispatchEvent(event);
      trace.push(['prevented', prevented]);
    });
    expect(after).toEqual(before);
  });
});

const TRASH = `<div class="otrash-page"><input type="checkbox" id="select-all-trash">
<input type="checkbox" class="trash-order-checkbox"><input type="checkbox" class="trash-order-checkbox"><input type="checkbox" disabled>
<table><tr><td class="options-cell"><div class="options-summary">요약<button type="button" class="toggle-options">+</button></div>
<div class="options-full">전체<button type="button" class="toggle-options">-</button></div></td>
<td class="options-cell">짧은 옵션</td></tr></table>
<form><button type="button" data-ask-first="선택한 주문을 복원하시겠습니까?">선택 복원</button></form></div>`;

const startTrash = async (): Promise<(root: HTMLElement) => void> => (await import('../../../frontend/order_trash/page/trash-page')).startTrashPage;

function pressList(): void {
  note('처음');
  for (const sel of ['#select-all-trash', '#select-all-trash', '.options-summary', '.options-full', '.options-summary', '.options-summary']) {
    q(sel).click();
    note(sel);
    trace.push([...document.querySelectorAll<HTMLInputElement>('.trash-order-checkbox')].map((box) => box.checked));
  }
}

describe('휴지통 목록', () => {
  it('처음부터 연 화면에서 전체 고르기와 옵션 펼치기가 옛것과 같다', async () => {
    const script = oldTrash.replace(/\r\n/g, '\n').split('<script>\n')[1]!.split('</script>')[0]!;
    const [before, after] = await both(async (which) => {
      document.body.innerHTML = TRASH;
      if (which === 'old') {
        q<HTMLButtonElement>('[data-ask-first]').type = 'submit'; // 옛 단추는 처음부터 보내는 단추다
        run(script);
        document.dispatchEvent(new Event('DOMContentLoaded'));
      } else {
        document.body.insertAdjacentHTML('beforeend', '<template data-otrash-full-load></template>');
        (await startTrash())(q('.otrash-page'));
        expect(document.querySelector('[data-otrash-full-load]')).toBeNull();
      }
      pressList();
    });
    expect(after).toEqual(before);
  });

  it('메뉴로 들어온 화면에서는 전처럼 목록을 묶지 않는다', async () => {
    document.body.innerHTML = TRASH;
    (await startTrash())(q('.otrash-page'));
    q('#select-all-trash').click();
    q('.options-summary').click();
    expect(q<HTMLInputElement>('.trash-order-checkbox').checked).toBe(false);
    expect(q('.options-full').style.display).toBe('');
  });

  it.each([[true, false], [false, true]])('복원을 물어 %s 라고 하면 막힘이 %s 이다', async (yes, prevented) => {
    const ask = vi.fn(() => yes);
    vi.stubGlobal('confirm', ask);
    const start = await startTrash();
    for (let screen = 0; screen < 2; screen += 1) {
      document.body.innerHTML = TRASH;
      start(q('.otrash-page'));
      start(q('.otrash-page'));
      const event = new MouseEvent('click', { bubbles: true, cancelable: true });
      q('form').addEventListener('submit', (e) => e.preventDefault());
      let seen: boolean | undefined;
      document.body.addEventListener('click', (e) => { seen = e.defaultPrevented; }, { once: true });
      q('[data-ask-first]').dispatchEvent(event);
      expect(seen).toBe(prevented);
    }
    expect(ask.mock.calls).toEqual([['선택한 주문을 복원하시겠습니까?'], ['선택한 주문을 복원하시겠습니까?']]);
  });

  it('두 번 켜고 처음부터 연 화면에서도 요약을 누르면 펼쳐진다', async () => {
    document.body.innerHTML = `${TRASH}<template data-otrash-full-load></template>`;
    const start = await startTrash();
    start(q('.otrash-page'));
    start(q('.otrash-page'));
    q('.options-summary').click();
    expect(q('.options-full').style.display).toBe('block');
  });
});
