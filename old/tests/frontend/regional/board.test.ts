/** 체크 칸 · 메모 · 보내기 창 · 폰 카드 · 점프바가 옛 스크립트와 같은 화면을 그리고 같은 요청을 보내는지 견준다. */

import { readFileSync } from 'node:fs';
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const PAGE = read('templates/measurement/regional_dashboard.html');
/** 옛 화면 안에 적혀 있던 스크립트. 서버가 채우던 두 값만 바꿔 넣는다. */
const OLD_PAGE = PAGE.slice(PAGE.indexOf("document.addEventListener('DOMContentLoaded'"), PAGE.indexOf('</script>', PAGE.indexOf("document.addEventListener('DOMContentLoaded'")))
  .replace("{{ (search_query or '')|tojson }}", '""').split('{{ today }}').join('2030-01-05');
const oldFile = (name: string): string => read(`static/js/measurement/regional-${name}.js`);
const MODAL = plainHtml(read('templates/measurement/partials/regional_share_status.html')
  .split('<div class="erp-rshare-modal" id')[1] ?? '');

const TOAST = '<div id="status-toast"><div class="toast-body"></div></div>';
const STATUS = 'POST /api/update_regional_status';
const FIELD = 'POST /api/update_order_field';
const MEMO = 'POST /api/update_regional_memo';

let server: Server;
let happened: unknown[];

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal('scrollTo', () => undefined);
  onTestFinished(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    document.body.replaceChildren();
  });
});

/** 쪽마다 같은 자리에서 시작한다. */
function reset(html: string, replies: Record<string, Reply>): void {
  happened = [];
  document.body.innerHTML = html;
  document.documentElement.removeAttribute('style');
  window.history.replaceState(null, '', '/regional_dashboard');
  server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  vi.stubGlobal('bootstrap', { Toast: class { show(): void { happened.push('알림'); } } });
  vi.stubGlobal('alert', (text: string) => happened.push(text));
  vi.spyOn(window.location, 'reload').mockImplementation(() => { happened.push('새로 읽기'); });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
}

/** 옛 스크립트를 돌린다. 문서와 창에 단 것은 시험이 거둘 수 있게 신호를 붙인다. */
function runOld(script: string, signal: AbortSignal): void {
  for (const flag of ['__FOMS_REGIONAL_SHARE_BOUND', '__regionalShippingExportBound']) Reflect.deleteProperty(globalThis, flag);
  const ready: (() => void)[] = [];
  const spies = [document, window].map((target) => {
    const listen = target.addEventListener.bind(target);
    return vi.spyOn(target, 'addEventListener').mockImplementation((kind: string, act: unknown) => {
      if (kind === 'DOMContentLoaded') ready.push(act as () => void);
      else listen(kind, act as EventListener, { signal });
    });
  });
  (0, eval)(script);
  ready.forEach((act) => { act(); });
  spies.forEach((spy) => { spy.mockRestore(); });
}

/** 표시에 나오지 않는 것까지 지금 화면을 적는다. */
function look(): unknown {
  const fields = Array.from(document.querySelectorAll<HTMLInputElement>('input, textarea, button'),
    (node) => [node.checked, node.value, node.disabled, node.style.height]);
  return structuredClone([document.body.innerHTML, fields, happened, server.requests, window.location.hash,
    document.documentElement.getAttribute('style')]);
}

interface Scene {
  html: string;
  old: string;
  fresh: (signal: AbortSignal) => Promise<void>;
  replies?: Record<string, Reply>;
  steps: (() => void)[];
}

/** 같은 일을 두 쪽에서 하고 걸음마다 견준다. 새 쪽의 마지막 화면을 읽은 값으로 돌려준다. */
async function sameAsOld({ html, old, fresh, replies = {}, steps }: Scene): Promise<unknown[]> {
  const seen: unknown[][] = [];
  for (const start of [(signal: AbortSignal): void => { runOld(old, signal); }, fresh]) {
    vi.resetModules();
    reset(html, replies);
    const leaving = new AbortController();
    await start(leaving.signal);
    const told = [look()];
    for (const step of steps) {
      step();
      await vi.advanceTimersByTimeAsync(0);
      told.push(look());
    }
    await vi.advanceTimersByTimeAsync(3000);
    told.push(look());
    leaving.abort();
    seen.push(told);
  }
  expect(seen[1]).toEqual(seen[0]);
  return seen[1] ?? [];
}

