/** 새 주문 마법사의 켜기 · 단계 · 제품 카드 · 초안 되살리기 · 등록을 옛 스크립트와 새 코드로 같은 화면에서 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldDraft from '../../../static/js/foms/draft.js?raw';
import oldProductItem from '../../../static/js/foms/product-item.js?raw';
import oldScript from '../../../static/js/foms/wizard.js?raw';
import widthScript from '../../../static/js/wdcalculator/spec-width-eval.js?raw';
import step1 from '../../../templates/order_new/wizard/step1_basic.html?raw';
import step2 from '../../../templates/order_new/wizard/step2_products.html?raw';
import step3 from '../../../templates/order_new/wizard/step3_schedule.html?raw';
import step4 from '../../../templates/order_new/wizard/step4_confirm.html?raw';
import shell from '../../../templates/order_new/wizard/wizard_shell.html?raw';
import { nextTurn } from '../support/turn';

interface Answer { status?: number; body?: unknown; broken?: boolean; notJson?: boolean }
interface World {
  /** 서버가 하는 답. 정하지 않으면 저장은 되고 남은 초안은 없다. */
  server?: (method: string, url: string) => Answer | undefined;
  /** 화면에 없는 스크립트. */
  without?: string[];
  firstStep?: string;
  exitHref?: string | null;
  edit?: (html: string) => string;
  agent?: string;
  platform?: string;
  touches?: number;
  /** 칸이 놓인 자리. */
  top?: number;
  size?: number;
  width?: number;
  /** 옛 브라우저처럼 값을 주면 터진다. */
  oldBrowser?: boolean;
  noCaret?: boolean;
  confirms?: boolean;
  loading?: boolean;
  pendingSend?: boolean;
  registerWithPush?: boolean;
}
interface Desk {
  log: unknown[];
  shot: (name: string) => void;
  /** 다른 화면으로 갔다가 돌아온다. 본문은 새것이고 스크립트는 처음부터 다시 돈다. */
  revisit: () => Promise<void>;
  /** 이때부터 보낸 요청은 답을 붙들어 둔다. */
  hold: () => void;
  release: () => Promise<void>;
}

const STEPS: Record<string, string> = {
  step1_basic: step1, step2_products: step2, step3_schedule: step3, step4_confirm: step4,
};
const plain = (html: string) => html
  .replace('{{ current_company().factory2_label }}', '라홈시스템')
  .replace(/\{% for [^%]*%\}.*?\{% endfor %\}/gs, '<option value="홍길동">홍길동</option>')
  .replace(/\{%.*?%\}|\{\{.*?\}\}/gs, '');
const page = shell.replace(/\r\n/g, '\n');
const PAGE = `<div id="foms-wizard-root" data-factory2-label="라홈시스템">${plain(page.slice(page.indexOf('<header'), page.lastIndexOf('</div>\n{% endblock %}'))
  .replace(/\{% include 'order_new\/wizard\/(\w+)\.html' %\}/g, (_all, name: string) => STEPS[name] ?? ''))}</div>`;

const el = <T extends HTMLElement = HTMLInputElement>(selector: string, at = 0) => {
  const found = document.querySelectorAll<T>(selector)[at];
  if (!found) throw new Error(`화면에 ${selector} 이 없다`);
  return found;
};
const click = (selector: string, at = 0) => el(selector, at).click();
const type = (selector: string, value: string, at = 0) => {
  const field = el(selector, at);
  field.value = value;
  field.dispatchEvent(new Event('input', { bubbles: true }));
};
const change = (selector: string, value: string | boolean) => {
  const field = el(selector);
  if (typeof value === 'boolean') field.checked = value; else field.value = value;
  field.dispatchEvent(new Event('change', { bubbles: true }));
};
const wait = async (ms: number) => { await vi.advanceTimersByTimeAsync(ms); await nextTurn(); };
const f = (name: string) => `[data-product-field="${name}"]`;

const undo: (() => void)[] = [];
function put(owner: object, name: string, property: PropertyDescriptor): void {
  const before = Object.getOwnPropertyDescriptor(owner, name);
  Object.defineProperty(owner, name, { configurable: true, ...property });
  undo.push(() => { if (before) Object.defineProperty(owner, name, before); else Reflect.deleteProperty(owner, name); });
}

