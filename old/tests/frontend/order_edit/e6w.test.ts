/** 날짜 여러 개 · 이름 뱃지 · 할인 줄 · 발송 기록이 옛 스크립트와 똑같이 움직이는지 본다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldDate from '../../../static/js/orders/erp-date-multi.js?raw';
import oldDiscount from '../../../static/js/orders/erp-discount-items.js?raw';
import oldChips from '../../../static/js/orders/erp-name-chips.js?raw';
import oldTrace from '../../../static/js/orders/erp-send-trace.js?raw';
import { nextTurn } from '../support/turn';

type Side = 'old' | 'new';
/** 옛 스크립트를 다시 싣거나 새 시작 함수를 다시 부른다. */
type Start = () => Promise<void>;

const GLOBALS = [
  'ErpDateMulti', 'FomsNameChips', 'erpGetDiscountItems', 'erpSetDiscountItems', 'erpSendTraceRender',
  'erpSendTraceModel', 'erpSendTraceShortWhen', '__FOMS_SEND_TRACE_BOUND', '__erpLastStructuredData',
  'flatpickr', 'fomsUiZoom', 'erpCoerceAmount', 'erpFormatDepositDisplay', 'erpCalculateRemaining',
  'erpAlimtalkReasonLabel',
];

let heard: [string, EventListenerOrEventListenerObject][] = [];
let log: unknown[] = [];

function clean(): void {
  heard.forEach(([name, fn]) => document.removeEventListener(name, fn));
  heard = [];
  log = [];
  GLOBALS.forEach((name) => Reflect.deleteProperty(window, name));
  document.body.innerHTML = '';
}

beforeEach(() => {
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, fn: EventListenerOrEventListenerObject, how?: boolean | AddEventListenerOptions) => {
    heard.push([name, fn]);
    add(name, fn, how);
  });
});

afterEach(() => {
  clean();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

function starter(side: Side, old: string, fresh: () => Promise<() => void>): Start {
  let start: (() => void) | undefined;
  return async () => {
    if (side === 'old') {
      new Function(old.replace(/\r\n/g, '\n'))();
      return;
    }
    if (!start) {
      vi.resetModules();
      start = await fresh();
    }
    start();
  };
}

/** 같은 장면을 옛것과 새것에 돌려 적힌 것이 같은지 보고, 그것을 돌려준다. */
async function both(old: string, fresh: () => Promise<() => void>, scene: (start: Start) => Promise<void>): Promise<string> {
  const seen: string[] = [];
  for (const side of ['old', 'new'] as const) {
    clean();
    await scene(starter(side, old, fresh));
    seen.push(JSON.stringify(log, null, 1));
  }
  expect(seen[1]).toBe(seen[0]);
  return seen[0] ?? '';
}

const el = <T extends HTMLElement = HTMLInputElement>(query: string) => document.querySelector<T>(query) as T;
const page = window as unknown as Window & Record<string, never>;
const call = (name: string, ...given: unknown[]): unknown => (Reflect.get(page, name) as (...a: unknown[]) => unknown)(...given);
const note = (...words: unknown[]) => { log.push(words); };
const press = (target: Element, key: string, more: KeyboardEventInit = {}) => {
  const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...more });
  target.dispatchEvent(event);
  return event.defaultPrevented;
};

/* ---------- 날짜 여러 개 ---------- */

const freshDate = async () => (await import('../../../frontend/order_edit/fields/date-multi')).startDateMulti;

type Fn = (...given: unknown[]) => void;
type Fake = Record<string, unknown> & {
  calendarContainer: HTMLElement; input: HTMLInputElement; isOpen: boolean;
  latestSelectedDateObj?: Date; open(): void; close(): void;
};

const run = (hooks: unknown, fp: Fake) => ([] as unknown[]).concat(hooks || []).forEach((h) => (h as Fn)([], '', fp));
const NAMES: Record<string, string> = { onReady: '준비', onOpen: '열림', onClose: '닫힘', onChange: '바뀜' };