const click = (selector: string) => (): void => { need(document, selector).click(); };
const fire = (selector: string, kind: string) => (): void => {
  need(document, selector).dispatchEvent(new Event(kind, { bubbles: true }));
};
const type = (selector: string, value: string) => (): void => {
  need<HTMLTextAreaElement>(document, selector).value = value;
  fire(selector, 'input')();
};
const pass = (ms: number) => (): void => { vi.advanceTimersByTime(ms); };

describe('체크 칸', () => {
  const FOUR = ['measurement_completed', 'regional_sales_order_upload', 'regional_blueprint_sent', 'regional_order_upload'];
  const SIX = [...FOUR, 'regional_cargo_sent', 'regional_construction_info_sent'];
  const row = (fields: string[], on: string[], attrs = ''): string => `${TOAST}<table><tbody><tr data-order-id="7" ${attrs}>
    ${fields.map((field) => `<td><input type="checkbox" class="regional-checkbox" data-order-id="7" data-label="이름"
      data-field="${field}" ${on.includes(field) ? 'checked' : ''}></td>`).join('')}</tr></tbody></table>`;
  const fresh = async (): Promise<void> => {
    (await import('../../../frontend/regional/status-check')).startStatusChecks();
  };
  const ok: Reply = () => json({ success: true });
  const LAST = '[data-field="measurement_completed"]';
  const rest = (fields: string[]): string[] => fields.filter((field) => field !== 'measurement_completed');

  /** 실측완료 칸을 누르고 요청과 일어난 일을 돌려준다. */
  async function tick(html: string, status: Reply = ok, field: Reply = ok): Promise<string> {
    await sameAsOld({ html, old: OLD_PAGE, fresh, replies: { [STATUS]: status, [FIELD]: field }, steps: [click(LAST), pass(400), pass(200)] });
    return JSON.stringify([happened, server.sentTo(FIELD).map(({ body }) => (body as { new_value: string }).new_value)]);
  }

  it('저장하면 알리고 실측 표시를 바꾼다', async () => {
    expect(await tick(row(FOUR, []))).toBe('[["알림"],[]]');
    expect(need(document, 'tr').dataset.measurementStatus).toBe('completed');
    await tick(row(FOUR, FOUR));
    expect(need(document, 'tr').dataset.measurementStatus).toBe('pending');
  });

  it('부트스트랩을 받지 못해도 저장하고 단추가 움직인다', async () => {
    vi.resetModules();
    reset(row(FOUR, rest(FOUR)), { [STATUS]: ok, [FIELD]: ok });
    vi.stubGlobal('bootstrap', undefined);
    await fresh();
    click(LAST)();
    await vi.advanceTimersByTimeAsync(600);
    expect(happened).toEqual(['새로 읽기']);
    expect(server.sentTo(FIELD)).toHaveLength(1);
    expect(need<HTMLInputElement>(document, LAST).checked).toBe(true);
  });

  it('거절하거나 끊기면 체크를 되돌린다', async () => {
    for (const reply of [() => json({ success: false, message: '권한 없음' }), () => cut, () => page(500)]) {
      expect(await tick(row(FOUR, rest(FOUR)), reply)).toBe('[["알림"],[]]');
      expect(need<HTMLInputElement>(document, LAST).checked).toBe(false);
      expect(need(document, '#status-toast').className).toBe('bg-danger text-white');
    }
  });

  it('필요한 칸이 다 차면 설치 예정으로 옮긴다', async () => {
    expect(await tick(row(FOUR, rest(FOUR)))).toBe('[["알림","새로 읽기"],["SCHEDULED"]]');
    expect(await tick(row(SIX, rest(FOUR), 'data-construction-type="협력사 시공"'))).toBe('[["알림"],[]]');
    expect(await tick(row(SIX, rest(SIX), 'data-construction-type="협력사 시공"'))).toBe('[["알림","새로 읽기"],["SCHEDULED"]]');
    expect(await tick(row(SIX, rest(FOUR), 'data-construction-type="하우드 시공"'))).toBe('[["알림","새로 읽기"],["SCHEDULED"]]');
  });

  it('설치 예정 줄에서 체크를 풀면 진행 중으로 되돌린다', async () => {
    expect(await tick(row(FOUR, FOUR, 'class="scheduled-order-row"'))).toBe('[["알림","새로 읽기"],["MEASURED"]]');
    expect(await tick(row(FOUR, FOUR))).toBe('[["알림"],[]]');
  });

  it('AS 줄은 상태를 옮기지 않는다', async () => {
    for (const attrs of ['class="as-order-row"', 'class="regional-as-shipping-row"', 'data-as-shipping-schedule="true"']) {
      expect(await tick(row(FOUR, rest(FOUR), attrs))).toBe('[["알림"],[]]');
    }
  });

  it('상태를 옮기지 못하면 알린다', async () => {
    expect(await tick(row(FOUR, rest(FOUR)), ok, () => json({ success: false, message: '막힘' })))
      .toBe('[["알림","상태 업데이트 실패: 막힘"],["SCHEDULED"]]');
    expect(await tick(row(FOUR, rest(FOUR)), ok, () => cut)).toBe('[["알림","상태 업데이트 중 오류가 발생했습니다."],["SCHEDULED"]]');
  });
});