/** 화면을 떠나도 창과 문서에 남는 듣기를, 다음 견주기에 섞이지 않게 모아 두었다 뗀다. */
function collectListeners(): void {
  for (const target of [window, document]) {
    const add = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((name: string, listener: unknown, options?: unknown) => {
      add(name, listener as EventListener, options as AddEventListenerOptions);
      undo.push(() => target.removeEventListener(name, listener as EventListener));
    });
  }
}

const OWN = ['fomsHub', 'FomsDraftClient', 'fomsProductItem', 'fomsWizardDraftClient', 'FomsWizardMergeDraftPayload',
  'FomsWizardSubmitOnly', 'evalSpecWidthMm', 'FomsWizardAttachments', 'FomsVoiceInput', 'Alpine', 'fomsShowToast',
  'FomsWizardHasPendingSend', 'FomsWizardRegisterWithPush'];

function fakeScripts(world: World, log: unknown[], errors: { errors: unknown }): void {
  const saves = (save: () => void) => { log.push('첨부가 저장을 부름'); save(); };
  const given: Record<string, unknown> = {
    FomsWizardAttachments: {
      bindAll: (root: Element, key: string, save: () => void) => { log.push(['첨부 모두 묶음', root.id, key]); saves(save); },
      readAttachments: () => [],
      resetCard: (card: Element) => { log.push(['첨부 비움', card.getAttribute('data-product-index')]); },
      bindCard: (card: Element, key: string, save: () => void) => {
        log.push(['첨부 묶음', card.getAttribute('data-product-index'), key, card.isConnected]); saves(save);
      },
      applyAttachments: (card: Element, list: unknown) => { log.push(['첨부 채움', card.getAttribute('data-product-index'), list]); },
    },
    FomsVoiceInput: {
      attachWizard: (scope: Element) => {
        const free = scope.querySelectorAll('textarea:not([data-foms-voice-bound])');
        log.push(['마이크', free.length]);
        free.forEach((field) => {
          field.setAttribute('data-foms-voice-bound', '1');
          field.insertAdjacentHTML('afterend', '<button type="button" class="foms-voice-btn">마이크</button>');
        });
      },
    },
    Alpine: { $data: () => errors },
    fomsShowToast: (text: string) => { log.push(['알림', text]); },
    FomsWizardHasPendingSend: () => world.pendingSend ?? false,
  };
  if (world.registerWithPush) given.FomsWizardRegisterWithPush = () => { log.push('실측방에 알리고 등록'); };
  for (const [name, value] of Object.entries(given)) if (!world.without?.includes(name)) Reflect.set(window, name, value);
}

function fakeBrowser(world: World, log: unknown[]): void {
  const size = world.size ?? 40;
  put(navigator, 'userAgent', { value: world.agent ?? 'Android' });
  put(navigator, 'platform', { value: world.platform ?? 'Linux' });
  put(navigator, 'maxTouchPoints', { value: world.touches ?? 5 });
  put(HTMLElement.prototype, 'offsetParent', {
    get(this: HTMLElement) {
      const panel = this.closest('[data-wizard-step]');
      const folded = this.closest('.foms-product-item__body')?.closest('.foms-product-item--collapsed');
      return (panel && !panel.classList.contains('is-active')) || folded ? null : document.body;
    },
  });
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(() => new DOMRect(0, world.top ?? 10, world.width ?? size, size));
  put(Element.prototype, 'scrollIntoView', {
    value: function moved(this: Element, how?: unknown) {
      log.push(['보이게 옮김', this.id || this.getAttribute('data-product-field'), how]);
      if (world.oldBrowser && how) throw new TypeError('모르는 값');
    },
  });
  const focus = HTMLElement.prototype.focus;
  put(HTMLElement.prototype, 'focus', {
    value: function focused(this: HTMLElement, how?: FocusOptions) {
      log.push(['커서 둠', this.id || this.getAttribute('data-product-field'), how]);
      if (world.oldBrowser && how) throw new TypeError('모르는 값');
      focus.call(this);
    },
  });
  for (const kind of [HTMLInputElement, HTMLTextAreaElement]) {
    put(kind.prototype, 'setSelectionRange', {
      value: function caret(this: HTMLElement, from: number, to: number) {
        log.push(['커서 자리', from, to]);
        if (world.noCaret) throw new Error('자리를 정할 수 없다');
      },
    });
  }
  put(window, 'alert', { value: (text: string) => { log.push(['창', text]); } });
  put(window, 'confirm', { value: (text: string) => { log.push(['물음', text]); return world.confirms ?? true; } });
  vi.spyOn(window.location, 'replace').mockImplementation((to) => { log.push(['기록 없이 옮김', String(to)]); });
  vi.spyOn(window.location, 'href', 'set').mockImplementation((to) => { log.push(['옮김', to]); });
}

