/** 실측 현황 표에서 고치고 · 고르고 · 펼치는 일이 옛 스크립트와 같은지 걸음마다 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

const OLD = ['manager-rows', 'dashboard', 'manual-rows'].map((name) => readFileSync(`static/js/measurement/${name}.js`, 'utf8').replace(/\r\n/g, '\n'));
const globals = window as unknown as Record<string, unknown>;
const SETTINGS = 'GET /api/erp/shipment-settings';
const UNDATED = 'GET /api/erp/measurement/undated';
const SAVE = 'POST /api/erp/measurement/update/1';
const SAVE_OLD_ORDER = 'POST /api/update_order_field';
const MANUAL_KEY = 'erpMeasurementManualRows_v1_2026-12-25';
const TODAY = '2026-12-24';
const EDITOR = '.measurement-manager-editor__input';
const LIST_BUTTON = '[title="저장된 담당자 불러오기"]';
const CLEAR_BUTTON = '[title="담당자 지우기"]';
const MENU = '#measurement-manager-dropdown';
const MANAGERS = json({
  success: true,
  settings: { measurement_manager: ['다람쥐', { name: '나비', sort_order: 1 }, { name: 'Ga', sort_order: 0 }, { name: '', sort_order: 2 }, { name: '빈차례', sort_order: null }] },
});

type Note = (what?: unknown) => void;
type Setup = {
  table?: string; before?: string; address?: string; managerFilter?: string; replies?: Record<string, Reply>;
  manual?: object[]; rects?: Record<string, number[]>; screen?: [number, number]; noWarnings?: boolean;
};

const order = (id: string, manager: string, more = 'data-is-erp="true"'): string => `
  <tr class="measurement-row" data-order-id="${id}" ${more}>
    <td><button class="measurement-chevron" data-order-id="${id}" aria-expanded="false"><i></i></button></td>
    <td class="editable-cell" data-field="customer">손님 ${id}</td>
    <td class="editable-cell" data-field="phone"> <b>010</b> <a href="#">걸기</a></td>
    <td class="editable-cell" data-field="address">-</td>
    <td class="plain">그냥 칸</td>
    <td class="editable-cell manager-cell" data-field="manager" data-bg="#111111" data-color="#ffffff" data-bg-source="saved">${manager}</td>
  </tr>
  <tr class="measurement-detail-row" id="detail-${id}" data-order-id="${id}" DETAIL aria-hidden="true">
    <td><img class="lazy-detail-img" data-src="/사진${id}.jpg"><img class="lazy-detail-img" src="/벌써.jpg"><span class="editable-cell">안</span></td>
  </tr>`;
const TABLE = order('1', '나비') + order('2', '-') + order('3', '다람쥐', '') + order('4', '나비');
const MODAL = `
  <button id="btn-undated-measurement" data-undated-trigger="measurement" data-undated-q="장 & 롱"><i></i></button>
  <button data-undated-trigger="measurement" data-undated-q="다른 말">폰 단추</button>
  <div id="undatedMeasurementModal"><b id="undated-count-badge">0</b><p id="undated-meta"></p>
    <p id="undated-loading" class="d-none"></p><p id="undated-error" class="d-none"></p><p id="undated-empty" class="d-none"></p>
    <p id="undated-truncated" class="d-none"></p>
    <table id="undated-result" class="d-none"><tbody id="undated-tbody"><tr><td>앞 줄</td></tr></tbody></table></div>`;

/** 모양을 정하는 방법(인라인 · 클래스)만 다른 곳을 맞추고 화면을 글로 적는다. */
function look(node: Node): string {
  if (!(node instanceof Element)) return node.textContent ?? '';
  const copy = node.cloneNode(false) as HTMLElement;
  if (copy.matches('.measurement-detail-row') && copy.style.display) {
    copy.toggleAttribute('hidden', copy.style.display === 'none');
    copy.removeAttribute('style');
  }
  if (copy.id === MENU.slice(1)) ['position', 'z-index', 'max-height', 'overflow-x', 'overflow-y', 'overflow'].forEach((name) => copy.style.removeProperty(name));
  if (copy.matches('.dropdown-item')) copy.removeAttribute('style');
  if (copy.closest('.measurement-row-manual, td') && copy.style.borderRight) {
    copy.classList.add('meas-cell-line');
    if (copy.style.minWidth) copy.classList.add('meas-cell-customer');
    copy.removeAttribute('style');
  }
  copy.classList.remove('meas-manager-menu', 'meas-manager-menu__item');
  const words = Array.from(copy.attributes).map(({ name, value }) => `${name}="${value}"`).sort().join(' ');
  return `<${copy.tagName} ${words}>${Array.from(node.childNodes).map(look).join('')}</>`;
}

