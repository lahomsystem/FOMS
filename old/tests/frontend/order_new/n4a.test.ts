/** 새 주문 마법사의 모으기 · 합치기 · 채우기 · 확인 · 요약 · 금액을 옛 함수와 새 함수로 같은 화면에서 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { html } from '../../../frontend/shell/html';
import oldScript from '../../../static/js/foms/wizard.js?raw';
import step1 from '../../../templates/order_new/wizard/step1_basic.html?raw';
import step2 from '../../../templates/order_new/wizard/step2_products.html?raw';
import step3 from '../../../templates/order_new/wizard/step3_schedule.html?raw';
import step4 from '../../../templates/order_new/wizard/step4_confirm.html?raw';

const NAMES = [
  'collectBasic', 'collectSchedule', 'collectPayment', 'collectFlags', 'collectProducts', 'readValue', 'readChecked',
  'mergeDraftPayload', 'buildPayload', 'syncFlagFieldVisibility', 'applyPayload', 'applyAlpineErrors', 'clearAlpineErrors',
  'validateStep', 'renderSummary', 'esc', 'parseAmount', 'formatDepositDisplay', 'buildWizardTotals', 'recalcWizardAmounts',
  'bindWizardDepositInput', 'bindWizardPriceInputs',
] as const;
type Parts = Record<(typeof NAMES)[number], (...given: unknown[]) => unknown>;

interface Desk {
  parts: Parts;
  root: HTMLElement;
  log: unknown[];
  shot: (name: string) => void;
  /** 본문만 새것으로 바꾼다. 스크립트가 들고 있는 것은 그대로다. */
  swap: () => void;
  save: () => void;
}
interface World {
  /** 첨부 스크립트가 없는 화면. */
  noAttachments?: boolean;
  alpine?: 'none' | 'noErrors' | 'nullErrors';
  /** 부드럽게 옮기지 못하는 브라우저. */
  oldScroll?: boolean;
  /** 커서를 둘 수 없는 칸. */
  noCaret?: boolean;
  html?: string;
}

const plain = (html: string) => html
  .replace('{{ current_company().factory2_label }}', '라홈시스템')
  .replace(/\{% for [^%]*%\}.*?\{% endfor %\}/gs, '<option value="홍길동">홍길동</option><option value="김철수">김철수</option>')
  .replace(/\{%.*?%\}|\{\{.*?\}\}/gs, '');
/** 화면에는 없지만 문서에 칸이 있는 것도 견주게 제품 카드에 넣는다. */
const EXTRA = ['measurement_date', 'construction_date'].map((name) => `<input data-product-field="${name}">`).join('');
const PAGE = `<div id="foms-wizard-root" data-factory2-label="라홈시스템">${[step1, step2, step3, step4]
  .map(plain).join('').replace(/(<div class="[^"]*foms-wizard__product-card"[^>]*>)/, `$1${EXTRA}`)}</div>`;

const el = <T extends HTMLElement = HTMLInputElement>(selector: string, at = 0) =>
  document.querySelectorAll<T>(selector)[at]!; // 시험이 그려 둔 칸이다
const put = (selector: string, value: string, at = 0) => { el(selector, at).value = value; };
const check = (selector: string, on = true) => { el(selector).checked = on; };
const price = '[data-product-field="price"]';
const deposit = '#wiz-deposit-amount';

function oldParts(): Parts {
  let found: Parts | undefined;
  const HOOK = 'window.FomsWizardMergeDraftPayload = mergeDraftPayload;';
  expect(oldScript).toContain(HOOK);
  document.body.innerHTML = '';
  new Function('give', oldScript.replace(HOOK, `give({ ${NAMES.join(', ')} });`))((parts: Parts) => { found = parts; });
  if (!found) throw new Error('옛 함수를 못 꺼냈다');
  return found;
}

async function newParts(): Promise<Parts> {
  vi.resetModules();
  const files = await Promise.all([
    import('../../../frontend/order_new/wizard/collect'), import('../../../frontend/order_new/wizard/merge'),
    import('../../../frontend/order_new/wizard/fill'), import('../../../frontend/order_new/wizard/check'),
    import('../../../frontend/order_new/wizard/summary'), import('../../../frontend/order_new/wizard/amounts'),
  ]);
  // 새 코드에는 글자를 바꾸는 함수가 따로 없다. 화면 글을 만드는 html 이 바꾼다.
  return Object.assign({ esc: (value: string | null) => html`${value}`.text }, ...files) as Parts;
}