function fakeServer(world: World, log: unknown[], waiting: { gate: Promise<void> | null }): void {
  let saved = 0;
  vi.stubGlobal('fetch', async (url: string, options: RequestInit = {}) => {
    const method = options.method ?? 'GET';
    log.push(['요청', method, url, options.headers ?? null, options.body ? JSON.parse(String(options.body)) : null]);
    const usual: Answer = method === 'GET' ? { body: { success: true, draft: null } }
      : { body: { success: true, updated_at: `저장 ${saved += 1}` } };
    const answer = world.server?.(method, url) ?? usual;
    if (waiting.gate) await waiting.gate;
    if (answer.broken) throw new TypeError('끊겼다');
    return new Response(answer.notJson ? '<html>' : JSON.stringify(answer.body), { status: answer.status ?? 200 });
  });
}

const play = (script: string) => { new Function(script)(); };

async function load(kind: 'old' | 'new', world: World): Promise<void> {
  if (!world.without?.includes('FomsDraftClient')) play(oldDraft);
  if (!world.without?.includes('fomsProductItem')) play(oldProductItem);
  if (!world.without?.includes('evalSpecWidthMm')) play(widthScript);
  if (kind === 'old') { play(oldScript); return; }
  vi.resetModules();
  const { startWizard } = await import('../../../frontend/order_new/wizard/start');
  startWizard();
}

function clean(): void {
  vi.clearAllTimers();
  vi.useRealTimers();
  undo.splice(0).reverse().forEach((step) => step());
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  for (const name of OWN) Reflect.deleteProperty(window, name);
  document.body.innerHTML = '';
}

function draw(world: World): void {
  document.body.innerHTML = world.edit ? world.edit(PAGE) : PAGE;
  const root = document.getElementById('foms-wizard-root');
  root?.setAttribute('data-draft-key', '초안-1');
  root?.setAttribute('data-initial-step', world.firstStep ?? '1');
  if (world.exitHref !== null) root?.setAttribute('data-exit-href', world.exitHref ?? ' /erp/list ');
}

async function run(kind: 'old' | 'new', step: (desk: Desk) => unknown, world: World): Promise<unknown[]> {
  const log: unknown[] = [];
  const errors: { errors: unknown } = { errors: { phone: '전' } };
  const waiting: { gate: Promise<void> | null } = { gate: null };
  let open = () => {};
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: new Date('2026-03-05T09:00:00') });
  try {
    for (const name of OWN) Reflect.deleteProperty(window, name);
    collectListeners();
    fakeBrowser(world, log);
    fakeScripts(world, log, errors);
    fakeServer(world, log, waiting);
    draw(world);
    if (world.loading) put(document, 'readyState', { value: 'loading' });
    await load(kind, world);
    await nextTurn();
    await step({
      log,
      shot: (name) => log.push({
        name, html: document.body.innerHTML, errors: JSON.stringify(errors),
        cursor: document.activeElement?.id || document.activeElement?.getAttribute('data-product-field'),
        cells: [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')]
          .map((cell) => [cell.id || cell.dataset.productField, cell.value, cell.checked]),
      }),
      revisit: async () => { draw(world); await load(kind, world); await nextTurn(); },
      hold: () => { waiting.gate = new Promise((done) => { open = done; }); },
      release: async () => { open(); waiting.gate = null; await nextTurn(); await nextTurn(); },
    });
    await wait(3000);
    return log;
  } finally {
    clean();
  }
}

async function same(step: (desk: Desk) => unknown, world: World = {}): Promise<unknown[]> {
  const before = await run('old', step, world);
  const after = await run('new', step, world);
  expect(after).toEqual(before);
  return after;
}
/** 견준 기록을 더 볼 것이 없을 때 쓴다. */
const alike = async (step: (desk: Desk) => unknown, world: World = {}): Promise<void> => { await same(step, world); };
/** 기록에서 그 이름으로 시작하는 것만 고른다. */
const only = (log: unknown[], name: string) => log.filter((line) => Array.isArray(line) && line[0] === name) as unknown[][];