function fakeFlatpickr(): void {
  Reflect.set(window, 'flatpickr', (input: HTMLInputElement, options: Record<string, unknown>) => {
    const cal = document.createElement('div');
    cal.innerHTML = [1, 2, 3].map((d) => `<span class="flatpickr-day${d === 2 ? ' today' : ''}" tabindex="-1">${d}</span>`).join('');
    cal.querySelectorAll('span').forEach((day, i) => Reflect.set(day, 'dateObj', new Date(2026, 2, i + 1)));
    document.body.appendChild(cal);
    const ignored = options.ignoredFocusElements as HTMLElement[] | undefined;
    note('달력', input.id, Object.keys(options).sort(), options.mode, options.dateFormat, options.locale,
      options.allowInput, ignored?.map((e) => e.className), typeof options.position);
    if (options.position) (options.position as Fn)();
    const fp: Fake = {
      calendarContainer: cal, input, isOpen: false,
      currentYearElement: document.createElement('input'),
      open() { fp.isOpen = true; note('엶'); run(options.onOpen, fp); },
      close() { fp.isOpen = false; note('닫음'); run(options.onClose, fp); },
      clear: (a: unknown, b: unknown) => note('지움', a, b),
      options,
    } as unknown as Fake;
    Reflect.set(input, '_flatpickr', fp);
    run(options.onReady, fp);
    return fp;
  });
}

const attach = (id: string, extra?: unknown): Fake | undefined =>
  (Reflect.get(window, 'ErpDateMulti') as { attach(i: unknown, e?: unknown): Fake | undefined }).attach(id ? el('#' + id) : null, extra);

const PHONE = `<div class="erp-order-mobile-form"><div><label for="d">방문일</label><div>
  <input id="d" class="foms-input other" placeholder="날짜 고르기" value="2026-03-01, 2026-03-05"></div></div></div>
  <div class="erp-order-mobile-form"><div><label>항목 날짜</label><input id="e" class="x"></div></div>
  <div class="erp-order-mobile-form"><input id="f"></div><button id="other">다른 칸</button>`;

const active = () => {
  const now = document.activeElement as HTMLElement | null;
  return now ? [now.tagName, now.id, now.className, now.textContent?.slice(0, 40)] : null;
};
const viewOf = (id: string) => Reflect.get(el('#' + id), '_erpDateView') as HTMLElement;
const shot = (what: string) => note(what, document.body.innerHTML, active());

function rect(target: Element, box: { height: number; bottom: number }): void {
  target.getBoundingClientRect = () => box as DOMRect;
}