describe('메모', () => {
  const html = `${TOAST}<textarea id="a" class="regional-memo auto-resize-textarea" data-order-id="7">처음</textarea>
    <textarea id="b" class="regional-memo auto-resize-textarea" data-order-id="8"></textarea>
    <textarea id="c" class="auto-resize-textarea"></textarea>`;
  const fresh = async (): Promise<void> => { (await import('../../../frontend/regional/memo')).startMemos(); };
  const memos = (steps: (() => void)[], reply: Reply = () => json({ success: true })): Promise<unknown[]> => {
    vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockImplementation(function (this: Element) {
      return (this as HTMLTextAreaElement).value.length * 10;
    });
    return sameAsOld({ html, old: OLD_PAGE, fresh, replies: { [MEMO]: reply }, steps });
  };
  const sent = (): unknown[] => server.sentTo(MEMO).map(({ body }) => body);

  it('멈춘 뒤 1초가 지나면 마지막 글만 저장한다', async () => {
    await memos([type('#a', '하나'), pass(999), type('#a', '둘'), type('#b', '다른 주문'), pass(999), pass(1)]);
    expect(sent()).toEqual([{ order_id: '7', memo: '둘' }, { order_id: '8', memo: '다른 주문' }]);
  });

  it('칸을 떠나면 바로 한 번만 저장한다', async () => {
    await memos([type('#a', '하나'), fire('#a', 'blur')]);
    expect(sent()).toEqual([{ order_id: '7', memo: '하나' }]);
  });

  it('저장하지 못해도 글은 그대로 둔다', async () => {
    for (const reply of [() => cut, () => json({ success: false, message: '막힘' })]) {
      await memos([type('#a', '하나'), fire('#a', 'blur')], reply);
      expect(need<HTMLTextAreaElement>(document, '#a').value).toBe('하나');
    }
  });

  it('글이 길어지면 칸을 늘린다', async () => {
    await memos([type('#c', '열 글자가 넘는 긴 글'), fire('#a', 'focus')]);
    expect(need(document, '#c').style.height).toBe('120px');
    expect(need(document, '#a').style.height).toBe('32px');
  });
});