function fillBasics(): void {
  type('#wiz-customer-name', '홍길동'); type('#wiz-phone', '010-0000-0000'); type('#wiz-orderer', '가나'); type('#wiz-address', '서울');
  type('#wiz-received-date', '2026-03-05');
  type(f('product_name'), '붙박이장'); type('#wiz-measurement-date', '2026-03-06'); type('#wiz-construction-date', '2026-03-09');
}
const next = () => click('#foms-wizard-next');
const toLast = () => { fillBasics(); next(); next(); next(); };

const REMOTE = {
  updated_at: '서버 5',
  payload: {
    step: 2,
    data: {
      customer_name: '이영희', phone: '010-1111-2222', deposit: '50000',
      items: [
        { product_name: '신발장', price: '300000', spec_rows: [{ spec_width: '900+100', spec_depth: '350' }, { spec_width: '1' }], attachments: [{ tmp_key: 'a' }] },
        { product_name: '', price: '없음' },
        { product_name: '책장', color: '흰색', spec_rows: [] },
      ],
    },
  },
};
const withDraft = (draft: unknown): World['server'] => (method) => (method === 'GET' ? { body: { success: true, draft } } : undefined);
/** 첫 저장만 부딪힌다. */
const conflicting = (current: unknown): World['server'] => {
  const state = { asked: 0 };
  return (method) => {
    if (method === 'GET') { state.asked = 0; return undefined; }
    state.asked += 1;
    return state.asked === 1 ? { status: 409, body: { success: false, current } } : undefined;
  };
};

afterEach(() => { vi.useRealTimers(); });

describe('켜기', () => {
  it('첫 화면이 같다', async () => {
    const log = await same(({ shot }) => { shot('처음'); });
    expect(only(log, '커서 둠').length).toBe(1);
    expect(only(log, '요청').map((line) => line[1])).toContain('GET');
  });

  it.each(['3', '4', '0', '-2', '9', '글', ''])('처음 단계가 %s 일 때', (firstStep) => alike(({ shot }) => { shot('처음'); next(); shot('다음'); }, { firstStep }));

  it.each([
    { agent: 'iPhone' }, { agent: 'iPad' }, { platform: 'MacIntel', touches: 5 }, { platform: 'MacIntel', touches: 0 }, { platform: 'MacIntel', touches: 1 },
  ])('기기에 따라 첫 커서를 둔다 %o', (world) => alike(({ shot }) => { shot('처음'); fillBasics(); next(); shot('다음'); }, world));

  it('화면을 다 읽기 전이면 기다린다', async () => {
    await same(({ shot }) => { shot('전'); document.dispatchEvent(new Event('DOMContentLoaded')); shot('뒤'); }, { loading: true });
  });

  it.each([
    ['FomsDraftClient'], ['FomsWizardAttachments'], ['fomsProductItem'], ['FomsVoiceInput'], ['evalSpecWidthMm'], ['Alpine'], ['fomsShowToast'],
    ['FomsWizardHasPendingSend'],
  ])('%s 스크립트가 없을 때', (name) => alike(async ({ shot }) => {
    shot('처음'); next(); click('#foms-wizard-add-product'); type(f('spec_width'), '1+2'); click('[data-spec-add]'); click('#foms-wizard-close');
    await wait(1500); shot('뒤');
  }, { without: [name] }));

  it('마법사가 없는 화면', () => alike(({ shot }) => { shot('처음'); }, { edit: () => '<p>다른 화면</p>' }));

  it('있으면 좋은 자리가 빠진 화면', () => alike(async ({ shot }) => { shot('처음'); type('#wiz-customer-name', '홍길동'); next(); await wait(1500); shot('뒤'); }, {
    server: withDraft(REMOTE),
    edit: (html) => {
      const box = document.createElement('div');
      box.innerHTML = html;
      for (const one of ['#foms-wizard-counter', '#foms-wizard-recover', '#foms-wizard-conflict', '#foms-wizard-close',
        '#foms-wizard-add-product', '#wiz-flag-regional', '#wiz-regional-construction-type', '#foms-wizard-products']) {
        box.querySelector(one)?.remove();
      }
      return box.innerHTML;
    },
  }));

  it('옛 스크립트가 쓰는 이름을 내놓는다', async () => {
    await same(({ log }) => {
      const client: unknown = Reflect.get(window, 'fomsWizardDraftClient');
      const merge = Reflect.get(window, 'FomsWizardMergeDraftPayload') as (mine: unknown, theirs: unknown) => unknown;
      log.push(client instanceof (Reflect.get(window, 'FomsDraftClient') as new () => object), typeof Reflect.get(window, 'FomsWizardSubmitOnly'));
      log.push(merge({ step: 1, data: { customer_name: '홍길동' } }, REMOTE.payload));
    });
  });
});