describe('날짜 여러 개', () => {
  it('PC 칸에 달력을 붙이는 방식이 같다', async () => {
    const seen = await both(oldDate, freshDate, async (start) => {
      document.body.innerHTML = '<div><label for="d">방문일</label><input id="d" class="foms-input"></div>';
      await start();
      note('없는 칸', attach(''), '달력 없음', attach('d'));
      fakeFlatpickr();
      const fp = attach('d', { onReady: () => note('밖의 준비'), extraKey: 1 })!;
      note('또 붙임', attach('d') === fp);
      fp.calendarContainer.querySelector<HTMLElement>('.erp-fp-done-btn')!.click();
      run(Reflect.get(fp, 'options') && (Reflect.get(fp, 'options') as Record<string, unknown>).onReady, fp);
      shot('PC');
    });
    expect(seen).toContain('erp-fp-done-btn');
    expect(seen).not.toContain('erp-fp-sheet');
  });

  it('폰 보기 칸이 값을 따라가고 눌러서 여는 방식이 같다', async () => {
    const seen = await both(oldDate, freshDate, async (start) => {
      document.body.innerHTML = PHONE;
      await start();
      fakeFlatpickr();
      const hooks = Object.fromEntries(Object.entries(NAMES).map(([k, v]) => [k, () => note('밖', v)]));
      const fp = attach('d', hooks)!;
      attach('e');
      attach('f');
      shot('붙인 뒤');
      el('#d').value = '2026-04-01';
      note('값', el('#d').value);
      el('#e').value = '2026-04-01, 2026-04-02, 2026-04-03';
      el('#f').value = '  ';
      shot('값을 쓴 뒤');
      const view = viewOf('d');
      view.click();
      fp.close();
      for (const key of ['Enter', ' ', 'a', 'Escape', 'ArrowDown', 'ArrowUp']) {
        note(key, press(view, key), fp.isOpen);
        shot(key);
      }
      fp.close();
      note('닫힌 채', press(view, 'Escape'), press(view, 'ArrowDown'));
      el<HTMLElement>('label[for="d"]').click();
      shot('이름 누름');
      el<HTMLElement>('label:not([for])').click();
      note('달력 없는 칸');
      Reflect.deleteProperty(el('#f'), '_flatpickr');
      viewOf('f').click();
      press(viewOf('f'), 'Escape');
      fp.open();
      el<HTMLElement>('#other').focus();
      fp.close();
      shot('다른 칸으로 옮겨 닫음');
    });
    expect(seen).toContain('erp-fp-date');
    expect(seen).toContain('erp-fp-label-2');
  });

  it('달력이 올라올 때 칸을 판 위로 올리는 방식이 같다', async () => {
    const seen = await both(oldDate, freshDate, async (start) => {
      document.body.innerHTML = PHONE;
      await start();
      fakeFlatpickr();
      const fp = attach('d', {})!;
      const view = viewOf('d');
      view.scrollIntoView = (how?: unknown) => note('올림', how, view.style.getPropertyValue('--erp-fp-sheet-h'));
      el('#d').addEventListener('focus', () => note('focus'));
      el('#d').addEventListener('focusin', (e) => note('focusin', e.bubbles));
      const high = window.innerHeight;
      // 가림, 안 가림, 판이 화면을 거의 덮음, 경계값.
      const cases = [
        [300, high - 100], [300, high - 312], [300, high - 311], [high - 40, high - 10], [high - 52, high - 10],
      ] as const;
      for (const [sheet, bottom] of cases) {
        rect(fp.calendarContainer, { height: sheet, bottom: high });
        rect(view, { height: 40, bottom });
        view.style.removeProperty('--erp-fp-sheet-h');
        fp.open();
        note('열린 칸', view.getAttribute('aria-expanded'));
        fp.close();
      }
      rect(fp.calendarContainer, { height: 301, bottom: high });
      rect(view, { height: 40, bottom: high });
      for (const zoom of [2, 0]) {
        Reflect.set(window, 'fomsUiZoom', () => zoom);
        fp.open();
        fp.close();
      }
      const options = Reflect.get(fp, 'options') as Record<string, unknown>;
      run(options.onChange, fp);
      shot('닫힌 채 바뀜');
    });
    expect(seen).toContain('올림');
    expect(seen).toContain('151px');
  });

  it('자판으로 고른 날짜 칸에 포커스를 되돌리고 지우기 단추가 같다', async () => {
    const seen = await both(oldDate, freshDate, async (start) => {
      document.body.innerHTML = PHONE;
      await start();
      fakeFlatpickr();
      const fp = attach('d', {})!;
      const options = Reflect.get(fp, 'options') as Record<string, unknown>;
      const cal = fp.calendarContainer;
      fp.open();
      const change = (what: string) => {
        (document.activeElement as HTMLElement | null)?.blur();
        run(options.onChange, fp);
        note(what, active());
      };
      change('손가락');
      press(cal, 'x');
      fp.latestSelectedDateObj = new Date(2026, 2, 3);
      change('자판');
      fp.latestSelectedDateObj = new Date(2026, 5, 3);
      change('없는 날');
      delete fp.latestSelectedDateObj;
      change('고른 날 없음');
      cal.querySelector('span')!.classList.add('selected');
      change('고른 표시');
      run(options.onChange, fp);
      note('안에 있으면 그대로', active());
      cal.dispatchEvent(new Event('pointerdown'));
      change('누름');
      note('해 칸', (Reflect.get(fp, 'currentYearElement') as HTMLInputElement).readOnly);
      cal.querySelector<HTMLElement>('.erp-fp-clear-btn')!.click();
      cal.querySelector<HTMLElement>('.erp-fp-done-btn')!.click();
      shot('끝');
    });
    expect(seen).toContain('지움');
    expect(seen).toContain('flatpickr-day selected');
  });

  it('화면을 갈아 끼워도 번호가 이어지고 같다', async () => {
    const seen = await both(oldDate, freshDate, async (start) => {
      fakeFlatpickr();
      for (let i = 0; i < 2; i += 1) {
        document.body.innerHTML = PHONE;
        await start();
        attach('d');
        shot('화면 ' + i);
      }
    });
    expect(seen).toContain('erp-fp-value-2');
  });
});

/* ---------- 이름 뱃지 ---------- */

const freshChips = async () => (await import('../../../frontend/order_edit/fields/name-chips')).startNameChips;

