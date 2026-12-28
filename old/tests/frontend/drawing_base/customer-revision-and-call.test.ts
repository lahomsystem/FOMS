/** 보낸 수정 요청 고치기, 긴급 호출, 전달 취소 경고. */

import { expect, test, vi } from 'vitest';
import { need, press, textOf, textsOf } from '../support/screen';
import { type Server, cut, json, startServer } from '../support/server';
import { type Page, choose, close, dialog, fill, load, open, openPage, useBootstrap, write } from './customer-screen';

/** 긴급 호출 창이 전역에 두는 이름. */
const shared = window as unknown as { fomsUrgentCall?: { open: (call: Call) => void } };

const EDIT = 'POST /api/orders/77/request-revision/edit';
const CANCEL = 'POST /api/orders/77/cancel-transfer';
const file = (index: number) => ({ key: `키-${index}`, filename: `${index}.png` });
const REVISION = { files: [file(1), file(2)], note: '문 색을 바꿔 주세요', target_file_keys: ['그림-2'], target_drawing_keys: ['그림-1'] };

interface Sheet {
  page: Page;
  server: Server;
  root: HTMLElement;
}

async function editSheet(revision: object = REVISION): Promise<Sheet> {
  const page = await openPage();
  const server = startServer();
  const root = dialog('dwRevisionEditModal');
  const target = need<HTMLInputElement>(root, '[name="dw-edit-target"]');
  const other = target.cloneNode() as HTMLInputElement;
  target.value = '그림-1';
  other.value = '그림-2';
  target.after(other);
  fill(root, { 'data-order-id': '77', 'data-drawing-count': '2', 'data-edit-revision': JSON.stringify(revision) });
  server.on(EDIT, () => json({ success: true }));
  open(root);
  return { page, server, root };
}

function attach(root: Element, count: number): void {
  const files = Array.from({ length: count }, (_, index) => new File(['x'], `새-${index + 1}.png`));
  Object.defineProperty(need(root, '#dw-edit-new-files'), 'files', { configurable: true, value: files });
}

const targetsOf = (root: Element) => [...root.querySelectorAll<HTMLInputElement>('[name="dw-edit-target"]')].filter((input) => input.checked).map((input) => input.value);
const submit = (root: Element) => press(root, '[data-edit-submit]');

test('남긴 파일에 새 파일을 더해 고친 요청을 보낸다', async () => {
  const { page, server, root } = await editSheet();
  const uploaded: string[][] = [];
  window.fomsDrawingUploadRevisionFiles = async (files) => {
    uploaded.push(files.map((each) => each.name));
    expect(textOf(root, '[data-edit-status]')).toBe('사진·파일 1개 올리는 중이에요…');
    return [{ key: '새-키', filename: '새-1.png' }];
  };
  expect(need<HTMLTextAreaElement>(root, '#dw-edit-note').value).toBe(REVISION.note);
  expect(targetsOf(root)).toEqual(['그림-2']);
  expect(textsOf(root, '[data-edit-files] label')).toEqual(['1.png', '2.png']);
  choose(need<HTMLInputElement>(root, '[data-edit-keep-index="0"]'), false);
  write(need<HTMLTextAreaElement>(root, '#dw-edit-note'), ' 손잡이도 바꿔 주세요 ');
  attach(root, 1);
  await submit(root);
  expect(uploaded).toEqual([['새-1.png']]);
  expect(server.requests.map((sent) => sent.body)).toEqual([
    { note: '손잡이도 바꿔 주세요', files: [file(2), { key: '새-키', filename: '새-1.png' }], target_file_keys: ['그림-2'] },
  ]);
  expect(textOf(root, '[data-edit-status]')).toBe('');
  expect(page.moves).toEqual(['/erp/drawing-workbench/77?tab=requests']);
});

test('고른 파일이 없던 요청은 고른 도면을 체크해 둔다', async () => {
  const { root } = await editSheet({ ...REVISION, files: [], target_file_keys: [] });
  expect(targetsOf(root)).toEqual(['그림-1']);
  expect(textOf(root, '[data-edit-files]')).toBe('붙어 있는 파일이 없어요.');
});