describe('단계 넘기기', () => {
  it('앞뒤로 넘기고 고치기 단추로 돌아간다', async () => {
    const log = await same(async ({ shot }) => {
      next(); shot('빈칸 알림');
      fillBasics(); (document.activeElement as HTMLElement | null)?.blur();
      next(); shot('2단계'); next(); shot('3단계'); next(); shot('4단계');
      click('#foms-wizard-prev'); shot('다시 3단계');
      document.querySelectorAll<HTMLElement>('[data-wizard-goto]').forEach((button) => { button.click(); shot(`고치기 ${button.dataset.wizardGoto}`); });
      const button = el<HTMLElement>('[data-wizard-goto]');
      for (const step of ['0', '5', '글', '', '4', '1']) { button.setAttribute('data-wizard-goto', step); button.click(); shot(`고치기 ${step}`); }
      button.removeAttribute('data-wizard-goto'); button.click();
      el('#foms-wizard-prev').disabled = false; click('#foms-wizard-prev'); shot('더 못 감');
      await wait(1000);
    });
    expect(only(log, '알림').length).toBe(1);
    expect(only(log, '커서 둠').length).toBeGreaterThan(3);
  });

  it.each([{ top: -5 }, { top: 5000 }, { size: 1 }, { size: 2 }, { width: 1 }, { oldBrowser: true, top: 5000 }, { noCaret: true }])('첫 칸의 자리 %o', (world) => alike(({ shot }) => {
    fillBasics(); shot('처음'); (document.activeElement as HTMLElement | null)?.blur(); next(); shot('다음');
  }, world));

  it('커서를 두지 않을 칸은 건너뛴다', () => alike(({ shot }) => {
    fillBasics();
    const first = [...el<HTMLElement>('[data-wizard-step="2"]').querySelectorAll<HTMLInputElement>('input, textarea')];
    const change2 = [
      (one: HTMLInputElement) => { one.disabled = true; }, (one: HTMLInputElement) => { one.readOnly = true; },
      (one: HTMLInputElement) => { one.setAttribute('tabindex', '-1'); }, (one: HTMLInputElement) => { one.hidden = true; },
    ];
    change2.forEach((edit, at) => {
      const one = first[at];
      if (one) edit(one);
      click('[data-wizard-goto="1"]'); (document.activeElement as HTMLElement | null)?.blur(); next(); shot(`건너뜀 ${at}`);
    });
  }));

  it('직원이 둔 커서는 옮기지 않고, 단추에 있던 커서는 옮긴다', () => alike(({ shot }) => {
    fillBasics(); next();
    document.body.insertAdjacentHTML('beforeend', '<input id="밖">');
    el('#wiz-customer-name').focus(); el('[data-wizard-step="2"]').insertAdjacentHTML('beforeend', '<input id="안">');
    el('#안').focus(); click('[data-wizard-goto="2"]'); shot('그대로');
    el('#foms-wizard-next').focus(); click('[data-wizard-goto="2"]'); shot('옮김');
    el('#밖').focus(); click('[data-wizard-goto="2"]'); shot('밖에서');
  }));

  it('카드가 모두 접혀 있으면 펼친다', () => alike(({ shot }) => {
    fillBasics(); click('#foms-wizard-add-product');
    const fold = () => document.querySelectorAll('[data-product-index]').forEach((card) => card.classList.add('foms-product-item--collapsed'));
    fold(); (document.activeElement as HTMLElement | null)?.blur(); next(); shot('빈 카드');
    type(f('product_name'), '책장', 1); fold(); (document.activeElement as HTMLElement | null)?.blur(); click('[data-wizard-goto="2"]'); shot('첫 카드');
  }));

  it('요약에서는 다른 단계의 접힌 빈 카드를 펼치지 않는다', () => alike(({ shot }) => {
    fillBasics(); next(); next(); type(f('product_name'), '');
    document.querySelectorAll('[data-wizard-step="4"] :is(input, select, textarea)').forEach((field) => field.remove());
    el('[data-product-index]').classList.add('foms-product-item--collapsed'); next(); shot('요약');
  }));

  it('충돌을 묻는 창이 떠 있으면 커서를 보내지 않는다', () => alike(({ shot }) => {
    fillBasics(); (document.activeElement as HTMLElement | null)?.blur();
    el<HTMLElement>('#foms-wizard-conflict').classList.add('is-open'); next(); shot('다음');
  }));

  it('주문 구분을 고르면 딸린 칸이 열리고 저장된다', async () => {
    const log = await same(async ({ shot }) => {
      change('#wiz-flag-regional', true); shot('지방'); await wait(1000);
      change('#wiz-regional-construction-type', ''); shot('구분 없음'); await wait(1000);
      change('#wiz-regional-construction-type', el<HTMLSelectElement>('#wiz-regional-construction-type').options[1]?.value ?? ''); shot('구분'); await wait(1000);
      change('#wiz-flag-urgent', true); shot('긴급'); await wait(1000);
    });
    expect(only(log, '요청').filter((line) => line[1] === 'PUT').length).toBe(4);
  });
});