const CHIPS = `<label for="a">담당</label>
<textarea id="a" data-name-chips data-name-chips-primary data-name-chips-sep="newline" lang="en" placeholder="이름" list="who"
  class="erp-autosize-textarea erp-flex-textarea d-none keep">홍길동, 김철수(2, 3), 홍길동,
, 이영희</textarea>
<input id="b" data-name-chips data-name-chips-sep="newline" value="홍길동">
<textarea data-name-chips disabled>이영희</textarea><input data-name-chips readonly value="김철수">
<datalist id="who"><option value="박목록"></option></datalist>`;

type Api = {
  enhance(e: unknown): { names(): string[] } | null | undefined;
  enhanceAll(root?: unknown): void;
  splitNames(v: unknown): string[];
};
const chipsApi = () => Reflect.get(window, 'FomsNameChips') as Api;

const boxes = () => [...document.querySelectorAll<HTMLElement>('.foms-name-chips')];
function chipShot(what: string): void {
  const fields = [...document.querySelectorAll<HTMLInputElement>('[data-name-chips]')].map((e) => [e.value, e.tabIndex]);
  const entries = boxes().map((box) => {
    const entry = box.querySelector('input')!;
    return [entry.value, entry.disabled, entry.readOnly, entry.placeholder, entry.autocomplete];
  });
  note(what, document.body.innerHTML, fields, entries, document.activeElement?.id);
}

const type = (entry: HTMLInputElement, text: string, inputType?: string) => {
  entry.value = text;
  const event = new Event('input', { bubbles: true });
  if (inputType !== undefined) Reflect.set(event, 'inputType', inputType);
  entry.dispatchEvent(event);
};

describe('이름 뱃지', () => {
  it('나누기 · 그리기 · 적기 · 빼기가 같다', async () => {
    const seen = await both(oldChips, freshChips, async (start) => {
      document.body.innerHTML = CHIPS;
      await start();
      const api = chipsApi();
      note(api.splitNames(null), api.splitNames(['홍길동 ', null, '', '홍길동']), api.splitNames('가(1,2),나\n다'), api.splitNames(5));
      chipShot('처음');
      const source = el<HTMLTextAreaElement>('#a');
      source.addEventListener('input', () => note('원래 칸 input', source.value));
      source.addEventListener('change', () => note('원래 칸 change'));
      const entry = el('#a-entry');
      const add = (text: string, key: string, more: KeyboardEventInit = {}) => {
        entry.value = text;
        note(key, text, press(entry, key, more));
      };
      add('박새로', 'Enter');
      add('최하나(1', ',');
      add('정둘', ',');
      add('', 'Backspace');
      add('한', 'Backspace');
      add('조립', 'Enter', { isComposing: true });
      add('', 'Enter');
      add('', 'Tab');
      chipShot('자판');
      type(entry, '가, 나', 'insertText');
      type(entry, '박목', 'insertText');
      type(entry, '박목록', 'insertText');
      type(entry, '박목록');
      type(entry, '아닌 이름');
      type(entry, '고른 이름', 'insertReplacementText');
      chipShot('치기');
      entry.value = '흐림';
      entry.dispatchEvent(new Event('blur'));
      el<HTMLElement>('.foms-name-chips__remove').click();
      chipShot('빼기');
      boxes()[0]!.querySelector<HTMLElement>('.foms-name-chips__text')!.click();
      el<HTMLElement>('#other-none')?.click();
      entry.blur();
      boxes()[0]!.querySelector<HTMLElement>('.foms-name-chips__text')!.click();
      chipShot('글자 누름');
      boxes()[0]!.click();
      chipShot('상자 누름');
      entry.blur();
      boxes()[0]!.querySelector<HTMLElement>('.foms-name-chips__list')!.click();
      note('목록 누름', document.activeElement?.id);
      for (let i = 0; i < 12; i += 1) press(entry, 'Backspace');
      chipShot('다 뺌');
      press(entry, 'Backspace');
      type(el('#b-entry'), '목록 없음');
      source.value = '새 이름, 둘째, 새 이름';
      chipShot('밖에서 씀');
      source.value = '혼자';
      chipShot('대표는 둘부터');
      source.disabled = true;
      await nextTurn();
      await nextTurn();
      chipShot('잠금');
      source.disabled = false;
      source.readOnly = true;
      await nextTurn();
      await nextTurn();
      chipShot('읽기 전용');
      const kept = api.enhance(source);
      note(kept === api.enhance(source), kept?.names(), api.enhance(null) ?? null, api.enhance(document.createElement('div')));
    });
    expect(seen).toContain('대표 담당자');
    expect(seen).toContain('is-locked');
    expect(seen).toContain('김철수(2, 3)');
  });

  it('읽는 중이면 다 읽은 뒤에 붙이고, 화면을 갈아 끼우면 새 칸에 붙인다', async () => {
    const seen = await both(oldChips, freshChips, async (start) => {
      const state = vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
      document.body.innerHTML = CHIPS;
      await start();
      chipShot('읽는 중');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      chipShot('다 읽음');
      state.mockReturnValue('complete');
      document.body.innerHTML = '<div id="root"><input id="c" data-name-chips value="홍길동"></div>';
      await start();
      chipShot('갈아 끼움');
      el('#root').innerHTML = '<input id="c2" data-name-chips value="이영희">';
      chipsApi().enhanceAll(el('#root'));
      chipShot('뿌리');
      el('#root').insertAdjacentHTML('afterend', '<input id="out" data-name-chips value="김철수">');
      chipsApi().enhanceAll(el('#root'));
      chipShot('뿌리 밖은 그대로');
      el('#root').innerHTML = '<input id="c3" data-name-chips value="이영희">';
      chipsApi().enhanceAll();
      chipShot('뿌리 없이');
      state.mockRestore();
    });
    expect(seen).toContain('c3-entry');
  });
});