function layOut(rects: Record<string, number[]>): void {
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const found = Object.keys(rects).find((selector) => this.matches(selector));
    // 표의 줄은 누른 자리(0,0)에서 멀리 둔다. 가까우면 줄 사이를 누른 것이 되어 손 줄이 들어간다.
    const [left = 0, top = 0, width = 0, height = 0] = found ? rects[found] ?? [] : this.tagName === 'TR' ? [0, 1000] : [];
    return { left, top, width, height, right: left + width, bottom: top + height } as DOMRect;
  });
}

async function open(kind: string, leaving: AbortSignal): Promise<void> {
  const root = need(document, '.erp-pro');
  if (kind === 'old') {
    globals.__FOMS_MEAS_DASHBOARD_BOUND = true;
    globals.__FOMS_MEAS_MANUAL_ROWS_BOUND = true;
    for (const name of ['measurementManualRowsPersist', 'measurementManualRowsRecomputeAnchors']) Reflect.deleteProperty(globals, name);
    OLD.forEach((text) => { (0, eval)(text); });
    return;
  }
  vi.resetModules();
  (await import('../../../frontend/measure/board/dashboard')).startDashboard(root, leaving);
}

const wait = async (ms = 0): Promise<void> => { await vi.advanceTimersByTimeAsync(ms); };

function prepare(kind: string, setup: Setup, told: unknown[]): Server {
  localStorage.clear();
  if (setup.manual) localStorage.setItem(MANUAL_KEY, JSON.stringify(setup.manual));
  window.history.replaceState(null, '', `/erp/measurement${setup.address ?? ''}`);
  const detail = kind === 'old' ? 'style="display:none;"' : 'hidden';
  document.body.innerHTML = `${setup.before ?? ''}<div class="erp-pro" data-today-date="${TODAY}" data-selected-date="2026-12-25"
    data-manager-filter="${setup.managerFilter ?? ''}"><table class="measurement-table"><tbody>${(setup.table ?? TABLE).split('DETAIL').join(detail)}</tbody></table>${MODAL}</div>`;
  layOut(setup.rects ?? {});
  [window.innerWidth, window.innerHeight] = setup.screen ?? [1000, 800];
  const server = startServer();
  server.on(SETTINGS, () => MANAGERS);
  Object.entries(setup.replies ?? {}).forEach(([route, reply]) => { server.on(route, reply); });
  vi.stubGlobal('alert', (text: string) => { told.push(['알림', text]); });
  vi.stubGlobal('bootstrap', { Modal: class { constructor(private el: Element) {} show(): void { told.push(['창', this.el.id]); } } });
  vi.spyOn(console, 'warn').mockImplementation((text: string, why: unknown) => {
    if (!setup.noWarnings) told.push(['경고', text, typeof why === 'string' ? why : '오류']);
  });
  HTMLElement.prototype.scrollIntoView = function (how): void { told.push(['굴림', this.dataset.orderId, how]); };
  return server;
}

/** 옛것과 새것에 같은 화면을 주고 같은 일을 시켜 걸음마다 화면 · 남긴 글 · 보낸 요청을 견준다. */
async function sameAsOld(setup: Setup, steps: (note: Note, server: Server) => void | Promise<void>, started = true): Promise<string> {
  const seen: unknown[][] = [];
  for (const kind of ['old', 'new']) {
    const told: unknown[] = [];
    const server = prepare(kind, setup, told);
    const leaving = new AbortController();
    const note: Note = (what = '') => { told.push([what, look(document.body), localStorage.getItem(MANUAL_KEY), JSON.stringify(server.requests)]); };
    await open(kind, leaving.signal);
    note('열자마자');
    if (started) await wait(20);
    note('시작');
    await steps(note, server);
    // 열어 둔 목록이 다음 걸음에 끼어들지 않게 바깥을 눌러 닫는다.
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }));
    await wait(60000);
    note('끝');
    leaving.abort();
    vi.restoreAllMocks();
    seen.push(told);
  }
  expect(seen[1]).toEqual(seen[0]);
  return JSON.stringify(seen[1]);
}