function fakes(world: World, log: unknown[], errors: { errors?: unknown }): void {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'setTimeout', 'clearTimeout'] });
  for (const name of ['fomsHub', 'FomsWizardAttachments', 'Alpine']) Reflect.deleteProperty(window, name);
  if (!world.noAttachments) {
    Reflect.set(window, 'FomsWizardAttachments', {
      readAttachments: (card: Element) => (card.getAttribute('data-product-index') === '0'
        ? [{ tmp_key: 'a1', filename: '도면.png' }] : []),
      resetCard: () => { log.push('첨부 비움'); },
      bindCard: () => { log.push('첨부 묶음'); },
      applyAttachments: (_card: Element, list: unknown) => { log.push(['첨부 채움', list]); },
    });
  }
  if (world.alpine !== 'none') Reflect.set(window, 'Alpine', { $data: (root: Element) => { log.push(['알파인', root.id]); return errors; } });
  Element.prototype.scrollIntoView = function scrolled(how?: unknown) {
    log.push(['보이게 옮김', this.id || this.className, how]);
    if (world.oldScroll && how) throw new TypeError('모르는 값');
  };
  const real = HTMLInputElement.prototype.setSelectionRange;
  vi.spyOn(HTMLInputElement.prototype, 'setSelectionRange').mockImplementation(function moved(this: HTMLInputElement, from, to) {
    log.push(['커서', this.id || this.dataset.productField, from, to]);
    if (world.noCaret) throw new Error('커서를 둘 수 없다');
    real.call(this, from, to);
  });
}

async function run(kind: 'old' | 'new', step: (desk: Desk) => unknown, world: World) {
  const parts = kind === 'old' ? oldParts() : await newParts();
  const log: unknown[] = [];
  const errors: { errors?: unknown } = world.alpine === 'noErrors' ? {} : { errors: world.alpine === 'nullErrors' ? null : { phone: '전' } };
  fakes(world, log, errors);
  const draw = () => {
    document.body.innerHTML = world.html ?? PAGE;
    document.body.firstElementChild?.addEventListener('change', (event) => { log.push(['바뀜', (event.target as Element).id]); });
  };
  draw();
  await step({
    parts, log,
    get root() { return el<HTMLElement>('#foms-wizard-root'); },
    save: () => { log.push('저장'); },
    swap: draw,
    shot: (name) => {
      const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')];
      log.push({
        name, html: document.body.innerHTML, errors: JSON.stringify(errors),
        cells: cells.map((cell) => [cell.id || cell.dataset.productField, cell.value, cell.checked]),
      });
    },
  });
  vi.runAllTimers();
  vi.restoreAllMocks();
  vi.useRealTimers();
  return log;
}

async function same(step: (desk: Desk) => unknown, world: World = {}) {
  const before = await run('old', step, world);
  const after = await run('new', step, world);
  expect(after).toEqual(before);
  expect(after.length).toBeGreaterThan(0);
  return after;
}

function fillAll(): void {
  put('#wiz-customer-name', ' 홍길동 '); put('#wiz-phone', '010-0000-0000'); put('#wiz-orderer', '가나<가구>');
  put('#wiz-address', '서울 "어디"'); put('#wiz-received-date', '2026-03-05');
  put('#wiz-measurement-date', '2026-03-06'); put('#wiz-measurement-time', '10:00');
  put('#wiz-construction-date', '2026-03-09'); put('#wiz-construction-time', '14:00');
  put('#wiz-sales-manager', '홍길동'); put('#wiz-construction-manager', '김철수');
  put('#wiz-load-date', '2026-03-08'); put('#wiz-notes', '문 앞 & 계단');
  put('#wiz-regional-construction-type', el<HTMLSelectElement>('#wiz-regional-construction-type').options[1]!.value); // 두 번째 것이 첫 구분이다
  put('#wiz-urgent-reason', '이사 <날짜>'); put(deposit, '100,000원');
  for (const [name, value] of Object.entries({
    product_name: '붙박이장', spec_width: '5700,\n 4512', spec_depth: '600', spec_height: '2300', internal: '가', color: '나',
    option_detail: '다', handle: '라', misc: '마', price: '1,500,000원', measurement_date: '2026-03-06',
    construction_date: '2026-03-09', extra_input: '바',
  })) put(`[data-product-field="${name}"]`, value);
}

function addCard(edit: (card: HTMLElement) => void): void {
  const first = el<HTMLElement>('[data-product-index]');
  const card = first.cloneNode(true) as HTMLElement;
  card.setAttribute('data-product-index', '1');
  for (const cell of card.querySelectorAll<HTMLInputElement>('input, textarea')) cell.value = '';
  edit(card);
  first.after(card);
}
const allFlags = () => { check('#wiz-flag-regional'); check('#wiz-flag-factory2'); check('#wiz-flag-urgent'); };