test('적거나 고른 것이 모자라면 보내지 않고 까닭을 적는다', async () => {
  const { server, root } = await editSheet();
  const note = need<HTMLTextAreaElement>(root, '#dw-edit-note');
  write(note, '  ');
  await submit(root);
  expect(textOf(root, '[data-edit-error]')).toBe('요청 내용을 적어 주세요.');
  write(note, '내용');
  root.querySelectorAll<HTMLInputElement>('[name="dw-edit-target"]').forEach((input) => { choose(input, false); });
  await submit(root);
  expect(textOf(root, '[data-edit-error]')).toBe('도면이 2장 이상이면 어느 도면인지 꼭 골라요.');
  root.setAttribute('data-drawing-count', '1');
  attach(root, 1);
  await submit(root);
  expect(textOf(root, '[data-edit-error]')).toBe('파일을 올릴 수 없어요 — 화면을 새로고침한 뒤 다시 해 주세요.');
  expect(server.requests).toHaveLength(0);
});

test('도면이 한 장이면 고른 도면 없이 보낸다', async () => {
  const { server, root } = await editSheet({ ...REVISION, target_file_keys: [], target_drawing_keys: [] });
  root.setAttribute('data-drawing-count', '1');
  await submit(root);
  expect(server.requests.map((sent) => sent.body)).toEqual([{ note: REVISION.note, files: REVISION.files }]);
});

test('남긴 것과 새것을 더해 스무 개까지만 붙인다', async () => {
  const { server, root } = await editSheet({ ...REVISION, files: Array.from({ length: 18 }, (_, index) => file(index)) });
  window.fomsDrawingUploadRevisionFiles = async (files) => files.map((each) => ({ key: each.name }));
  attach(root, 3);
  await submit(root);
  expect(textOf(root, '[data-edit-error]')).toBe('사진·파일은 20개까지 붙일 수 있어요. 줄여 주세요.');
  attach(root, 2);
  await submit(root);
  expect((server.requests[0]?.body as { files: unknown[] }).files).toHaveLength(20);
});

test('새 파일을 다 올리지 못하면 요청을 보내지 않고 다시 누르게 한다', async () => {
  const { server, root } = await editSheet();
  window.fomsDrawingUploadRevisionFiles = async () => [{ key: '하나' }];
  attach(root, 2);
  await submit(root);
  expect(server.requests).toHaveLength(0);
  expect(textOf(root, '[data-edit-error]')).toBe('일부 파일을 올리지 못했어요. 다시 해 주세요.');
  expect(textOf(root, '[data-edit-status]')).toBe('');
  expect(need<HTMLButtonElement>(root, '[data-edit-submit]').disabled).toBe(false);
});

test('고친 요청이 거절되거나 끊기면 창에 까닭을 적는다', async () => {
  const { page, server, root } = await editSheet();
  server.on(EDIT, () => json({ success: false, message: '이미 반영했어요' }, 409));
  await submit(root);
  expect(textOf(root, '[data-edit-error]')).toBe('고치지 못했어요 — 이미 반영했어요');
  server.on(EDIT, () => cut);
  await submit(root);
  expect(textOf(root, '[data-edit-error]')).toBe('Failed to fetch');
  expect(page.moves).toEqual([]);
});

interface Call {
  orderId: string;
  team: string;
  message: string;
}

async function callPage(): Promise<{ page: Page; calls: Call[]; warn: HTMLElement; steps: string[] }> {
  const page = await openPage();
  const calls: Call[] = [];
  const warn = dialog('dwCancelWarnModal');
  fill(warn, { 'data-order-id': '77' });
  fill(need(warn, '[data-dw-urgent-call]'), { 'data-order-id': '', 'data-urgent-message': '확인해 주세요' });
  shared.fomsUrgentCall = { open: (call) => { calls.push(call); } };
  return { page, calls, warn, steps: useBootstrap() };
}