const cellOf = (id: string, field: string): HTMLElement => need(document, `tr.measurement-row[data-order-id="${id}"] td[data-field="${field}"]`);
const box = (): HTMLInputElement => need<HTMLInputElement>(document, EDITOR);
const type = (text: string): void => {
  box().value = text;
  box().dispatchEvent(new Event('input', { bubbles: true }));
};
function key(name: string): boolean {
  const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
  box().dispatchEvent(event);
  return event.defaultPrevented;
}
/** 마우스로 누른 것. 고치는 칸이 먼저 blur 된다. */
function press(selector: string): unknown[] {
  const el = need(document, selector);
  const events = ['pointerdown', 'click'].map((name) => new MouseEvent(name, { bubbles: true, cancelable: true }));
  document.querySelector(EDITOR)?.dispatchEvent(new Event('blur'));
  events.forEach((event) => { el.dispatchEvent(event); });
  return events.map((event) => event.defaultPrevented);
}
const ok: Reply = () => json({ success: true });

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.removeAttribute('data-foms-ui-zoom');
  Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView');
  window.history.replaceState(null, '', '/');
  document.body.innerHTML = '';
});

describe('칸 고치기', () => {
  it('저장한 뒤에 늦게 온 blur 는 다시 저장하지 않는다', async () => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      cellOf('1', 'customer').click();
      type('새 값');
      const input = box();
      key('Enter');
      input.dispatchEvent(new Event('blur'));
      await wait(500);
      note('blur 뒤');
    });
  });

  it('담당자가 비어 있으면 지우기 단추를 누를 수 없다', async () => {
    const seen = await sameAsOld({}, (note) => {
      cellOf('2', 'manager').click();
      note('빈 칸');
      type('가');
      note('적음');
    });
    expect(seen).toContain('disabled');
  });

  it.each([['customer'], ['phone'], ['address'], ['manager']])('%s 칸을 고쳐 Enter 로 저장한다', async (field) => {
    const seen = await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      cellOf('1', field).click();
      note([box().value, document.activeElement === box(), box().selectionStart, box().selectionEnd]);
      type(' 새 값 ');
      note(key('Enter'));
      await wait();
      note('저장');
      await wait(300);
      note('줄 세움');
    });
    expect(seen).toContain('저장 중...');
    expect(seen).toContain(`{\\"field\\":\\"${field}\\",\\"value\\":\\"새 값\\"}`);
  });

  it('비우면 줄표를 적는다', async () => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      for (const field of ['customer', 'manager']) {
        cellOf('1', field).click();
        type('  ');
        key('Enter');
        await wait(20);
        note(cellOf('1', field).textContent);
      }
    });
  });

  it('새 주문이 아닌 줄은 담당자만 고치고 다른 주소로 보낸다', async () => {
    const seen = await sameAsOld({ replies: { [SAVE_OLD_ORDER]: ok } }, async (note) => {
      cellOf('3', 'customer').click();
      note(document.querySelector('input'));
      cellOf('3', 'manager').click();
      type('Ga');
      key('Enter');
      await wait(20);
      note('저장');
    });
    expect(seen).toContain('{\\"order_id\\":3,\\"field\\":\\"manager_name\\",\\"value\\":\\"Ga\\"}');
  });

  it.each([['Escape'], ['Enter'], ['blur']])('그대로 두고 %s 하면 보내지 않고 안에 있던 것을 되돌린다', async (how) => {
    const seen = await sameAsOld({}, async (note, server) => {
      for (const field of ['phone', 'address', 'manager']) {
        cellOf('1', field).click();
        note(key('Tab'));
        if (how === 'blur') box().dispatchEvent(new Event('blur'));
        else note(key(how));
        note('바로');
        await wait(300);
        note([field, server.requests.length]);
      }
    });
    expect(seen).not.toContain('저장 중...');
  });

  it('고친 뒤 Escape 는 버리고, 다른 곳을 누르면 0.2초 뒤에 저장한다', async () => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note, server) => {
      cellOf('1', 'customer').click();
      type('버릴 글');
      key('Escape');
      await wait(300);
      note(server.requests.length);
      cellOf('1', 'customer').click();
      type('남길 글');
      box().dispatchEvent(new Event('blur'));
      await wait(199);
      note(server.requests.length);
      await wait(1);
      note(server.requests.length);
    });
  });

  it('고칠 수 없는 자리와 이미 고치는 칸을 누르면 아무 일도 없다', async () => {
    await sameAsOld({}, (note) => {
      for (const selector of ['td.plain', 'td[data-field="phone"] a', '#detail-1 span', '.measurement-chevron i']) {
        need(document, selector).click();
        note([selector, document.querySelectorAll('input').length]);
      }
      cellOf('1', 'customer').click();
      box().click();
      cellOf('1', 'customer').click();
      note(document.querySelectorAll('input').length);
    });
  });

  it.each<[string, Reply]>([
    ['거절 글', () => json({ success: false, message: '안 됩니다', error: '다른 글' }, 400)],
    ['오류 글', () => json({ success: false, error: '오류' }, 500)],
    ['없는 주소', () => page(404)],
    ['로그인 화면', () => page(200)],
    ['끊김', () => cut],
  ])('저장하지 못하면 되돌린다: %s', async (_, reply) => {
    const seen = await sameAsOld({ replies: { [SAVE]: reply } }, async (note) => {
      for (const field of ['phone', 'address', 'manager']) {
        cellOf('1', field).click();
        type('바꿈');
        key('Enter');
        await wait(20);
        note(field);
      }
    });
    expect(seen).toContain('"경고"');
  });

  it('45초 동안 답이 없으면 되돌리고 알린다', async () => {
    const seen = await sameAsOld({}, async (note) => {
      vi.stubGlobal('fetch', (_: string, { signal }: { signal: AbortSignal }) => new Promise((_done, reject) => {
        signal.addEventListener('abort', () => { reject(new DOMException('멈춤', 'AbortError')); });
      }));
      cellOf('1', 'phone').click();
      type('바꿈');
      key('Enter');
      await wait(44999);
      note('아직');
      await wait(1);
      note('시간 넘김');
    });
    expect(seen).toContain('저장 요청 시간이 초과되었습니다');
  });

  it('요청을 보내는 모양이 같다', async () => {
    const sent: unknown[] = [];
    await sameAsOld({}, async () => {
      vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
        sent.push([url, { ...init, signal: Boolean(init.signal) }]);
        return json({ success: true })();
      });
      cellOf('1', 'phone').click();
      type('바꿈');
      key('Enter');
      await wait(20);
    });
    expect(sent).toHaveLength(2);
    expect(sent[1]).toEqual(sent[0]);
  });

  it('손으로 넣은 줄은 보내지 않고 브라우저에 남긴다', async () => {
    const manual = [{ id: 'a', manualSeq: 1, afterAnchorOrderId: '1', fields: { customer: '손', manager: '다람쥐' } }];
    await sameAsOld({ manual }, async (note, server) => {
      for (const [field, value] of [['customer', '바꾼 손님'], ['manager', 'Ga'], ['manager', '']] as const) {
        need(document, `.measurement-row-manual td[data-field="${field}"]`).click();
        type(value);
        key('Enter');
        note('바로');
        await wait(20);
        note([field, server.requests.length, need(document, '.measurement-row-manual').dataset.manager]);
      }
    });
  });
});