describe('제품 카드', () => {
  it('더하고 적고 지운다', async () => {
    const log = await same(async ({ shot }) => {
      fillBasics(); next(); type(f('price'), '1500000'); type(f('spec_width'), '900+100');
      click('[data-spec-add]'); shot('줄 더함'); type(f('spec_width'), '200', 1);
      click('#foms-wizard-add-product'); shot('카드 더함'); await wait(60); shot('커서'); await wait(1000);
      type(f('product_name'), '', 0); type(f('product_name'), '책장', 1); shot('하나만 참'); type(f('product_name'), '장', 0); shot('모두 참');
      type(f('price'), '20000', 1); shot('셈');
      click('#foms-wizard-add-product'); await wait(1100); shot('셋');
      click('[data-foms-product-remove]', 2); shot('이름 없는 것 지움'); await wait(1000);
      click('[data-foms-product-remove]', 0); shot('이름 있는 것 지움'); await wait(1000);
      const button = el<HTMLElement>('[data-foms-product-remove]'); button.hidden = false; button.click(); shot('마지막은 남음');
    });
    expect(only(log, '물음').map((line) => line[1])).toEqual(['제품 3 항목을 삭제할까요?', '장 항목을 삭제할까요?']);
  });

  it('빈 카드가 하나라도 남으면 제품명 알림을 지우지 않는다', () => alike(({ shot }) => {
    click('#foms-wizard-add-product'); type(f('product_name'), '붙박이장'); shot('하나 남음'); type(f('product_name'), '책장', 1); shot('다 참');
  }));

  it('이미 적힌 금액은 켜면서 더해 둔다', () => alike(({ shot }) => { shot('처음'); }, {
    edit: (html) => html.replace('data-product-field="price"', 'data-product-field="price" value="300000"'),
  }));

  it('지우기를 그만두면 그대로다', () => alike(async ({ shot }) => {
    click('#foms-wizard-add-product'); await wait(2000); click('[data-foms-product-remove]', 1); shot('그대로'); await wait(2000);
  }, { confirms: false }));

  it('지우기를 누르면 카드의 접고 펴기까지 번지지 않는다', () => alike(({ log }) => {
    click('#foms-wizard-add-product');
    const spread = () => { log.push('번짐'); };
    document.body.addEventListener('click', spread);
    const pressed = new MouseEvent('click', { bubbles: true, cancelable: true });
    el('[data-foms-product-remove]', 1).dispatchEvent(pressed);
    document.body.removeEventListener('click', spread);
    log.push(pressed.defaultPrevented);
  }));

  it('규격 줄을 지우고 마지막 하나는 단추를 숨긴다', () => alike(async ({ shot }) => {
    click('[data-spec-add]'); click('[data-spec-add]'); await wait(1000); shot('셋');
    click('[data-spec-del]', 1); shot('둘'); await wait(1000); click('[data-spec-del]'); shot('하나'); await wait(1000);
  }));

  it('카드 밖의 규격 단추', () => alike(async ({ shot }) => {
    el('#foms-wizard-root').insertAdjacentHTML('beforeend', '<button data-spec-add id="밖더함"></button><button data-spec-del id="밖지움"></button><button data-foms-product-remove id="밖카드"></button>');
    click('#밖더함'); await wait(1100); click('#밖지움'); await wait(1100); click('#밖카드'); await wait(1100); shot('그대로');
  }));

  it.each(['5700', '5700 ', '5 700', '57OO', '5,700', '5700(2402+1864+1638)', '4120+4121+2354', '가로', '', '  ', '0', '1.5+2'])('가로에 "%s" 를 적으면', (width) => alike(({ shot }) => {
    type(f('spec_width'), '가로'); type(f('spec_width'), width); shot('미리보기'); click('[data-spec-add]'); shot('베낀 줄');
  }));

  it('베낀 카드는 처음 모습이고 마이크는 하나씩 다시 단다', () => alike(async ({ shot }) => {
    const voice = Reflect.get(window, 'FomsVoiceInput') as { attachWizard: (scope: Element) => void };
    voice.attachWizard(el('#foms-wizard-root'));
    type(f('color'), '흰색'); type(f('extra_input'), '메모'); type(f('spec_width'), '글'); type(f('price'), '1000');
    click('[data-spec-add]'); click('[data-spec-add]'); click('#foms-wizard-add-product'); await wait(100); shot('베낌');
    type(f('price'), '2000', 1); el(f('price'), 1).dispatchEvent(new Event('blur')); shot('값'); await wait(1000);
  }));

  it('부드럽게 옮기지 못하는 브라우저에서도 카드를 더한다', () => alike(async ({ shot }) => {
    click('#foms-wizard-add-product'); await wait(100); shot('더함');
  }, { oldBrowser: true }));

  it('제품명 칸이나 담을 자리가 없을 때', () => alike(async ({ shot }) => {
    el(f('product_name')).remove(); click('#foms-wizard-add-product'); await wait(1100); shot('이름 칸 없음');
    el('#foms-wizard-products').innerHTML = ''; click('#foms-wizard-add-product'); await wait(1100); shot('카드 없음');
    el('#foms-wizard-products').remove(); click('#foms-wizard-add-product'); await wait(1100); shot('자리 없음');
  }));
});

