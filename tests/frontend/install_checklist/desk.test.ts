/** 도면 마법사의 체크리스트 칸 — 적기, 위치 표시, 다른 시트에 넣기, 기사님 확인 표시. */
import { beforeEach, expect, test, vi } from 'vitest';
import { settled } from '../support/screen';
import { json, startServer } from '../support/server';

interface Row { id: string; text: string; x?: number; y?: number }
interface Sheet { id: string; product_index: number; checklist?: Row[] }

const READ = 'GET /api/orders/7/install-checklist';
const PAGE = `
  <button class="dws-seg-btn dws-seg-active" id="dws-btn-select"></button><button class="dws-seg-btn" id="dws-btn-check"></button>
  <div class="dws-product" data-product-index="0"><div class="dws-product-body"><span class="dws-product-spec"></span></div></div>
  <div class="dws-canvas" id="dws-canvas"><div id="dws-stage"></div></div><aside id="ck-panel" hidden></aside>`;

const $ = <T extends HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;
const texts = (): string[] => Array.from(document.querySelectorAll<HTMLTextAreaElement>('[data-ck-text]'), (box) => box.value);

async function open(sheets: Sheet[], { canSave = true, done = {} as Record<string, unknown> } = {}) {
  document.body.innerHTML = PAGE;
  const server = startServer();
  server.on(READ, () => json({ success: true, data: done }));
  const heard = new Map<string, () => void>();
  let at = 0, ids = 0;
  const wizard = {
    orderId: 7, on: (name: string, listener: () => void) => { heard.set(name, listener); }, state: () => ({ sheets }), sheet: () => sheets[at],
    canSave: () => canSave, hydrated: () => true, markDirty: vi.fn(), rid: (prefix: string) => `${prefix}${++ids}`, setTool: vi.fn(),
    toast: vi.fn(), zoom: () => 1, fitZoom: vi.fn(),
  };
  vi.stubGlobal('FomsWizardCore', wizard);
  vi.resetModules();
  await import('../../../frontend/install_checklist/desk/main');
  await settled();
  $('.ck-layer').getBoundingClientRect = () => ({ left: 0, top: 0, width: 739, height: 520 }) as DOMRect;
  return { wizard, server, show: (index: number) => { at = index; heard.get('sheet')!(); } };
}

function write(text: string): void {
  const box = $<HTMLTextAreaElement>('[data-ck-new]');
  box.value = text;
  box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
}

const pressAt = (x: number, y: number): boolean =>
  $('.ck-layer').dispatchEvent(new PointerEvent('pointerdown', { clientX: x, clientY: y, button: 0, bubbles: true, cancelable: true }));

beforeEach(() => { localStorage.clear(); });

test('적고 Enter 를 누르면 줄이 생기고 저장할 것이 있다고 알린다', async () => {
  const sheet: Sheet = { id: 's-1', product_index: 0 };
  const { wizard } = await open([sheet]);
  write('문 위쪽을 20 띄워서 달기');
  write('   ');
  expect(sheet.checklist).toEqual([{ id: 'c-1', text: '문 위쪽을 20 띄워서 달기' }]);
  expect(wizard.markDirty).toHaveBeenCalledTimes(1);
  expect($('[data-ck-count]').textContent).toBe('1개');
  expect($('.ck-tag').textContent).toBe('체크 1');
});

test('[위치 표시]를 누르고 도면을 누르면 도면 크기에 맞춘 자리가 적힌다', async () => {
  const sheet: Sheet = { id: 's-1', product_index: 0, checklist: [{ id: 'a', text: '콘센트 확인' }] };
  await open([sheet]);
  $('[data-ck-place="a"]').click();
  expect($('.ck-hint').textContent).toBe('이 내용의 자리를 도면에서 누르세요 · Esc 취소');
  pressAt(100, 50);
  expect(sheet.checklist![0]).toMatchObject({ x: 200, y: 100 });
  expect($('.ck-hint').hidden).toBe(true);
  expect($('[data-ck-place="a"]').textContent).toBe('위치 ✓');
});

test('[체크]로 먼저 찍으면 그 자리에 새 줄이 생기고, Esc 를 누르면 찍지 않는다', async () => {
  const sheet: Sheet = { id: 's-1', product_index: 0 };
  await open([sheet]);
  $('#dws-btn-check').click();
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  pressAt(10, 10);
  expect(sheet.checklist).toBeUndefined();
  $('#dws-btn-check').click();
  pressAt(10, 10);
  expect(sheet.checklist).toEqual([{ id: 'c-1', text: '', x: 20, y: 20 }]);
  expect((document.activeElement as HTMLElement).dataset.ckText).toBe('c-1');
});

test('다른 시트에는 없는 글만, 위치 없이 들어간다', async () => {
  const sheets: Sheet[] = [
    { id: 's-1', product_index: 0, checklist: [{ id: 'a', text: '폐자재 가져오기', x: 1, y: 2 }, { id: 'b', text: '벽 확인' }] },
    { id: 's-2', product_index: 1, checklist: [{ id: 'c', text: '벽 확인' }] }];
  const { wizard: { toast } } = await open(sheets);
  $('[data-ck-copy]').click();
  expect(sheets[1]!.checklist).toEqual([{ id: 'c', text: '벽 확인' }, { id: 'c-1', text: '폐자재 가져오기' }]);
  expect(toast).toHaveBeenLastCalledWith('다른 시트에도 넣었습니다.');
  $('[data-ck-copy]').click();
  expect(sheets[1]!.checklist).toHaveLength(2);
  expect(toast).toHaveBeenLastCalledWith('다른 시트에 이미 모두 들어 있습니다.');
});

test('기사님이 확인한 줄을 표시하고, 그 뒤로 글을 고치면 표시를 뺀다', async () => {
  const sheet: Sheet = { id: 's-1', product_index: 0, checklist: [{ id: 'a', text: '벽 확인' }] };
  await open([sheet], { done: { 's-1': { done: { a: { text: '벽 확인' } }, place_hidden: true } } });
  expect($('.ck-ok').textContent).toBe('✓ 기사님 확인');
  expect($('[data-ck-hidden]').hidden).toBe(false);
  const box = $<HTMLTextAreaElement>('[data-ck-text]');
  box.value = '벽과 바닥 확인';
  box.dispatchEvent(new InputEvent('input', { bubbles: true }));
  expect(document.querySelector('.ck-ok')).toBeNull();
});

test('줄을 모두 지우면 빈 목록이 남아 서버에서도 지워진다', async () => {
  const sheet: Sheet = { id: 's-1', product_index: 0, checklist: [{ id: 'a', text: '벽 확인' }] };
  await open([sheet]);
  $('[data-ck-remove="a"]').click();
  expect(sheet.checklist).toEqual([]);
});

test('저장할 수 없는 사람에게는 적힌 것만 보이고, 적힌 것이 없으면 칸을 감춘다', async () => {
  const { show } = await open(
    [{ id: 's-1', product_index: 0, checklist: [{ id: 'a', text: '벽 확인' }] }, { id: 's-2', product_index: 1 }], { canSave: false });
  expect(texts()).toEqual(['벽 확인']);
  expect(document.querySelector('[data-ck-new], [data-ck-remove], [data-ck-place]')).toBeNull();
  show(1);
  expect($('#ck-panel').hidden).toBe(true);
});