describe('담당자 지우기 · 고르기', () => {
  it('지우기 단추는 글이 있을 때만 눌린다', async () => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      cellOf('1', 'manager').click();
      type(' ');
      note(need<HTMLButtonElement>(document, CLEAR_BUTTON).disabled);
      type('나');
      note(need<HTMLButtonElement>(document, CLEAR_BUTTON).disabled);
      note(press(CLEAR_BUTTON));
      await wait(300);
      note('지움');
    });
  });

  it('키보드로 눌러도 된다', async () => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      cellOf('1', 'manager').click();
      need(document, LIST_BUTTON).click();
      note('열림');
      press(LIST_BUTTON);
      note('마우스 뒤');
      need(document, LIST_BUTTON).click();
      note('다시');
      need(document, CLEAR_BUTTON).click();
      await wait(300);
      note('지움');
    });
  });

  it('이름을 고르면 저장하고 그 차례에 놓는다', async () => {
    const seen = await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      cellOf('1', 'manager').click();
      note(press(LIST_BUTTON));
      await wait(300);
      note('목록');
      note(press(`${MENU} a:nth-child(3)`));
      await wait(300);
      note('골랐다');
    });
    expect(seen).toContain('\\"value\\":\\"Ga\\"');
  });

  it.each([['고치는 칸', '.measurement-manager-editor'], ['목록 단추', LIST_BUTTON], ['목록', MENU], ['바깥', 'td.plain']])('목록을 연 뒤 %s 을 누른다', async (_, where) => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note, server) => {
      cellOf('1', 'manager').click();
      type('적던 글');
      press(LIST_BUTTON);
      need(document, where).dispatchEvent(new Event('pointerdown', { bubbles: true }));
      note('그림 앞');
      await wait(20);
      if (!document.querySelector(where)) return;
      need(document, where).dispatchEvent(new Event('pointerdown', { bubbles: true }));
      note('누름');
      await wait(300);
      note(server.requests.length);
    });
  });

  it('목록을 연 채 Escape · Enter 로 끝낸다', async () => {
    await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      for (const name of ['Escape', 'Enter']) {
        cellOf('1', 'manager').click();
        type('적던 글');
        press(LIST_BUTTON);
        await wait(20);
        note('목록');
        key(name);
        await wait(300);
        note(name);
      }
    });
  });

  const SHAPES: [string, Record<string, number[]>, [number, number], string][] = [
    ['아래', { '.measurement-manager-editor': [100, 300, 250.6, 30], [LIST_BUTTON]: [320, 300, 30, 30], [MENU]: [0, 0, 250, 200] }, [1000, 800], ''],
    ['위', { '.measurement-manager-editor': [100, 700, 100, 30], [LIST_BUTTON]: [170, 700, 30, 30], [MENU]: [0, 0, 180, 500] }, [1000, 800], ''],
    ['위도 좁음', { '.measurement-manager-editor': [100, 200, 100, 30], [LIST_BUTTON]: [170, 200, 30, 30], [MENU]: [0, 0, 180, 230] }, [1000, 400], ''],
    ['딱 맞음', { '.measurement-manager-editor': [100, 500, 100, 30], [LIST_BUTTON]: [170, 522, 30, 30], [MENU]: [0, 0, 180, 240] }, [1000, 800], ''],
    ['겨우 들어감', { '.measurement-manager-editor': [100, 517, 100, 30], [LIST_BUTTON]: [170, 517, 30, 30], [MENU]: [0, 0, 180, 260] }, [1000, 800], ''],
    ['조금 모자람', { '.measurement-manager-editor': [100, 526, 100, 30], [LIST_BUTTON]: [170, 526, 30, 30], [MENU]: [0, 0, 180, 260] }, [1000, 800], ''],
    ['오른쪽 끝', { '.measurement-manager-editor': [900, 300, 200, 30], [LIST_BUTTON]: [1000, 300, 30, 30], [MENU]: [0, 0, 200, 100] }, [1000, 800], '1.25'],
    ['왼쪽 끝', { '.measurement-manager-editor': [-20, 300, 900, 30], [LIST_BUTTON]: [100, 300, 30, 30], [MENU]: [0, 0, 300, 100] }, [360, 640], '0.9'],
    ['아주 작은 창', { '.measurement-manager-editor': [10, 60, 100, 30], [LIST_BUTTON]: [100, 60, 30, 30], [MENU]: [0, 0, 180, 40] }, [150, 100], ''],
  ];
  it.each(SHAPES)('목록 자리: %s', async (_, places, screen, zoom) => {
    const rects = structuredClone(places);
    if (zoom) document.documentElement.setAttribute('data-foms-ui-zoom', zoom);
    vi.stubGlobal('fomsUiZoom', () => Number(zoom || 1));
    const seen = await sameAsOld({ rects, screen }, async (note) => {
      Object.assign(rects, structuredClone(places));
      vi.stubGlobal('fomsUiZoom', () => Number(zoom || 1));
      cellOf('1', 'manager').click();
      press(LIST_BUTTON);
      note('열림');
      await wait(20);
      (rects[LIST_BUTTON] ?? [])[1] = 90;
      window.dispatchEvent(new Event('resize'));
      note('창 크기');
      (rects['.measurement-manager-editor'] ?? [])[0] = 40;
      need(document, 'td').dispatchEvent(new Event('scroll'));
      note('굴림');
      (rects[LIST_BUTTON] ?? [])[1] = rects['.measurement-manager-editor']?.[1] ?? 0;
      (rects['.measurement-manager-editor'] ?? [])[0] = 100;
    });
    expect(seen).toMatch(/style=\\"(bottom|left|max-width|top|width)/);
  });

  it.each<[string, Reply, boolean]>([
    ['빈 목록', () => json({ success: true, settings: { measurement_manager: [] } }), false],
    ['목록이 아님', () => json({ success: true, settings: { measurement_manager: '가' } }), false],
    ['설정이 없음', () => json({ success: true }), false],
    ['거절', () => json({ success: false, error: '안 됨' }, 403), true],
    ['로그인 화면', () => page(200), false],
    ['끊김', () => cut, false],
  ])('저장된 이름이 없으면 알린다: %s', async (_, reply, noWarnings) => {
    const seen = await sameAsOld({ noWarnings, replies: { [SETTINGS]: reply, [SAVE]: ok } }, async (note) => {
      cellOf('1', 'manager').click();
      type('적던 글');
      press(LIST_BUTTON);
      await wait(300);
      note('목록 없음');
      key('Enter');
      await wait(20);
      note('저장');
    });
    expect(seen).toContain('저장된 담당자 목록이 없습니다. 출고 설정에서 추가해 주세요.');
  });

  it('이름을 받기 전에 누르면 알리지 않는다', async () => {
    const seen = await sameAsOld({ replies: { [SETTINGS]: () => new Promise(() => undefined) } }, async (note) => {
      cellOf('1', 'manager').click();
      press(LIST_BUTTON);
      await wait(300);
      note('아직');
    });
    expect(seen).not.toContain('알림');
  });

  it('프리랜서 표시가 있으면 설정을 부르지 않는다', async () => {
    const seen = await sameAsOld({ before: '<script type="text/plain" data-foms-prefetch-allow="/a"></script>' }, async (note) => {
      cellOf('1', 'manager').click();
      press(LIST_BUTTON);
      await wait(300);
      note('목록 없음');
    });
    expect(seen).not.toContain('shipment-settings');
    expect(seen).toContain('저장된 담당자 목록이 없습니다');
  });

  it('화면을 떠나면 열어 둔 목록을 닫는다', async () => {
    prepare('new', {}, []);
    const leaving = new AbortController();
    await open('new', leaving.signal);
    await wait(20);
    cellOf('1', 'manager').click();
    press(LIST_BUTTON);
    expect(document.querySelector(MENU)).not.toBeNull();
    leaving.abort();
    expect(document.querySelector(MENU)).toBeNull();
  });

  it.each([['적던 이름', '떠나며', 1], ['고치지 않은 이름', '나비', 0]])('목록을 연 채 화면을 떠나면 %s은 %s 그대로 두고 저장을 %i번 보낸다', async (_, name, saves) => {
    const server = prepare('new', { replies: { [SAVE]: () => json({ success: true }) } }, []);
    const leaving = new AbortController();
    await open('new', leaving.signal);
    await wait(20);
    cellOf('1', 'manager').click();
    need<HTMLInputElement>(document, EDITOR).value = name;
    press(LIST_BUTTON);
    leaving.abort();
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }));
    await wait(500);
    const sent = server.requests.filter((one) => JSON.stringify(one).includes('/measurement/update/1'));
    expect(sent).toHaveLength(saves);
    expect(JSON.stringify(sent).includes('떠나며')).toBe(saves === 1);
  });

  it('목록을 연 채 떠나고 새 화면을 누르면 옛 화면과 똑같이 저장한다', async () => {
    const seen: unknown[] = [];
    for (const kind of ['old', 'new']) {
      const server = prepare(kind, { replies: { [SAVE]: () => json({ success: true }) } }, []);
      const leaving = new AbortController();
      await open(kind, leaving.signal);
      await wait(20);
      cellOf('1', 'manager').click();
      need<HTMLInputElement>(document, EDITOR).value = '떠나며';
      press(LIST_BUTTON);
      await wait(300);
      need(document, '.erp-pro').remove();
      leaving.abort();
      document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }));
      await wait(500);
      seen.push([server.requests, document.querySelector(MENU)]);
    }
    expect(seen[1]).toEqual(seen[0]);
    expect(JSON.stringify(seen[1])).toContain('떠나며');
  });
});