test('경고 창에서 긴급 호출을 누르면 그 창이 닫힌 뒤에 연다', async () => {
  const { calls, warn, steps } = await callPage();
  warn.classList.add('show');
  await press(warn, '[data-dw-urgent-call]');
  expect(steps).toEqual(['닫기 dwCancelWarnModal']);
  expect(calls).toEqual([]);
  close(warn);
  close(warn);
  expect(calls).toEqual([{ orderId: '77', team: 'SALES', message: '확인해 주세요' }]);
});

test('화면의 긴급 호출 단추는 바로 열고, 공용 창이 없으면 새로고침하라고 알린다', async () => {
  const { page, calls } = await callPage();
  const button = document.createElement('button');
  fill(button, { 'data-dw-urgent-call': '', 'data-order-id': '88', 'data-urgent-team': 'DRAWING' });
  document.body.prepend(button);
  await press(document, 'button[data-order-id="88"]');
  expect(calls).toEqual([{ orderId: '88', team: 'DRAWING', message: '' }]);
  delete shared.fomsUrgentCall;
  await press(document, 'button[data-order-id="88"]');
  expect(page.toasts).toEqual(['긴급 호출 창을 열 수 없어요. 화면을 새로고침해 주세요.']);
});

function cancelButton(pc: string, mobile: string): HTMLButtonElement {
  const button = document.createElement('button');
  fill(button, { 'data-customer-sent-text-pc': pc, 'data-customer-sent-text-mobile': mobile });
  return button;
}

test.each([
  ['PC', false, 'PC 글', '휴대폰 글', 'PC 글'],
  ['휴대폰', true, 'PC 글', '휴대폰 글', '휴대폰 글'],
  ['PC 글 없음', false, '', '휴대폰 글', '휴대폰 글'],
  ['휴대폰 글 없음', true, 'PC 글', '', 'PC 글'],
])('전달을 취소하려 하면 폭에 맞는 경고를 띄운다(%s)', async (_name, isNarrow, pc, mobile, shown) => {
  const { warn, steps } = await callPage();
  const query = vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: isNarrow } as MediaQueryList);
  expect(window.fomsDrawingCancelWarn?.(cancelButton(pc, mobile))).toBe(true);
  expect(query).toHaveBeenCalledWith('(max-width: 991.98px)');
  expect(textOf(warn, '[data-cancel-warn-text]')).toBe(shown);
  expect(steps).toEqual(['열기 dwCancelWarnModal']);
});

test('보낸 적이 없거나 경고 창이 없으면 부른 쪽이 묻게 한다', async () => {
  const { warn, steps } = await callPage();
  expect(window.fomsDrawingCancelWarn?.(cancelButton('', ''))).toBe(false);
  expect(window.fomsDrawingCancelWarn?.(null)).toBe(false);
  warn.remove();
  expect(window.fomsDrawingCancelWarn?.(cancelButton('글', ''))).toBe(false);
  expect(steps).toEqual([]);
});

test('[그래도 취소]는 전달을 한 번만 취소하고 진행 기록으로 간다', async () => {
  const { page, warn } = await callPage();
  const server = startServer();
  server.on(CANCEL, () => json({ success: true }));
  await load();
  await press(warn, '[data-cancel-transfer-confirm]');
  await press(warn, '[data-cancel-transfer-confirm]');
  expect(server.sentTo(CANCEL)).toHaveLength(1);
  expect(page.moves).toEqual(['/erp/drawing-workbench/77?tab=timeline']);
});

test('전달을 취소하지 못하면 경고 창에 까닭을 적고 단추를 푼다', async () => {
  const { page, warn } = await callPage();
  const server = startServer();
  server.on(CANCEL, () => json({ success: false, message: '이미 확정했어요' }, 409));
  await press(warn, '[data-cancel-transfer-confirm]');
  expect(textOf(warn, '[data-cancel-warn-error]')).toBe('이미 확정했어요');
  server.on(CANCEL, () => cut);
  await press(warn, '[data-cancel-transfer-confirm]');
  expect(textOf(warn, '[data-cancel-warn-error]')).toBe('전달 취소 중 오류가 났어요. 잠시 뒤 다시 눌러 주세요.');
  expect(need<HTMLButtonElement>(warn, '[data-cancel-transfer-confirm]').disabled).toBe(false);
  expect(page.moves).toEqual([]);
});
