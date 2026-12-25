/** 바로 반영할 도면의 공장 고르기 · 공장 옮기기 창. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { readFileSync } from 'node:fs';
import { describe, expect, it, onTestFinished, vi } from 'vitest';
import { need, settled, textsOf } from '../support/screen';
import { cut, delayed, json, page as htmlPage, startServer } from '../support/server';
import { open, openPageWith } from './customer-screen';

const NAMES = ['FomsHotfixFactory', 'FomsSheetFactory', 'FomsWorkbenchFix', 'FomsWizardCore', 'FomsBlankSheet', 'fomsHub'];
const OLD = ['hotfix-factory-pick', 'sheet-factory'].map((name) => readFileSync(`static/js/drawing/${name}.js`, 'utf8'));
const URL_7 = 'POST /api/orders/7/drawing/sheet-factory';
const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';

type Run = () => Promise<void>;
type Picks = Record<string, unknown>[];

interface FactoryPick {
  collect(root: Element | null, created?: unknown, originals?: unknown): Picks | null;
  wizardPicks(ids?: unknown): Picks | undefined;
  wizardSent(picks?: unknown): void;
  renderFiles(): void;
}

type Options = Record<string, unknown>;

interface SheetFactory {
  label(factory: unknown): string;
  post(orderId: string, items: object[], isConfirmed?: boolean): Promise<unknown>;
  move(options: Options): Promise<void>;
  confirmMove(options: Options): HTMLDialogElement;
  showBlocked(options: Options): HTMLDialogElement;
}

const hung = window as unknown as Record<string, unknown>;
const pick = (): FactoryPick => hung.FomsHotfixFactory as FactoryPick;
const sheet = (): SheetFactory => hung.FomsSheetFactory as SheetFactory;

async function runOld(): Promise<void> {
  await Promise.resolve();
  OLD.forEach((source) => { (new Function(source) as () => void)(); });
}

async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_base/fix/hotfix-factory-pick-main');
  await import('../../../frontend/drawing_base/fix/sheet-factory-main');
}

async function openWith(html: string, run: Run): Promise<void> {
  const forget = (): void => NAMES.forEach((name) => { delete hung[name]; });
  forget();
  onTestFinished(forget);
  await openPageWith(html, run);
}

const RUNS = [['옛', runOld], ['새', runNew]] as const;

const buttons = (two = false): string => [1, 2].map((number) => (
  `<button type="button" class="dsf-sel__b is-${number}" data-fac="${number}" aria-pressed="${String((number === 2) === two)}">${number}공장</button>`)).join('');
const pending = (id: string, isChecked: boolean): string => (
  `<div class="col-6"><input type="checkbox" class="dw-pending-checkbox"${isChecked ? ' checked' : ''}>`
  + `<div class="dsf-sel" data-hfp data-sheet-id="${id}">${buttons()}</div></div>`);

const TRANSFER = `<div id="dwTransferModal">${pending('s1', true)}${pending('s2', false)}${pending('s3', true)}
  <select id="dw-transfer-mode"><option>new</option></select><input type="file" id="dw-transfer-files" multiple>
  <div id="dw-transfer-preview"></div><div data-dfx-pick-rows></div>
  <div data-hfp-files data-by-key='{"k/old":2,"k/one":1}' hidden><div data-hfp-file-rows></div></div></div>`;

const file = (name: string, text = 'x'): File => new File([text], name, { lastModified: 5 });

function press(root: ParentNode, selector: string): void {
  need(root, selector).click();
}

const groups = (root: ParentNode = document): HTMLElement[] => [...root.querySelectorAll<HTMLElement>('[data-hfp][data-file-index], [data-hfp-rows] [data-hfp]')];
const chosen = (root?: ParentNode): (string | null)[] => groups(root).map((group) => need(group, '[aria-pressed="true"]').textContent);

function pressRow(index: number, factory: number): void {
  const group = groups()[index];
  if (!group) throw new Error(`${index}째 줄이 없습니다.`);
  press(group, `[data-fac="${factory}"]`);
}

describe.each(RUNS)('%s 작업실 전달 창의 공장 고르기', (_, run) => {
  let targets: string[] = [];
  const modal = (): HTMLElement => need(document, '#dwTransferModal');
  const box = (): HTMLElement => need(document, '[data-hfp-files]');

  function putFiles(...files: File[]): void {
    Object.defineProperty(need(document, '#dw-transfer-files'), 'files', { value: files, configurable: true });
    need(document, '#dw-transfer-preview').innerHTML = '<i></i>';
  }

  async function openTransfer(...files: File[]): Promise<void> {
    targets = [];
    await openWith(TRANSFER, run);
    hung.FomsWorkbenchFix = { picked: () => targets };
    open(modal());
    putFiles(...files);
    await settled();
  }

  it('파일마다 이름과 공장 단추를 그리고, 파일이 없으면 칸을 감춘다', async () => {
    await openTransfer(file('거실.png'));
    expect(box().hidden).toBe(false);
    const key = '거실.png|1|5#1';
    expect(need(document, '[data-hfp-file-rows]').innerHTML).toBe(
      '<div class="hfp-row"><span class="hfp-name" title="거실.png">거실.png</span>'
      + `<div class="dsf-sel" role="group" aria-label="공장 지정" data-hfp="" data-file-index="0" data-file-key="${key}">`
      + '<button type="button" class="dsf-sel__b is-1" data-fac="1" aria-pressed="true">1공장</button>'
      + '<button type="button" class="dsf-sel__b is-2" data-fac="2" aria-pressed="false">2공장</button></div></div>');
    putFiles();
    await settled();
    expect(box().hidden).toBe(true);
    expect(groups()).toEqual([]);
  });

  it('바꿀 도면의 공장이 기본값이고, 새 도면은 1공장이다', async () => {
    await openTransfer(file('a'), file('b'), file('c'), file('d'));
    box().setAttribute('data-by-key', '{"k/old":2,"k/one":1,"NEW":2}');
    targets = ['k/old', 'NEW', 'k/one'];
    need(document, '[data-dfx-pick-rows]').append('다시 그림');
    await settled();
    expect(chosen()).toEqual(['2공장', '1공장', '1공장', '1공장']);
  });

  it('공장 표를 읽을 수 없거나 바꿀 도면을 고르는 칸이 없으면 모두 1공장이다', async () => {
    await openTransfer(file('a'));
    targets = ['k/old'];
    box().setAttribute('data-by-key', '{깨진 글');
    pick().renderFiles();
    expect(chosen()).toEqual(['1공장']);
    box().setAttribute('data-by-key', '{"k/old":2}');
    delete hung.FomsWorkbenchFix;
    pick().renderFiles();
    expect(chosen()).toEqual(['1공장']);
  });

  it('누른 공장은 다시 그려도 남고, 지운 파일의 것은 잊는다', async () => {
    await openTransfer(file('a'), file('b'));
    pressRow(1, 2);
    putFiles(file('b'), file('a'));
    await settled();
    expect(chosen()).toEqual(['2공장', '1공장']);
    putFiles(file('a'));
    await settled();
    putFiles(file('a'), file('b'));
    await settled();
    expect(chosen()).toEqual(['1공장', '1공장']);
  });

  it('같은 파일을 두 번 올려도 따로 고른다', async () => {
    await openTransfer(file('a'), file('a'));
    pressRow(1, 2);
    pick().renderFiles();
    expect(chosen()).toEqual(['1공장', '2공장']);
  });

  it('창을 다시 열면 지난번에 누른 것을 잊는다. 다른 창이 열릴 때는 그대로다', async () => {
    await openTransfer(file('a'));
    pressRow(0, 2);
    const other = document.createElement('div');
    document.body.append(other);
    open(other);
    pick().renderFiles();
    expect(chosen()).toEqual(['2공장']);
    open(modal());
    expect(chosen()).toEqual(['1공장']);
  });

  it('창을 여러 번 열어도 한 번만 지켜본다', async () => {
    await openTransfer(file('a'));
    const observe = vi.spyOn(MutationObserver.prototype, 'observe');
    open(modal());
    expect(observe).not.toHaveBeenCalled();
  });

  it('보내는 방식을 바꾸면 줄을 다시 그린다', async () => {
    await openTransfer(file('a'));
    targets = ['k/old'];
    need(document, '#dw-transfer-files').dispatchEvent(new Event('change', { bubbles: true }));
    await settled();
    expect(chosen()).toEqual(['1공장']);
    need(document, '#dw-transfer-mode').dispatchEvent(new Event('change', { bubbles: true }));
    expect(chosen()).toEqual(['1공장']);
    await settled();
    expect(chosen()).toEqual(['2공장']);
  });

  it('고르는 칸이 없으면 null 이고, 누르지 않은 것은 보내지 않는다', async () => {
    await openTransfer(file('a'));
    expect(pick().collect(null)).toBe(null);
    expect(pick().collect(document.createElement('div'))).toBe(null);
    expect(pick().collect(modal(), [{ key: 'k/1', filename: 'a' }], [file('a')])).toEqual([]);
  });

  it('보내려고 골라 둔 시트 가운데 누른 것만 모은다', async () => {
    await openTransfer();
    press(modal(), '[data-sheet-id="s1"] [data-fac="2"]');
    press(modal(), '[data-sheet-id="s2"] [data-fac="2"]');
    expect(pick().collect(modal())).toEqual([{ sheet_id: 's1', factory: 2 }]);
    press(modal(), '[data-sheet-id="s1"] [data-fac="1"]');
    expect(pick().collect(modal(), null, null)).toEqual([{ sheet_id: 's1', factory: 1 }]);
  });

  it('올린 파일은 올라간 뒤의 열쇠로 모은다', async () => {
    const files = [file('a'), file('b')];
    await openTransfer(...files);
    pressRow(1, 2);
    expect(pick().collect(modal(), [{ key: 'k/1', filename: 'x' }, { key: 'k/2', filename: 'y' }], files)).toEqual([{ key: 'k/2', factory: 2 }]);
    expect(pick().collect(modal(), [{ key: 'k/1' }, { filename: 'b' }], files)).toEqual([]);
  });

  it('올라간 수가 다르면 이름으로 찾고, 같은 이름은 차례대로 하나씩 쓴다', async () => {
    const files = [file('a'), file('b'), file('a', 'yy')];
    await openTransfer(...files);
    [0, 1, 2].forEach((index) => pressRow(index, 2));
    const made = [null, { key: 'k/a1', filename: 'a' }, { key: 'k/a2', filename: 'a' }, { key: 'k/z', filename: 'z' }];
    expect(pick().collect(modal(), made, files)).toEqual([{ key: 'k/a1', factory: 2 }, { key: 'k/a2', factory: 2 }]);
  });
});

describe.each(RUNS)('%s 마법사 저장 · 전달 창의 공장 고르기', (_, run) => {
  const SHEETS = [{ id: 's1', name: '거실' }, { id: 's2', name: '' }, { id: 's3', name: '빈 시트' }];
  const rows = (): HTMLElement => need(document, '[data-hfp-rows]');
  const names = (): string[] => textsOf(rows(), '.hfp-name');

  async function openWizard(head: string, now: object | null = SHEETS[0] ?? null): Promise<void> {
    await openWith(`<div id="dws-savesend" hidden><b id="dws-savesend-head">${head}</b><div data-savesend-fix hidden>
      <div data-hfp-rows data-by-sheet='{"s2":2}' hidden></div></div></div>`, run);
    hung.FomsWizardCore = { state: () => ({ sheets: SHEETS }), sheet: () => now };
    need(document, '#dws-savesend').hidden = false;
    await settled();
  }

  async function showFix(): Promise<void> {
    need(document, '[data-savesend-fix]').hidden = false;
    await settled();
  }

  it('창과 바로 반영 칸이 모두 보일 때 지금 시트 한 줄을 그린다', async () => {
    await openWizard('이 시트 보내기');
    expect(names()).toEqual([]);
    await showFix();
    expect(names()).toEqual(['거실']);
    expect(rows().hidden).toBe(false);
    expect(need(rows(), '[data-hfp]').getAttribute('data-sheet-id')).toBe('s1');
  });

  it('창을 닫았다 다시 열면 그때의 시트로 다시 그린다', async () => {
    await openWizard('이 시트 보내기');
    await showFix();
    const popup = need(document, '#dws-savesend');
    popup.hidden = true;
    need(document, '#dws-savesend-head').textContent = '모든 시트 보내기';
    await settled();
    expect(names()).toEqual(['거실']);
    popup.hidden = false;
    await settled();
    expect(names()).toEqual(['거실', '시트 2', '빈 시트']);
  });

  it('보낼 시트가 없으면 칸을 감춘다', async () => {
    await openWizard('이 시트 보내기', null);
    rows().hidden = false;
    await showFix();
    expect(rows().hidden).toBe(true);
  });

  it('모두 보낼 때는 빈 시트를 빼고, 이름이 없으면 차례로 부른다', async () => {
    await openWizard('모든 시트 보내기');
    hung.FomsBlankSheet = { keep: (all: object[]) => all.slice(0, 2) };
    await showFix();
    expect(names()).toEqual(['거실', '시트 2']);
    expect(chosen()).toEqual(['1공장', '2공장']);
  });

  it('빈 시트를 거르는 것이 없으면 모두 그린다', async () => {
    await openWizard('모든 시트 보내기');
    await showFix();
    expect(names()).toEqual(['거실', '시트 2', '빈 시트']);
  });

  it('보내는 시트 가운데 공장을 바꾼 것만 돌려준다', async () => {
    await openWizard('모든 시트 보내기');
    await showFix();
    expect(pick().wizardPicks(['s1', 's2', 's3'])).toBe(undefined);
    pressRow(0, 2);
    pressRow(1, 1);
    pressRow(2, 2);
    expect(pick().wizardPicks(['s1', 's2'])).toEqual([{ sheet_id: 's1', factory: 2 }, { sheet_id: 's2', factory: 1 }]);
    expect(pick().wizardPicks()).toBe(undefined);
  });

  it('보낸 공장을 기억해 다시 열 때 보인다', async () => {
    await openWizard('모든 시트 보내기');
    pick().wizardSent([{ sheet_id: 's1', factory: 2 }, { sheet_id: 's2', factory: 1 }]);
    expect(rows().getAttribute('data-by-sheet')).toBe('{"s1":2}');
    pick().wizardSent();
    await showFix();
    expect(chosen()).toEqual(['2공장', '1공장', '1공장']);
  });

  it('바로 반영 칸이 없는 화면에서는 아무 일도 하지 않는다', async () => {
    await openWith('<p></p>', run);
    expect(pick().wizardPicks(['s1'])).toBe(undefined);
    expect(() => { pick().wizardSent([{ sheet_id: 's1', factory: 2 }]); pick().renderFiles(); }).not.toThrow();
  });
});

describe.each(RUNS)('%s 공장 옮기기', (_, run) => {
  const ITEM = { sheet_id: 's1', factory: 2 };
  const openMove = (html = '<button id="from">2공장</button>'): Promise<void> => openWith(html, run);
  const dialog = (): HTMLDialogElement => need<HTMLDialogElement>(document, 'dialog');
  const hasDialog = (): boolean => document.querySelector('dialog') !== null;
  const words = (): string[] => textsOf(document, 'dialog h2, dialog p, dialog button');
  const title = '2공장으로 옮길까요?';

  it('공장 이름을 적는다', async () => {
    await openMove();
    expect([2, '2', 1, null, 'x'].map(sheet().label)).toEqual(['2공장', '2공장', '1공장', '1공장', '1공장']);
  });

  it('주소 · 머리글 · 본문을 그대로 보내고 서버가 준 것을 돌려준다', async () => {
    await openMove();
    const send = vi.fn((_url: string, _init: RequestInit) => Promise.resolve(new Response('{"success":true,"data":{"mutation_version":4}}')));
    vi.stubGlobal('fetch', send);
    onTestFinished(() => { vi.unstubAllGlobals(); });
    expect(await sheet().post('7/8', [ITEM])).toEqual({ ok: true, data: { mutation_version: 4 } });
    const [url, init] = send.mock.calls[0] ?? [];
    expect(url).toBe('/api/orders/7%2F8/drawing/sheet-factory');
    expect({ ...init, body: '' }).toEqual({
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: '',
    });
    expect(String(init?.body)).toMatch(/^\{"items":\[\{"sheet_id":"s1","factory":2\}\],"idempotency_key":"sf-[0-9a-z]+-[0-9a-z]+","confirmed":false\}$/);
  });

  it('거절 · 읽을 수 없는 답 · 끊김을 가려 돌려준다', async () => {
    await openMove();
    const server = startServer();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const post = (): Promise<unknown> => sheet().post('7', [ITEM], true);
    server.on(URL_7, () => json({ success: false, error: '안 돼요', data: { code: 'LOCKED' } }, 409));
    expect(await post()).toEqual({ ok: false, code: 'LOCKED', message: '안 돼요', data: { code: 'LOCKED' } });
    server.on(URL_7, () => htmlPage(500));
    expect(await post()).toEqual({ ok: false, code: 'SAVE_FAILED', message: FAIL, data: {} });
    expect(warn).not.toHaveBeenCalled();
    server.on(URL_7, () => cut);
    expect(await post()).toEqual({ ok: false, code: 'NETWORK', message: FAIL, data: {} });
    expect(warn).toHaveBeenCalledWith('[sheet-factory] post', expect.any(TypeError));
    expect(server.requests.map((sent) => (sent.body as { confirmed: boolean }).confirmed)).toEqual([true, true, true]);
  });

  it('확인 창은 안전한 단추에 초점을 두고, 닫으면 누르던 자리로 돌려놓는다', async () => {
    await openMove();
    vi.spyOn(Math, 'random').mockReturnValue(0.5);
    need(document, '#from').focus();
    const [onGo, onClose] = [vi.fn(), vi.fn()];
    const made = sheet().confirmMove({ to: 2, sub: '거실', onGo, onClose });
    expect(made).toBe(dialog());
    expect(made.open).toBe(true);
    made.removeAttribute('open');
    expect(made.outerHTML).toBe('<dialog class="dsf-dialog" aria-labelledby="dsf-t-i"><div class="dsf-dialog__box">'
      + `<h2 class="dsf-dialog__title" id="dsf-t-i">${title}</h2><p class="dsf-dialog__sub">거실</p>`
      + "<p class=\"dsf-dialog__body\">생산에 이미 내려간 도면이에요. 옮기면 1공장 · 2공장 화면에 '바뀜'으로 알려요.</p>"
      + '<div class="dsf-dialog__foot"><button class="dsf-dialog__btn" type="button">그대로</button>'
      + '<button class="dsf-dialog__btn is-go" type="button">2공장으로 옮기기</button></div></div></dialog>');
    made.setAttribute('open', '');
    expect(document.activeElement?.textContent).toBe('그대로');
    press(made, 'button');
    await settled();
    expect(hasDialog()).toBe(false);
    expect(document.activeElement?.id).toBe('from');
    expect(onGo).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('바깥을 누르면 그대로 닫고, 창 안을 누르면 닫지 않는다', async () => {
    await openMove();
    const onGo = vi.fn();
    sheet().confirmMove({ to: 1, onGo });
    expect(words()[0]).toBe('1공장으로 옮길까요?');
    expect(document.querySelector('.dsf-dialog__sub')).toBe(null);
    press(dialog(), 'h2');
    expect(hasDialog()).toBe(true);
    dialog().click();
    await settled();
    expect(hasDialog()).toBe(false);
    expect(onGo).not.toHaveBeenCalled();
  });

  it('Esc 는 뒤에 열린 창으로 새 나가지 않는다', async () => {
    await openMove();
    const heard: string[] = [];
    document.addEventListener('keydown', (event) => { heard.push(event.key); });
    sheet().confirmMove({ to: 2 });
    ['Escape', 'Tab'].forEach((key) => need(dialog(), 'button').dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true })));
    expect(heard).toEqual(['Tab']);
  });

  it('열린 전달 창에서 불렀으면 그 창 안에 띄운다', async () => {
    await openMove('<div class="modal show" id="in"><button id="a"></button></div><div class="modal"><button id="b"></button></div>');
    const hostOf = (id: string): string | undefined => {
      const made = sheet().showBlocked({ to: 2, anchor: need(document, id) });
      const host = made.parentElement;
      made.close();
      return host?.id || host?.tagName;
    };
    expect([hostOf('#a'), hostOf('#b')]).toEqual(['in', 'BODY']);
  });

  it('막힘 창은 서버 글에서 제목과 같은 앞머리만 뺀다', async () => {
    await openMove();
    vi.spyOn(Math, 'random').mockReturnValue(0.5);
    const onClose = vi.fn();
    const made = sheet().showBlocked({ to: 2, message: '2공장으로 옮길 수 없어요 — 이미 만들고 있어요.', onClose });
    made.removeAttribute('open');
    expect(made.outerHTML).toBe('<dialog class="dsf-dialog" aria-labelledby="dsf-t-i" role="alertdialog"><div class="dsf-dialog__box">'
      + '<h2 class="dsf-dialog__title" id="dsf-t-i">2공장으로 옮길 수 없어요</h2>'
      + '<p class="dsf-dialog__body is-block" role="alert">이미 만들고 있어요.</p>'
      + '<div class="dsf-dialog__foot"><button class="dsf-dialog__btn" type="button">닫기</button></div></div></dialog>');
    made.setAttribute('open', '');
    press(made, 'button');
    await settled();
    expect(onClose).toHaveBeenCalledTimes(1);
    sheet().showBlocked({ to: 1, message: '2공장으로 옮길 수 없어요 — 왜냐면' }).close();
    sheet().showBlocked({ to: 1 });
    expect(words()).toEqual(['1공장으로 옮길 수 없어요', FAIL, '닫기']);
  });

  function moving(extra: Options = {}): { steps: unknown[]; done: Promise<void> } {
    const steps: unknown[] = [];
    const done = sheet().move({
      orderId: 7, item: ITEM, to: 2, sub: '거실',
      before: (isWaiting: boolean) => { steps.push(isWaiting); },
      after: (result: unknown) => { steps.push(result); },
      ...extra,
    });
    return { steps, done };
  }

  it('답을 기다리는 동안을 알리고, 저장되면 결과를 넘긴다', async () => {
    await openMove();
    const server = startServer();
    const late = delayed();
    server.on(URL_7, () => late.reply);
    const { steps, done } = moving();
    await settled();
    expect(steps).toEqual([true]);
    late.send(json({ success: true, data: { mutation_version: 4 } }));
    await done;
    expect(steps).toEqual([true, false, { ok: true, data: { mutation_version: 4 } }]);
    expect(hasDialog()).toBe(false);
  });

  it('서버가 물으면 확인 창을 띄우고, 옮기기를 눌러야 다시 보낸다', async () => {
    await openMove();
    const server = startServer();
    server.on(URL_7, () => json({ success: false, data: { code: 'CONFIRM_REQUIRED' } }, 409));
    await moving().done;
    expect(words()[0]).toBe(title);
    press(dialog(), 'button');
    await settled();
    expect(server.requests).toHaveLength(1);
    const { steps, done } = moving();
    await done;
    server.on(URL_7, () => json({ success: true }));
    press(dialog(), '.is-go');
    await settled();
    expect(server.requests.map((sent) => (sent.body as { confirmed: boolean }).confirmed)).toEqual([false, false, true]);
    expect(steps).toEqual([true, false, true, false, { ok: true, data: {} }]);
  });

  it('확인한 뒤에도 서버가 또 물으면 막힘 창을 띄운다', async () => {
    await openMove();
    startServer().on(URL_7, () => json({ success: false, error: '또 물음', data: { code: 'CONFIRM_REQUIRED' } }, 409));
    await moving().done;
    press(dialog(), '.is-go');
    await settled();
    expect(words()).toEqual(['2공장으로 옮길 수 없어요', '거실', '또 물음', '닫기']);
  });

  it('막히면 까닭을 띄우고, 부른 쪽이 맡으면 띄우지 않는다', async () => {
    await openMove();
    startServer().on(URL_7, () => json({ success: false, error: '이미 만들고 있어요.', data: { code: 'LOCKED' } }, 409));
    const onBlocked = vi.fn(() => true);
    await moving({ onBlocked }).done;
    expect(onBlocked).toHaveBeenCalledWith({ ok: false, code: 'LOCKED', message: '이미 만들고 있어요.', data: { code: 'LOCKED' } });
    expect(hasDialog()).toBe(false);
    await moving({ onBlocked: () => false }).done;
    expect(words()).toEqual(['2공장으로 옮길 수 없어요', '거실', '이미 만들고 있어요.', '닫기']);
  });
});

describe('옛 스크립트와 새 엔트리가 만날 때', () => {
  it.each([['옛것이 먼저', runOld, runNew], ['새것이 먼저', runNew, runOld], ['새것이 두 번', runNew, runNew]])('%s 돌았으면 뒤엣것은 돌지 않는다', async (_, first, second) => {
    await openWith(TRANSFER, first);
    const before = [hung.FomsHotfixFactory, hung.FomsSheetFactory];
    const listen = vi.mocked(document.addEventListener);
    const count = listen.mock.calls.length;
    await second();
    expect([hung.FomsHotfixFactory, hung.FomsSheetFactory]).toEqual(before);
    expect(pick()).toBe(before[0]);
    expect(sheet()).toBe(before[1]);
    expect(listen.mock.calls.length).toBe(count);
  });
});