const REMOTE = {
  step: 3,
  data: {
    customer_name: '이영희', phone: ' 010-1111-2222 ', orderer: '다라', address: '부산', received_date: '2026-02-01', deposit: '50000',
    items: [
      {
        product_name: '신발장', spec_rows: [{ spec_width: '900', spec_depth: '350', spec_height: '2100' }, { spec_width: '1' }],
        internal: 'ㄱ', color: 'ㄴ', option_detail: 'ㄷ', handle: 'ㄹ', misc: 'ㅁ', price: '300000',
        measurement_date: '2026-02-02', construction_date: '2026-02-03', extra_input: 'ㅂ',
        attachments: [{ tmp_key: 'r1' }, null, { filename: '열쇠 없음' }, { tmp_key: 'a1', filename: '받은 이름' }],
      },
      { product_name: '책장', price: '200,000원', attachments: null },
    ],
    schedule: {
      measurement_date: '2026-02-02', measurement_time: '09:00', construction_date: '2026-02-03', construction_time: '13:00',
      sales_manager: '김철수', construction_manager: '홍길동', load_date: '2026-02-04', notes: '메모',
    },
    flags: { regional_order: true, regional_construction_type: '하우드 시공', factory2: true, urgent: true, urgent_reason: '급함' },
  },
};

afterEach(() => { document.body.innerHTML = ''; });

describe('보내는 문서', () => {
  const send = ({ parts, root, log }: Desk) => { log.push(JSON.stringify(parts.buildPayload(root, 2))); };

  it('빈 화면', () => same(send));
  it('다 채우고 구분을 켠 화면', async () => {
    const [text] = await same((desk) => { fillAll(); allFlags(); send(desk); });
    expect(text).toContain('"spec_width":"5700, 4512"');
    expect(text).toContain('"load_date":"2026-03-08"');
  });
  it('구분을 끄면 남은 상차일 · 구분 · 사유는 보내지 않는다', () => same((desk) => { fillAll(); send(desk); }));
  it('제품 둘, 규격 없는 카드', () => same((desk) => {
    fillAll();
    addCard((card) => { for (const row of card.querySelectorAll('[data-spec-row]')) row.remove(); });
    send(desk);
  }));
  it('규격이 여러 줄', () => same((desk) => {
    fillAll();
    const row = el<HTMLElement>('[data-spec-row]');
    row.after(row.cloneNode(true));
    send(desk);
  }));
  it('첨부 스크립트가 없다', () => same(send, { noAttachments: true }));
  it('칸이 없는 화면', () => same(send, { html: '<div id="foms-wizard-root"></div>' }));
});

describe('초안 합치기', () => {
  const merge = (local: unknown, remote: unknown) => same(({ parts, log }) => {
    try { log.push(JSON.stringify(parts.mergeDraftPayload(local, remote))); } catch (e) { log.push((e as Error).name); }
  });

  it('화면이 비었으면 받은 것', () => merge({ step: 1, data: {} }, REMOTE));
  it('화면 것이 먼저', () => merge(REMOTE, { step: 4, data: { ...REMOTE.data, customer_name: '홍길동', items: [] } }));
  it('칸이 하나씩 엇갈려 비었다', () => merge(
    { data: { phone: '  ', address: '화면', schedule: { measurement_time: '11:00' }, items: [{ color: '화면', attachments: [{ tmp_key: 'a1', filename: '화면 이름' }] }] } }, REMOTE,
  ));
  it('둘 다 비었거나 꼴이 다르다', async () => {
    await merge({}, {});
    await merge({ data: { items: 'x', schedule: null } }, { data: { items: [null, { spec_rows: [] }] } });
    await merge(null, REMOTE);
    await merge(REMOTE, null);
  });
  it('화면에서 모은 것과 받은 것', () => same(({ parts, root, log }) => {
    fillAll();
    log.push(JSON.stringify(parts.mergeDraftPayload(parts.buildPayload(root, 2), REMOTE)));
  }));
});