/* ---------- 할인 줄 ---------- */

const freshDiscount = async () => (await import('../../../frontend/order_edit/fields/discounts')).startDiscountItems;

const DISCOUNT = `<div id="erp-discount-list"></div><button id="erp-discount-add">더하기</button>
<input id="erp-discount-amount"><div id="erp-discount-sum"></div>`;

const rowsIn = (part: string) => [...document.querySelectorAll<HTMLInputElement>('.erp-discount-row__' + part)];
function money(what: string): void {
  const inputs = [...document.querySelectorAll('input')].map((i) => i.value);
  note(what, document.body.innerHTML, inputs, call('erpGetDiscountItems'), document.activeElement?.className,
    rowsIn('label').indexOf(document.activeElement as HTMLInputElement));
}

function typed(input: HTMLInputElement, value: string, trusted = true): void {
  input.value = value;
  const event = new Event('input', { bubbles: true });
  Object.defineProperty(event, 'isTrusted', { value: trusted });
  input.dispatchEvent(event);
}

describe('할인 줄', () => {
  it('채우고 더하고 지우는 것이 같다', async () => {
    const seen = await both(oldDiscount, freshDiscount, async (start) => {
      document.body.innerHTML = DISCOUNT;
      await start();
      call('erpSetDiscountItems', undefined, 0);
      money('없음');
      call('erpSetDiscountItems', null, '15,000원');
      money('옛 금액 한 줄');
      call('erpSetDiscountItems', [
        { label: '가', amount: '1000', expr: '1000' }, { amount: 2000, expr: 3 }, { label: '빈', amount: 0 }, null, 'x',
      ]);
      money('목록');
      el('#erp-discount-amount').addEventListener('input', () => note('저장 신호'));
      el<HTMLElement>('#erp-discount-add').click();
      money('더함');
      typed(rowsIn('label')[2]!, '  새 할인 ');
      typed(rowsIn('amount')[2]!, '300');
      money('이름과 금액');
      rowsIn('label')[0]!.value = '';
      typed(rowsIn('label')[0]!, '');
      money('빈 이름');
      el<HTMLElement>('.erp-discount-row__remove').click();
      money('지움');
      for (let i = 0; i < 25; i += 1) el<HTMLElement>('#erp-discount-add').click();
      note('줄 수', rowsIn('amount').length, el<HTMLElement>('#erp-discount-add').hidden);
      call('erpSetDiscountItems', [], 5000);
      money('빈 목록');
    });
    expect(seen).toContain('합계 −');
    expect(seen).toContain('15,000원');
  });

  it('금액 칸의 식과 뒤로 지우기가 같다', async () => {
    const seen = await both(oldDiscount, freshDiscount, async (start) => {
      document.body.innerHTML = DISCOUNT;
      await start();
      call('erpSetDiscountItems', [{ label: '가', amount: 1000 }]);
      const input = rowsIn('amount')[0]!;
      input.addEventListener('input', () => note('칸 input'));
      for (const text of ['50000-10000', '1+2+3', '100-500', '5원-', '12a3', '', '0', '-5', '7+']) {
        typed(input, text);
        note(text, input.value, input.selectionStart);
        money(text);
      }
      typed(input, '999', false);
      money('믿지 않는 입력');
      input.setSelectionRange = () => { throw new Error('focus'); };
      typed(input, '4000');
      money('커서 옮기기 실패');
      Reflect.deleteProperty(input, 'setSelectionRange');
      const back = (value: string, from: number, to = from) => {
        input.value = value;
        input.setSelectionRange(from, to);
        note('뒤로', value, from, press(input, 'Backspace'), input.value);
      };
      back('1,234원', 6);
      back('1,234원', 5);
      back('1,234원', 4);
      back('1,234원', 2);
      back('1,234원', 1, 6);
      back('1,234', 5);
      back('원', 1);
      note(press(input, 'Delete'));
      typed(input, '500+250');
      input.dispatchEvent(new Event('change'));
      money('칸을 벗어남');
      typed(input, '');
      input.dispatchEvent(new Event('change'));
      money('빈 칸을 벗어남');
    });
    expect(seen).toContain('40,000원');
    expect(seen).toContain('50,000-10,000');
  });

  it('다른 스크립트의 금액 함수를 쓰고, 읽는 중에는 다 읽은 뒤에 단추를 건다', async () => {
    const seen = await both(oldDiscount, freshDiscount, async (start) => {
      const state = vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
      document.body.innerHTML = DISCOUNT;
      Reflect.set(window, 'erpCoerceAmount', (v: unknown) => Number(v) * 2 || 0);
      Reflect.set(window, 'erpFormatDepositDisplay', (n: number) => `[${n}]`);
      Reflect.set(window, 'erpCalculateRemaining', () => note('잔금 다시'));
      await start();
      el<HTMLElement>('#erp-discount-add').click();
      money('아직');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      el<HTMLElement>('#erp-discount-add').click();
      money('건 뒤');
      call('erpSetDiscountItems', [{ amount: 3 }, { amount: 4 }]);
      money('금액 함수');
      document.body.innerHTML = '';
      call('erpSetDiscountItems', [{ amount: 3 }]);
      note('칸 없음', call('erpGetDiscountItems'));
      state.mockRestore();
    });
    expect(seen).toContain('[28]');
  });

  it('화면을 갈아 끼우면 앞 주문의 할인 줄이 남지 않는다', async () => {
    const seen = await both(oldDiscount, freshDiscount, async (start) => {
      document.body.innerHTML = DISCOUNT;
      await start();
      call('erpSetDiscountItems', [{ label: '앞 주문', amount: 9000 }]);
      document.body.innerHTML = DISCOUNT;
      await start();
      note('갈아 끼운 뒤', call('erpGetDiscountItems'));
      el<HTMLElement>('#erp-discount-add').click();
      money('더함');
    });
    expect(seen).not.toContain('앞 주문');
  });
});