describe('보내기 창', () => {
  const open = (attrs: string): string => `<button class="js-regional-share-open" data-order-id="7" data-customer="가나" ${attrs}>
    <i id="mark"></i></button><div class="erp-rshare-modal" id${MODAL}`;
  const fresh = async (signal: AbortSignal): Promise<void> => {
    (await import('../../../frontend/regional/share-status')).startShareStatus(signal);
  };
  const share = (attrs: string, steps: (() => void)[], reply: Reply = () => json({ success: true })): Promise<unknown[]> => sameAsOld({
    html: open(attrs), old: oldFile('share-status'), fresh, steps: [click('#mark'), ...steps],
    replies: { 'POST /api/regional-share/7/send': reply, 'POST /api/regional-share/7/dismiss': reply },
  });
  const text = (id: string): string => need(document, id).textContent ?? '';

  it.each([
    ['data-mode="retry" data-reason-label="번호 없음" data-phone-tail="1234"', '도면과 계약서를 다시 보낼까요?'],
    ['data-mode="ask" data-reason-label="직접 올림" data-haud="1" data-round="1"', '직접 올린 도면을 보낼까요?'],
    ['data-mode="ask" data-reason-label="수정" data-first-sent="12-20" data-round="3"', '고객에게 고친 도면을 다시 보낼까요?'],
    ['data-mode="ask"', '고객에게 도면을 보낼까요?'],
  ])('단추에 적힌 값으로 제목과 안내를 적는다: %s', async (attrs, title) => {
    await share(attrs, []);
    expect(text('#erpRshareTitle')).toBe(title);
    expect(need(document, '#erpRshareModal').hidden).toBe(false);
  });

  it('두 번 눌러도 한 번만 보내고 새로 읽는다', async () => {
    const yes = (): void => { click('#erpRshareYes')(); need(document, '#erpRshareYes').dispatchEvent(new Event('click', { bubbles: true })); };
    await share('data-mode="ask"', [yes]);
    expect(server.requests.map(({ path }) => path)).toEqual(['/api/regional-share/7/send']);
    expect(happened).toEqual(['새로 읽기']);
  });

  it('보내지 않음도 서버에 알린다', async () => {
    await share('data-mode="ask"', [click('#erpRshareNo')]);
    expect(server.requests.map(({ path }) => path)).toEqual(['/api/regional-share/7/dismiss']);
  });

  it('보내지 못하면 까닭을 적고 다시 누를 수 있게 한다', async () => {
    const replies: [Reply, string][] = [
      [() => json({ success: false, error: '번호 없음' }), '번호 없음'],
      [() => json({ success: false, message: '막힘' }), '막힘'],
      [() => json({ success: false }), '처리하지 못했습니다.'],
      [() => json(null), '처리하지 못했습니다.'],
      [() => page(401), '로그인이 만료되었거나 권한이 없습니다. 새로고침 후 다시 해 주세요.'],
      [() => page(502), '서버 응답을 읽을 수 없습니다 (HTTP 502)'],
      [() => cut, 'Failed to fetch'],
    ];
    for (const [reply, said] of replies) {
      await share('data-mode="ask"', [click('#erpRshareYes'), click('#erpRshareYes')], reply);
      expect(text('#erpRshareError')).toBe(said);
      expect(server.requests).toHaveLength(2);
      expect(need<HTMLButtonElement>(document, '#erpRshareYes').disabled).toBe(false);
    }
  });

  it('Escape 를 누르거나 바깥을 누르면 닫는다', async () => {
    const key = (name: string) => (): void => { document.dispatchEvent(new KeyboardEvent('keydown', { key: name })); };
    await share('data-mode="ask"', [key('Enter'), click('#erpRshareTitle'), key('Escape'), click('#erpRshareYes')]);
    expect(need(document, '#erpRshareModal').hidden).toBe(true);
    await share('data-mode="ask"', [click('#erpRshareModal')]);
    expect(need(document, '#erpRshareModal').hidden).toBe(true);
    expect(server.requests).toEqual([]);
  });

  it('화면을 떠난 뒤에는 보내지 않는다', async () => {
    await share('data-mode="ask"', []);
    click('#erpRshareYes')();
    expect(server.requests).toEqual([]);
  });
});