describe('남아 있던 초안', () => {
  it.each([
    REMOTE, { ...REMOTE, kept: 7 }, { updated_at: '서버 5' }, { payload: {} }, { payload: { step: 9, data: {} }, updated_at: null },
    { payload: { data: { items: [], customer_name: '김철수' } } },
  ])('되살린다 %#', async (draft) => {
    const log = await same(async ({ shot }) => {
      shot('띠'); type('#wiz-address', '적던 글'); click('#foms-wizard-recover-btn'); shot('되살림'); await wait(1500);
      click('#foms-wizard-prev'); shot('이전'); await wait(1500);
    }, { server: withDraft(draft) });
    if (draft === REMOTE) expect(JSON.stringify(log)).toContain('이영희');
  });

  it('띠가 떠 있을 때 다른 화면으로 갔다가 돌아온다', () => alike(async ({ shot, revisit }) => {
    shot('띠'); await revisit(); shot('다시 띠'); click('#foms-wizard-recover-btn'); shot('되살림'); await wait(1500);
  }, { server: withDraft(REMOTE) }));

  it('답이 늦게 오면 이미 떠난 화면을 건드리지 않는다', () => alike(async ({ shot, hold, release, revisit }) => {
    hold(); await revisit(); shot('기다림'); await revisit(); shot('또 기다림'); await release(); shot('답');
    click('#foms-wizard-recover-btn'); shot('되살림'); await wait(1500);
  }, { server: withDraft(REMOTE) }));

  it('초안을 읽지 못하면 띠가 없다', () => alike(({ shot }) => { click('#foms-wizard-recover-btn'); shot('없음'); }, { server: () => ({ broken: true }) }));
});

describe('다른 기기와 부딪힘', () => {
  const choose = (choice: string) => async ({ shot }: Desk) => {
    fillBasics(); await wait(1000); shot('물음'); click('.foms-wizard__conflict-panel'); shot('빈 곳');
    click(`[data-conflict="${choice}"]`); await nextTurn(); shot('고름'); await wait(1500);
    click('#foms-wizard-prev'); type('#wiz-address', '부산'); await wait(1500); shot('이어 적음');
  };
  const currents = [REMOTE, { payload: { data: { customer_name: '김철수' } } }, { updated_at: '서버 6' }, { payload: null, updated_at: '서버 7' }, undefined];
  for (const choice of ['mine', 'remote', 'merge', 'dismiss']) {
    it.each(currents)(`${choice} 를 고른다 %#`, async (current) => {
      const log = await same(choose(choice), { server: conflicting(current) });
      expect(only(log, '요청').filter((line) => line[1] === 'PUT').length).toBeGreaterThan(1);
    });
  }

  it('창이 떠 있을 때 다른 화면으로 갔다가 돌아온다', () => alike(async ({ shot, revisit }) => {
    fillBasics(); await wait(1000); shot('물음'); await revisit(); shot('돌아옴'); type('#wiz-address', '부산'); await wait(1500); shot('저장');
  }, { server: conflicting(REMOTE) }));
});