describe('초안 채우기', () => {
  it('빈 화면에 채운다', async () => {
    const seen = await same(({ parts, root, save, shot, log }) => {
      parts.applyPayload(root, REMOTE, 'k', save); shot('채움');
      log.push(JSON.stringify(parts.buildPayload(root, 1)));
    });
    expect(seen.filter((one) => Array.isArray(one) && one[0] === '바뀜').length).toBeGreaterThanOrEqual(12);
  });
  it('빈 값은 적어 둔 것을 지우지 않지만 계약금은 비운다', () => same(({ parts, root, save, shot }) => {
    fillAll(); allFlags();
    parts.applyPayload(root, { data: { customer_name: '', schedule: { notes: '' }, flags: { urgent: true, regional_order: true } } }, 'k', save);
    shot('빈 값');
  }));
  it.each([null, {}, { data: { deposit: 0 } }, { data: { deposit: ' ' } }, { data: { deposit: '없음' } }, { data: { flags: {} } }])('모자란 초안 %j', async (given) => {
    await same(({ parts, root, save, shot }) => { fillAll(); allFlags(); parts.applyPayload(root, given, 'k', save); shot('채움'); });
  });
  it('구분 체크에 맞춰 칸을 보이고 비운다', () => same(({ parts, root, shot }) => {
    fillAll(); allFlags(); parts.syncFlagFieldVisibility(root); shot('켬');
    check('#wiz-flag-regional', false); parts.syncFlagFieldVisibility(root); shot('지방 끔');
    check('#wiz-flag-urgent', false); parts.syncFlagFieldVisibility(root); shot('긴급 끔');
  }));
  it('칸이 없는 화면', () => same(({ parts, root, shot }) => {
    parts.syncFlagFieldVisibility(root); parts.recalcWizardAmounts(root); parts.renderSummary(root);
    parts.bindWizardDepositInput(root, () => undefined); shot('그대로');
  }, { html: '<div id="foms-wizard-root"></div>' }));
});

describe('단계 확인', () => {
  const look = (step: number) => ({ parts, root, log, shot }: Desk) => { log.push(['글', parts.validateStep(root, step)]); shot('확인'); };

  it.each([1, 2, 3, 4])('%i단계 빈 화면', async (step) => { await same(look(step)); });
  it.each([1, 2, 3, 4])('%i단계 채운 화면', async (step) => { await same((desk) => { fillAll(); allFlags(); look(step)(desk); }); });
  it.each(['#wiz-customer-name', '#wiz-phone', '#wiz-address'])('%s 만 비었다', async (selector) => {
    await same((desk) => { fillAll(); put(selector, ' '); look(1)(desk); });
  });
  it('두 번째 제품 이름이 비었다', () => same((desk) => { fillAll(); addCard(() => undefined); look(2)(desk); }));
  it('제품이 하나도 없다', () => same((desk) => { el('[data-product-index]').remove(); look(2)(desk); }));
  it.each([{}, { oldScroll: true }])('지방주문 구분을 안 골랐다 %j', async (world) => {
    const seen = await same((desk) => { check('#wiz-flag-regional'); look(3)(desk); }, world);
    expect(JSON.stringify(seen)).toContain('지방주문 구분');
  });
  it.each(['none', 'noErrors', 'nullErrors'] as const)('오류 글을 받을 곳이 다르다 %s', async (alpine) => {
    await same((desk) => { look(1)(desk); desk.parts.clearAlpineErrors(desk.root); desk.shot('비움'); }, { alpine });
  });
});

describe('요약', () => {
  const draw = ({ parts, root, shot }: Desk) => { parts.renderSummary(root); shot('요약'); };

  it('빈 화면', () => same(draw));
  it('다 채운 화면', async () => {
    const seen = await same((desk) => { fillAll(); allFlags(); draw(desk); });
    expect(JSON.stringify(seen)).toContain('5700, 4512 × 600 × 2300');
    expect(JSON.stringify(seen)).toContain('이사 &lt;날짜&gt;');
  });
  it.each(['#wiz-flag-regional', '#wiz-flag-factory2', '#wiz-flag-urgent'])('구분 하나만 %s', async (selector) => {
    await same((desk) => { check(selector); draw(desk); });
  });
  it('제품 둘, 이름과 값이 빈 것', () => same((desk) => {
    fillAll();
    const row = el<HTMLElement>('[data-spec-row]');
    row.after(row.cloneNode(true));
    addCard(() => undefined);
    draw(desk);
  }));
  it('계약금이 없거나 제품 값보다 많다', () => same((desk) => {
    fillAll(); put(deposit, ''); draw(desk); put(deposit, '9,000,000원'); draw(desk); put(price, ''); draw(desk);
  }));
  it('금액 줄만 있고 칸이 없다', () => same((desk) => {
    fillAll(); el('#foms-wizard-summary-deposit').remove(); el('#foms-wizard-summary-balance-row').remove(); draw(desk);
  }));
});