/* ---------- 발송 기록 ---------- */

const freshTrace = async () => (await import('../../../frontend/order_edit/fields/send-trace')).startSendTrace;

const TRACE = '<div data-erp-send-trace></div><div data-erp-send-trace="fold"></div>';
const NOW = '2026-03-05T03:00:00Z';

const FULL = {
  alimtalk_measurement: { sent_at: '2026-03-05T01:05:00', channel: 'ata' },
  alimtalk_share: { kind: 'drawing', sent_at: '2026-03-04T09:30:00+09:00', channel: 'sms' },
  channeltalk_push: { pushed: true, sent_at: '2026-02-20T00:00:00Z', is_modified: 1 },
};

const DOCS: unknown[] = [
  null, 'x', {}, FULL,
  { alimtalk_measurement: { error: 'E1' }, alimtalk_share: { kind: 'estimate', error: 'E2', sent_at: NOW } },
  { alimtalk_measurement: { sent_at: NOW, channel: 'lms' }, alimtalk_share: { kind: 'zzz', sent_at: NOW, channel: 'ata' } },
  { alimtalk_measurement: {}, alimtalk_share: { kind: 'bundle' }, channeltalk_push: {} },
  { alimtalk_measurement: 'x', alimtalk_share: 'y', channeltalk_push: 'z' },
  { channeltalk_push: { sent_at: 'bad' }, estimate_push: { pushed: true } },
  { channeltalk_push: { pushed: true, stale_drawing_at: NOW }, alimtalk_share: { error: true } },
];