describe('저장이 끝나기 전에 옮기기', () => {
  it('저장이 가는 동안 갔다가 돌아와 같은 칸을 고친다', async () => {
    const log = await same(async ({ shot, hold, release, revisit }) => {
      hold(); type('#wiz-customer-name', '홍길동'); await wait(1000);
      window.dispatchEvent(new Event('pagehide')); await revisit(); type('#wiz-customer-name', '김철수'); await wait(1000); shot('기다림');
      await release(); shot('답'); await wait(1500); type('#wiz-customer-name', '이영희'); await wait(1500); shot('끝');
    });
    expect(only(log, '요청').filter((line) => line[1] === 'PUT').length).toBeGreaterThan(2);
  });

  it('끊긴 채 고치고 돌아온 뒤 이어진다', () => alike(async ({ shot, revisit }) => {
    put(navigator, 'onLine', { value: false });
    type('#wiz-customer-name', '홍길동'); await wait(1000); shot('끊김'); window.dispatchEvent(new Event('pagehide'));
    await revisit(); type('#wiz-customer-name', '김철수'); await wait(1000); shot('돌아옴');
    put(navigator, 'onLine', { value: true }); window.dispatchEvent(new Event('online')); await nextTurn(); shot('이어짐');
  }, { server: (method) => (method === 'PUT' && !navigator.onLine ? { broken: true } : undefined) }));

  it('돌아온 화면에서 모든 단추가 한 번씩만 듣는다', () => alike(async ({ shot, revisit }) => {
    await revisit(); await revisit(); fillBasics(); next(); shot('2단계');
    click('#foms-wizard-add-product'); await wait(1500); click('[data-spec-add]'); shot('더함'); await wait(1500);
    click('[data-foms-product-remove]', 1); click('#foms-wizard-prev'); shot('이전'); click('#foms-wizard-close'); await wait(1500);
  }));
});

describe('등록과 나가기', () => {
  const submit = (answer: Answer): World => ({ server: (_method, url) => (url.endsWith('/submit') ? answer : undefined) });
  it.each<Answer>([
    { body: { success: true, order_id: 1 } }, { status: 400, body: { success: false, error: 'VALIDATION' } },
    { status: 500, body: { success: false } }, { body: null }, { broken: true }, { notJson: true },
  ])('답에 따라 알리고 단추를 푼다 %o', async (answer) => {
    const log = await same(async ({ shot, hold, release }) => {
      toLast(); await wait(1500); hold(); next(); next(); shot('보내는 중'); await release(); shot('답'); next(); await nextTurn(); shot('다시');
    }, submit(answer));
    expect(only(log, '요청').some((line) => String(line[2]).endsWith('/submit'))).toBe(true);
  });

  it.each([null, '', '  ', '/다른'])('나갈 주소가 %o 일 때', (exitHref) => alike(async () => {
    toLast(); next(); await nextTurn(); click('#foms-wizard-close'); await wait(100);
  }, { ...submit({ body: { success: true } }), exitHref }));

  it('실측방에 알리는 스크립트가 있으면 맡긴다', async () => {
    const log = await same(async () => { toLast(); next(); await nextTurn(); }, { registerWithPush: true });
    expect(log).toContain('실측방에 알리고 등록');
  });

  it('비상 등록은 빠진 칸을 알리고, 다 찼으면 등록한다', async () => {
    const log = await same(async ({ shot }) => {
      const submitOnly = () => (Reflect.get(window, 'FomsWizardSubmitOnly') as () => void)();
      submitOnly(); shot('빈칸'); toLast(); submitOnly(); shot('보내는 중'); await nextTurn(); shot('끝');
      el('#foms-wizard-next').remove(); submitOnly(); await nextTurn();
    }, { registerWithPush: true, ...submit({ body: { success: true } }) });
    expect(only(log, '기록 없이 옮김').length).toBeGreaterThan(0);
  });

  it.each([
    { pendingSend: true, confirms: true }, { pendingSend: true, confirms: false }, { pendingSend: false },
    { server: () => ({ broken: true }) },
  ])('닫기 %#', (world) => alike(async ({ log, hold, release }) => {
    type('#wiz-customer-name', '홍길동'); hold(); click('#foms-wizard-close');
    el('#foms-wizard-root').setAttribute('data-exit-href', '/나중'); await nextTurn(); log.push('답 전'); await release();
  }, world));
});