describe('폰 카드', () => {
  const html = `<div class="regional-dashboard"><div class="table-responsive"><table>
    <thead><tr><th>고객명</th><th> 제품 </th><th>설치일</th><th>AS  접수일</th></tr></thead><tbody>
    <tr id="one"><td id="name">가나</td><td>붙박이장 <b>외</b></td><td><input type="date" data-field="scheduled_date" value="2030-01-09">
      <input type="date" data-field="other" value="2030-01-10"></td><td>2030-02-03 접수</td></tr>
    <tr id="none"><td colspan="4" id="empty">없습니다</td></tr></tbody></table></div>
    <div class="table-responsive"><table id="bare"><tbody><tr><td>머리 없음</td></tr></tbody></table></div></div>`;
  const fresh = async (signal: AbortSignal): Promise<void> => {
    (await import('../../../frontend/regional/phone-cards')).init(signal);
  };
  const cards = (phone: boolean, steps: (() => void)[]): Promise<unknown[]> => {
    vi.stubGlobal('matchMedia', () => ({ matches: phone }));
    // happy-dom 의 표 묶음에는 줄 목록이 없다.
    Object.defineProperty(HTMLTableSectionElement.prototype, 'rows', {
      configurable: true, get(this: Element) { return this.querySelectorAll(':scope > tr'); },
    });
    onTestFinished(() => { Reflect.deleteProperty(HTMLTableSectionElement.prototype, 'rows'); });
    return sameAsOld({ html, old: oldFile('mobile-cards'), fresh, steps });
  };

  it('칸 이름과 한 줄 요약을 적는다', async () => {
    const day = (): void => {
      need<HTMLInputElement>(document, '[data-field="scheduled_date"]').value = '2030-03-04';
      fire('[data-field="scheduled_date"]', 'change')();
    };
    const first = JSON.stringify((await cards(true, [day]))[0]);
    expect(first).toContain('붙박이장 외 · 설치 01-09 · AS 02-03');
    expect(need(document, '#one').dataset.mcSum).toBe('붙박이장 외 · 설치 03-04 · AS 02-03');
  });

  it('줄이 새로 들어오면 그 줄에도 적는다', async () => {
    const add = (): void => {
      const line = need(document, '#one').cloneNode() as HTMLElement;
      line.id = 'new';
      for (const text of ['다라', '책상']) line.append(Object.assign(document.createElement('td'), { textContent: text }));
      need(document, 'tbody').append(line);
    };
    await cards(true, [add]);
    expect(need(document, '#new').dataset.mcSum).toBe('책상');
  });

  it('폰에서만 줄을 눌러 펼친다', async () => {
    await cards(true, [click('#name'), click('#empty'), click('input')]);
    expect(need(document, '#one').className).toBe('mc-open');
    expect(need(document, '#none').className).toBe('');
    await cards(true, [click('#name'), click('#name')]);
    expect(need(document, '#one').className).toBe('');
    await cards(false, [click('#name')]);
    expect(need(document, '#one').className).toBe('');
  });
});