describe('실측일 미정 창', () => {
  const ROWS = [
    { id: 7, customer_name: '<b>가</b>', phone: '', address: null, manager_name: 0, status_label: '접수', is_regional: true, is_self_measurement: true, received_date: '2026-12-01', product: '장 & "롱"', edit_url: '/edit/7?a=1&b=2' },
    { id: 8 },
    { id: 9, status_label: '보류', is_self_measurement: true, edit_url: '' },
  ];
  it.each<[string, object | undefined]>([
    ['여러 줄', { rows: ROWS, total: 3, count: 3 }],
    ['다 못 보임', { rows: ROWS, total: 900, count: 3, truncated: true, display_cap: 3 }],
    ['다 못 보이고 덜 찾음', { rows: ROWS, total: 900, count: 3, truncated: true, display_cap: 3, scan_capped: true }],
    ['덜 찾음', { rows: ROWS, count: 3, scan_capped: true }],
    ['없음', { rows: [], total: 0 }],
    ['없는데 덜 찾음', { rows: [], scan_capped: true }],
    ['빈 자료', {}],
  ])('%s', async (_, data) => {
    const seen = await sameAsOld({ managerFilter: '나비', address: '?mine=0', replies: { [UNDATED]: () => json({ success: true, data }) } }, async (note) => {
      for (const selector of ['#btn-undated-measurement', '[data-undated-q="다른 말"]']) {
        need(document, selector).click();
        note('불러오는 중');
        await wait();
        note('목록');
      }
    });
    expect(seen).toContain('["창","undatedMeasurementModal"]');
    expect(seen).toContain('\\"query\\":{\\"q\\":\\"장 & 롱\\",\\"manager_filter\\":\\"나비\\",\\"mine\\":\\"0\\"}');
  });

  it.each<[string, Reply]>([
    ['401', () => page(401)],
    ['403', () => json({ success: false, error: '막힘' }, 403)],
    ['500', () => page(500)],
    ['200 인 로그인 화면', () => page(200)],
    ['거절 글', () => json({ success: false, error: '검색어가 깁니다' })],
    ['글 없는 거절', () => json({ success: false })],
  ])('불러오지 못하면 까닭을 적고, 다시 열면 지운다: %s', async (_, reply) => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    await sameAsOld({ replies: { [UNDATED]: reply } }, async (note, server) => {
      vi.spyOn(console, 'error').mockImplementation(() => undefined);
      need(document, '#btn-undated-measurement').click();
      await wait();
      note('오류');
      server.on(UNDATED, () => json({ success: true, data: { rows: ROWS, total: 3 } }));
      need(document, '#btn-undated-measurement').click();
      note('다시');
      await wait();
      note('목록');
    });
  });

  it('끊기면 인터넷을 확인하라고 적는다', async () => {
    const server = prepare('new', { replies: { [UNDATED]: () => cut } }, []);
    await open('new', new AbortController().signal);
    need(document, '#btn-undated-measurement').click();
    await wait();
    expect(server.sentTo(UNDATED)[0]?.query).toEqual({ q: '장 & 롱' });
    expect(need(document, '#undated-error').textContent).toBe('실측일 미정 목록을 불러오지 못했습니다. 인터넷 연결을 확인해 주세요.');
    expect(need(document, '#undated-error').className).toBe('');
  });
});