async function keys(): Promise<Record<string, unknown>> {
  // 이력 키 이름은 옛 스크립트의 것을 그대로 읽어 채운다.
  const names = [...oldTrace.matchAll(/key: '([a-z_]+)'/g)].map((m) => m[1]!);
  return Object.fromEntries(names.map((k, i) => [k, { pushed: true, sent_at: `2026-03-0${(i % 4) + 1}T00:00:00Z` }]));
}

const slots = (what: string) => note(what, document.body.innerHTML);
const toggle = () => el<HTMLElement>('[data-erp-send-trace-toggle]').click();

describe('발송 기록', () => {
  beforeEach(() => {
    vi.useFakeTimers({ now: new Date(NOW), toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  });

  it('칸 만들기와 시각 글이 같다', async () => {
    const all = await keys();
    const seen = await both(oldTrace, freshTrace, async (start) => {
      await start();
      for (const doc of [...DOCS, all, { ...FULL, ...all }]) note(call('erpSendTraceModel', doc, Date.parse(NOW)));
      for (const at of [0, Date.parse(NOW), Date.parse('2026-03-03T15:00:00Z'), Date.parse('2026-03-03T14:59:00Z'), Date.parse('2026-03-04T15:00:00Z')]) {
        note(at, call('erpSendTraceShortWhen', at, Date.parse(NOW)));
      }
      Reflect.set(window, 'erpAlimtalkReasonLabel', (code: unknown) => '까닭 ' + code);
      note(call('erpSendTraceModel', DOCS[4], Date.parse(NOW)));
    });
    expect(seen).toContain('예약 안내 실패');
    expect(seen).toContain('도면 바뀜');
    expect(seen).toContain('어제');
  });

  it('화면에 그리기와 펼치기가 같다', async () => {
    const all = await keys();
    const seen = await both(oldTrace, freshTrace, async (start) => {
      document.body.innerHTML = TRACE;
      await start();
      slots('처음');
      for (const modal of ['', '<div id="erpAlimtalkTraceModal"></div>']) {
        for (const [i, doc] of [...DOCS, { ...FULL, ...all }].entries()) {
          document.body.innerHTML = TRACE + modal;
          Reflect.set(window, '__erpLastStructuredData', doc);
          call('erpSendTraceRender');
          slots('문서 ' + i);
        }
      }
      Reflect.set(window, '__erpLastStructuredData', DOCS[4]);
      call('erpSendTraceRender');
      slots('실패만');
      toggle();
      slots('펼침');
      toggle();
      slots('접음');
      document.body.click();
      document.dispatchEvent(new Event('click'));
      slots('딴 곳');
    });
    expect(seen).toContain('실패 2');
    expect(seen).toContain('erp-send-trace__grid');
    expect(seen).toContain('<button');
  });

  it('알림을 받으면 한 박자 뒤에 다시 그린다', async () => {
    const seen = await both(oldTrace, freshTrace, async (start) => {
      const state = vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
      document.body.innerHTML = TRACE;
      Reflect.set(window, '__erpLastStructuredData', FULL);
      await start();
      slots('읽는 중');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      slots('다 읽음');
      for (const name of ['foms:erp-structured-loaded', 'foms:alimtalk-trace-update', 'foms:share-trace-update',
        'foms:channel-push-trace-update', 'foms:send-trace-refresh']) {
        Reflect.set(window, '__erpLastStructuredData', { alimtalk_share: { sent_at: NOW, kind: 'drawing' }, name });
        el<HTMLElement>('[data-erp-send-trace]').textContent = '';
        document.dispatchEvent(new CustomEvent(name));
        slots(name + ' 바로');
        vi.runAllTimers();
        slots(name + ' 뒤');
      }
      state.mockRestore();
    });
    expect(seen).toContain('도면');
  });

  it('화면을 갈아 끼워도 펼친 채이고 듣기는 한 번만 건다', async () => {
    const seen = await both(oldTrace, freshTrace, async (start) => {
      document.body.innerHTML = TRACE;
      Reflect.set(window, '__erpLastStructuredData', FULL);
      await start();
      toggle();
      document.body.innerHTML = TRACE;
      await start();
      slots('갈아 끼운 바로 뒤');
      call('erpSendTraceRender');
      slots('다시 그림');
      toggle();
      slots('한 번만 접힘');
    });
    expect(seen).toContain('erp-send-trace__grid');
  });
});