describe('점프바', () => {
  const html = `<nav class="layout-global-nav" style="position: sticky"></nav><div id="regional-jumpbar-sentinel"></div>
    <div id="regional-jumpbar"><a href="#one" data-jump-target="one"></a><a href="#two" data-jump-target="two"></a>
    <a href="#gone" data-jump-target="gone"></a></div><div id="one"></div><div id="two"></div>`;
  const fresh = async (signal: AbortSignal): Promise<void> => {
    (await import('../../../frontend/regional/jumpbar')).initJumpbar(signal);
  };
  type Watch = (entries: { target: Element; isIntersecting: boolean; intersectionRatio: number }[]) => void;

  /** 굴림을 대신한다. 보는 자리와 그때 할 일을 적어 두었다가 부른다. */
  function jump(steps: (() => void)[], still = false): Promise<unknown[]> {
    vi.stubGlobal('matchMedia', () => ({ matches: still }));
    vi.stubGlobal('IntersectionObserver', class {
      constructor(private readonly act: Watch) { /* 자리는 observe 가 받는다 */ }
      observe(target: Element): void { watched.set(target.id, this.act); }
    });
    vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element, how) { happened.push([this.id, how]); });
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      return { top: this.id === 'one' ? -300 : 40, height: this.tagName === 'NAV' ? tall : 0 } as DOMRect;
    });
    return sameAsOld({ html, old: oldFile('jumpbar'), fresh, steps });
  }
  const watched = new Map<string, Watch>();
  let tall = 61.4;
  const seen = (id: string, isIntersecting: boolean) => (): void => {
    watched.get(id)?.([{ target: need(document, `#${id}`), isIntersecting, intersectionRatio: isIntersecting ? 0.5 : 0 }]);
  };
  const lit = (): string[] => Array.from(document.querySelectorAll<HTMLElement>('.is-active[aria-current]'), (link) => link.dataset.jumpTarget ?? '');

  it('누르면 그 묶음으로 굴리고 주소에 적는다', async () => {
    await jump([click('[data-jump-target="two"]')]);
    expect([lit(), window.location.hash, happened]).toEqual([['two'], '#two', [['two', { behavior: 'smooth', block: 'start' }]]]);
    await jump([click('[data-jump-target="one"]')], true);
    expect(happened).toEqual([['one', { behavior: 'auto', block: 'start' }]]);
  });

  it('화면 위쪽에 가장 가까운 묶음의 단추를 켠다', async () => {
    await jump([seen('one', true), seen('two', true)]);
    expect(lit()).toEqual(['two']);
    await jump([seen('one', true), seen('two', true), seen('two', false)]);
    expect(lit()).toEqual(['one']);
    await jump([seen('one', true), seen('one', false)]);
    expect(lit()).toEqual([]);
  });

  it('위에 붙으면 표시하고 메뉴 높이를 적는다', async () => {
    const grow = (): void => { tall = 80; window.dispatchEvent(new Event('resize')); tall = 61.4; };
    const told = JSON.stringify(await jump([seen('regional-jumpbar-sentinel', false), grow]));
    expect(need(document, '#regional-jumpbar').className).toBe('is-stuck');
    expect(told).toContain('--regional-sticky-top: 61px');
    expect(told).toContain('--regional-sticky-top: 80px');
    expect(told).toContain('--regional-jumpbar-height: 56px');
  });
});