describe('열 때와 펼치기', () => {
  it('펼치는 단추를 누른 것은 줄 바깥으로 나가지 않는다', async () => {
    let outside = 0;
    const count = (): void => { outside += 1; };
    document.addEventListener('click', count);
    await sameAsOld({}, () => { need(document, '.measurement-chevron').click(); });
    document.removeEventListener('click', count);
    expect(outside).toBe(0);
  });

  it('줄을 펼치고 접는다. 사진은 처음 펼칠 때 받는다', async () => {
    await sameAsOld({}, (note) => {
      for (const id of ['1', '1', '1', '2']) {
        const event = new MouseEvent('click', { bubbles: true, cancelable: true });
        need(document, `.measurement-chevron[data-order-id="${id}"] i`).dispatchEvent(event);
        note([id, event.defaultPrevented]);
      }
      need(document, '#detail-3').remove();
      need(document, '.measurement-chevron[data-order-id="3"]').click();
      note('펼칠 줄 없음');
    });
  });

  it.each([
    ['세로', 'overflow-y:auto', [1000, 200, 100, 100]], ['가로', 'overflow-x:scroll', [100, 100, 1000, 200]],
    ['둘 다', 'overflow-x:auto;overflow-y:scroll', [1000, 200, 1000, 200]], ['넘치지 않음', 'overflow-y:auto', [200, 200, 200, 200]],
    ['감춤', 'overflow-y:hidden', [1000, 200, 1000, 200]],
  ])('오늘 날짜가 보이게 굴린다: %s', async (_, style, [tall = 0, high = 0, long = 0, wide = 0]) => {
    const scrolled: unknown[] = [];
    for (const chip of [`data-measurement-date-chip="${TODAY}"`, `id="date-${TODAY}"`]) {
      const before = `<section style="${style}"><div style="overflow-y:auto"><i ${chip}></i></div></section>`;
      const sizes = (['scrollHeight', 'clientHeight', 'scrollWidth', 'clientWidth'] as const).map((name, at) => vi.spyOn(name in Element.prototype ? Element.prototype : HTMLElement.prototype, name, 'get').mockImplementation(function (this: Element) {
        return this.tagName === 'SECTION' ? [tall, high, long, wide][at] ?? 0 : 0;
      }));
      for (const kind of ['old', 'new']) {
        prepare(kind, { before, rects: { section: [10, 20, 200, 200], [`[${chip}]`]: [500, 700, 60, 40] } }, []);
        sizes.forEach((size) => { expect(size).toBeDefined(); });
        await open(kind, new AbortController().signal);
        const { scrollTop, scrollLeft } = need(document, 'section');
        scrolled.push([scrollTop, scrollLeft]);
      }
      vi.restoreAllMocks();
    }
    const down = /y:(auto|scroll)/.test(style) && tall > high ? 700 - 20 - (high - 40) / 2 : 0;
    const right = /x:(auto|scroll)/.test(style) && long > wide ? 500 - 10 - (wide - 60) / 2 : 0;
    expect(scrolled).toEqual(Array(4).fill([down, right]));
  });

  it.each([['?focus_order=2'], ['?focus_order=77'], ['?focus_order=2a'], ['?focus_order='], ['?focus_order=8']])('고치고 돌아온 주문을 보여 준다: %s', async (address) => {
    const table = `${TABLE}<tr class="other" data-order-id="8"><td></td></tr>`;
    const seen = await sameAsOld({ address, table }, async (note) => {
      for (const ms of [279, 1, 2499, 1]) {
        await wait(ms);
        note(ms);
      }
    });
    expect(seen.includes('table-info')).toBe(address === '?focus_order=2' || address === '?focus_order=8');
  });

  it('돌아온 줄이 그사이 없어졌으면 아무 일도 하지 않는다', async () => {
    await sameAsOld({ address: '?focus_order=2' }, async (note) => {
      need(document, 'tr[data-order-id="2"]').remove();
      await wait(400);
      note('뒤');
    });
  });

  it('저장한 줄이 그사이 없어졌으면 굴리지 않는다', async () => {
    const seen = await sameAsOld({ replies: { [SAVE]: ok } }, async (note) => {
      cellOf('1', 'manager').click();
      type('Ga');
      key('Enter');
      await wait();
      need(document, 'tr[data-order-id="1"]').remove();
      await wait(100);
      note('뒤');
    });
    expect(seen).not.toContain('굴림');
  });

  it.each([['표가 비었음', ''], ['손 줄만 있음', '<tr><td>실측이 없습니다</td></tr>']])('%s', async (_, table) => {
    await sameAsOld({ table, manual: [{ id: 'a', manualSeq: 1, afterAnchorOrderId: '1', fields: { customer: '손' } }] }, (note) => { note('그대로'); });
  });

  it('표가 없는 화면에서는 아무것도 부르지 않는다', async () => {
    for (const kind of ['old', 'new']) {
      const server = prepare(kind, {}, []);
      need(document, 'table').remove();
      await open(kind, new AbortController().signal).catch(() => undefined);
      expect(server.requests).toEqual([]);
    }
  });
});