describe('금액', () => {
  const type = (selector: string, value: string, caret: number | null = value.length) => {
    el(selector).focus();
    put(selector, value);
    if (caret !== null) el(selector).selectionStart = el(selector).selectionEnd = caret;
    el(selector).dispatchEvent(new Event('input', { bubbles: true }));
  };
  const press = (selector: string, event: Event, log: unknown[]) => { el(selector).dispatchEvent(event); log.push(['막음', event.defaultPrevented]); };
  const back = () => new KeyboardEvent('keydown', { key: 'Backspace', cancelable: true });
  const bind = ({ parts, root, save }: Desk) => { parts.bindWizardDepositInput(root, save); parts.bindWizardPriceInputs(root, save); };

  it('셈과 글', () => same(({ parts, log }) => {
    for (const given of [null, undefined, '', 0, 12, '1,234원', '없음', '<b>"\'&']) log.push(parts.parseAmount(given), parts.esc(given));
    for (const given of [null, undefined, NaN, -1, 0, 5, 1234567]) log.push(parts.formatDepositDisplay(given));
    log.push(parts.buildWizardTotals([{ price: '100' }, { price: '' }], '70'), parts.buildWizardTotals([{ price: '100' }], '700'), parts.buildWizardTotals([], '70'));
  }));
  it('적는 동안 쉼표를 넣고 커서를 지킨다', () => same((desk) => {
    bind(desk);
    type(price, '1234567'); desk.shot('끝에서'); type(price, '1,2934,567원', 4); desk.shot('가운데'); type(price, '1,234원', 6); desk.shot('원 뒤');
    type(deposit, '500'); desk.shot('계약금'); type(deposit, '가나'); desk.shot('숫자 없음'); type(price, '000', 1); desk.shot('영');
  }));
  it('원 뒤에서 지우면 숫자가 지워진다', async () => {
    const seen = await same((desk) => {
      bind(desk);
      type(price, '1234'); desk.log.push('지우기');
      put(price, '1,234원'); el(price).selectionStart = el(price).selectionEnd = 6;
      press(price, back(), desk.log); desk.shot('숫자 지움');
      put(price, '1원'); press(price, back(), desk.log); desk.shot('다 지움');
      put(price, '원'); press(price, back(), desk.log);
      put(price, '1,234원'); el(price).selectionStart = el(price).selectionEnd = 2; press(price, back(), desk.log);
      el(price).setSelectionRange(1, 6); press(price, back(), desk.log);
      put(price, '1234'); press(price, back(), desk.log);
      put(price, '1,234원'); press(price, new KeyboardEvent('keydown', { key: 'a', cancelable: true }), desk.log);
      press(price, new InputEvent('beforeinput', { inputType: 'insertText', cancelable: true }), desk.log);
      press(price, new InputEvent('beforeinput', { inputType: 'deleteContentBackward', cancelable: true }), desk.log); desk.shot('화면 자판');
    });
    expect(seen.slice(seen.indexOf('지우기'))).not.toContain('저장');
    expect(seen).toContainEqual(['막음', true]);
  });
  it('다음 프레임에 밀린 커서를 다시 맞춘다', () => same((desk) => {
    bind(desk);
    type(price, '12345', 2); el(price).selectionStart = el(price).selectionEnd = 0; vi.runAllTimers(); desk.shot('맞춤');
    type(price, '12345', 2); el(price).selectionStart = el(price).selectionEnd = 0; el(price).blur(); vi.runAllTimers(); desk.shot('떠난 칸');
  }));
  it('커서를 둘 수 없는 칸', () => same((desk) => { bind(desk); type(price, '12345', null); vi.runAllTimers(); desk.shot('적음'); }, { noCaret: true }));
  it('계약금은 떠날 때 제품 값까지만', () => same((desk) => {
    bind(desk);
    const leave = (value: string) => { put(deposit, value); el(deposit).dispatchEvent(new Event('blur')); desk.shot(value); };
    leave('700'); put(price, '500원'); leave('700'); leave('300'); leave('0'); leave('');
  }));
  it('두 번 묶어도 한 번만 저장하고, 갈아 끼운 화면에는 다시 묶인다', async () => {
    const seen = await same((desk) => {
      bind(desk); bind(desk); type(price, '100'); type(deposit, '50');
      desk.log.push('갈아 끼움'); desk.swap(); type(price, '100'); desk.shot('안 묶임');
      bind(desk); type(price, '200'); type(deposit, '900'); el(deposit).dispatchEvent(new Event('blur')); desk.shot('다시 묶임');
    });
    expect(seen.filter((one) => one === '저장')).toHaveLength(4);
  });
});