describe('상차 그림 저장', () => {
  const html = `<div class="shipping-alert-card"><button id="btn-export-shipping-image"><i></i> 이미지 저장</button><table><tbody>
    <tr class="construction-row"><td></td><td><div class="d-flex"><div><div>시험손님</div><small>010-0000-0000</small></div></div></td>
    <td class="cell-wrap" title="서울 어딘가 1"></td><td class="cell-wrap" title="">책상</td>
    <td><input data-field="shipping_scheduled_date" value="2030-01-05"></td></tr></tbody></table></div>`;
  const fresh = async (): Promise<void> => {
    (await import('../../../frontend/regional/shipping-image')).initRegionalShippingExport();
  };
  const press = click('#btn-export-shipping-image');
  /** 라이브러리가 할 일. 찍는 순간의 표와 설정을 적는다. */
  const shoot = (table: HTMLElement, options: unknown): Promise<string> => {
    happened.push(['찍음', table.parentElement?.outerHTML, options]);
    return Promise.resolve('그림');
  };
  const save = (body: string, steps: (() => void)[], globals: Record<string, unknown> = {}): Promise<unknown[]> => {
    vi.setSystemTime(new Date(2030, 0, 5, 9));
    vi.spyOn(console, 'warn').mockImplementation((text: string) => { happened.push(text); });
    vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.textContent === '책상' || this.textContent?.includes('시험손님') ? 50 : 1;
    });
    vi.stubGlobal('FomsSaveImage', { fromCanvas: (image: unknown, name: string) => { happened.push(['저장', image, name]); return Promise.resolve(); } });
    vi.stubGlobal('html2canvas', shoot);
    vi.stubGlobal('fomsH2cOptions', undefined);
    for (const [name, value] of Object.entries(globals)) vi.stubGlobal(name, value);
    return sameAsOld({ html: body, old: oldFile('shipping-export'), fresh, steps });
  };

  it('화면 밖에서 찍고 날짜를 붙여 저장한 뒤 단추를 되돌린다', async () => {
    const told = await save(html, [press]);
    expect(happened[happened.length - 1]).toEqual(['저장', '그림', '30-01-05 상차예정.png']);
    expect(JSON.stringify(happened)).toContain('-100000px');
    expect(told).toHaveLength(3);
    expect(document.querySelectorAll('table')).toHaveLength(1);
    expect(need<HTMLButtonElement>(document, 'button').disabled).toBe(false);
  });

  it('폭을 넘친 칸만 줄을 바꾸게 푼다', async () => {
    await save(html, [press]);
    const [, shot] = happened.find((one) => Array.isArray(one) && one[0] === '찍음') as string[];
    const box = document.createElement('div');
    box.innerHTML = shot ?? '';
    const loose = Array.from(box.querySelectorAll('td')).filter((cell) => cell.style.wordBreak === 'break-word' && cell.style.whiteSpace === 'normal');
    expect(loose.some((cell) => cell.textContent === '책상')).toBe(true);
    expect(loose.some((cell) => cell.textContent === '010-0000-0000')).toBe(false);
    expect(happened[0]).toMatch(/셀 폭 초과 \d+건/);
  });

  it('화면 배율을 맞추는 설정이 있으면 거친다', async () => {
    await save(html, [press], { fomsH2cOptions: (options: object) => ({ ...options, scale: 9 }) });
    expect(JSON.stringify(happened)).toContain('"scale":9');
  });

  it('줄이 없거나 저장하지 못하면 알린다', async () => {
    await save(html.replace('construction-row', 'other'), [press]);
    expect(happened).toEqual(['저장할 상차 예정 항목이 없습니다.']);
    await save(html, [press], { html2canvas: () => Promise.reject(new Error('못 찍음')) });
    expect(happened[happened.length - 1]).toBe('이미지 저장 중 오류가 발생했습니다.\n못 찍음');
    expect(document.querySelectorAll('table')).toHaveLength(1);
  });

  it('라이브러리는 처음 누를 때 받고, 못 받았으면 다시 누를 때 또 받는다', async () => {
    let asked: HTMLScriptElement[] = [];
    vi.spyOn(document.head, 'appendChild').mockImplementation((node) => { asked.push(node as unknown as HTMLScriptElement); return node; });
    /** 마지막으로 달라고 한 라이브러리에 답한다. */
    const answer = (kind: 'onload' | 'onerror', library?: unknown) => (): void => {
      const script = asked[asked.length - 1] as HTMLScriptElement;
      happened.push([asked.length, script.src, script.integrity, script.crossOrigin]);
      vi.stubGlobal('html2canvas', library);
      script[kind]?.(new Event(kind.slice(2)));
    };
    const clear = (): void => { asked = []; vi.stubGlobal('html2canvas', undefined); };
    await save(html, [clear, press, answer('onerror'), press, answer('onload'), press, answer('onload', shoot)], { html2canvas: undefined });
    expect(happened.filter((one) => typeof one === 'string' && one.startsWith('이미지'))).toEqual([
      '이미지 저장 중 오류가 발생했습니다.\nhtml2canvas load failed',
      '이미지 저장 중 오류가 발생했습니다.\nhtml2canvas loaded but global missing',
    ]);
    expect(happened[happened.length - 1]).toEqual(['저장', '그림', '30-01-05 상차예정.png']);
  });

  it('단추가 없는 화면에서는 아무 일도 하지 않는다', async () => {
    await save('<button id="btn-export-shipping-image"></button>', [press]);
    await save('<p></p>', []);
    expect(happened).toEqual([]);
  });
});
