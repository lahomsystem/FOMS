import { expect, onTestFinished, test, vi } from 'vitest';
import template from '../../../templates/partner_portal/partials/as_receive_modal.html?raw';
import { bindAsReceive } from '../../../frontend/partner_portal/order/as-receive';
import { need, plainHtml, press, settled, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page, startServer } from '../support/server';
import type { Server } from '../support/server';

const BASE = '/api/partner/orders/7/as';
const OPENED = `GET ${BASE}`;
const RECEIVE = `POST ${BASE}`;
const EDIT = `POST ${BASE}/edit`;
const FILES = `POST ${BASE}/files`;
const PUSH = `POST ${BASE}/push`;
const SUBMIT = '[data-pp-asm-submit]';
const RETRY = '[data-pp-asm-retry]';
const STATUS = '[data-pp-asm-status]';
const CONTENT = '#ppAsContent';
const LATER = '지금은 처리할 수 없습니다. 잠시 뒤 다시 시도해 주세요.';

const PHOTOS = [
  { id: 31, filename: '거실.jpg', is_image: true, thumb_url: '/thumb/31' },
  { id: 32, filename: '점검표.pdf', is_image: false, thumb_url: '' },
];
const NEW = { mode: 'new', order_id: 7, customer_name: '가나다', product: '붙박이장', construction_photos: PHOTOS };
const PREV = { ordinal: 1, received: '12-01', completed: null, symptom: '문이 내려앉음', rounds: 2 };
const AGAIN = { mode: 'reintake', order_id: 7, customer_name: '가나다', cycle_no: 2, prev: PREV };
const EDITING = { mode: 'edit', order_id: 7, customer_name: '가나다', content: '적어 둔 내용', push: { sent_label: '12-24 10:00' } };

interface Screen {
  box: HTMLElement;
  modal: HTMLElement;
  server: Server;
  /** 보낸 폼을 [주소, 이름, 값, 이름, 값 …] 으로 적은 것. 파일은 이름만 적는다. */
  forms: string[][];
  alerts: string[];
  reload: ReturnType<typeof vi.spyOn>;
  /** 올릴 파일 칸에 담긴 파일. */
  files: File[];
}

function recordForms(): string[][] {
  const forms: string[][] = [];
  const answer = window.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    if (init.body instanceof FormData) {
      forms.push([url, ...Array.from(init.body, ([name, value]) => [name, value instanceof File ? value.name : value]).flat()]);
    }
    return answer(url, init);
  });
  return forms;
}

function openScreen(): Screen {
  const box = document.createElement('div');
  const html = plainHtml(template).replace(/<(script|link)\b[^>]*>(<\/script>)?/g, '');
  box.innerHTML = `<button id="open" data-pp-as-open="${BASE}">AS</button><button id="push" data-pp-as-push="${BASE}/push">다시 보내기</button>${html}`;
  document.body.append(box);
  const files: File[] = [];
  vi.stubGlobal('fomsAsAttachmentOrder', {
    mount: () => ({
      addFiles: (added: File[]) => { files.push(...added); },
      getFiles: () => [...files],
      clear: () => { files.length = 0; },
    }),
  });
  const alerts: string[] = [];
  vi.stubGlobal('alert', (text: string) => { alerts.push(text); });
  const server = startServer();
  const forms = recordForms();
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
  const listen = vi.spyOn(document, 'addEventListener');
  bindAsReceive();
  const bound = listen.mock.calls.slice();
  onTestFinished(() => {
    bound.forEach(([name, handler]) => { document.removeEventListener(name, handler as EventListener); });
    box.remove();
    document.body.className = '';
    vi.restoreAllMocks();
  });
  return { box, modal: need(box, '[data-pp-asm]'), server, forms, alerts, reload, files };
}

async function openWith(view: object): Promise<Screen> {
  const screen = openScreen();
  screen.server.on(OPENED, () => json({ success: true, data: view }));
  await press(screen.box, '#open');
  return screen;
}

function write(modal: HTMLElement, selector: string, text: string): void {
  need<HTMLInputElement>(modal, selector).value = text;
}

const image = (name: string): File => new File(['그림'], name, { type: 'image/png' });

function pasteInto(target: HTMLElement, items: object[]): Event {
  const event = new Event('paste', { bubbles: true, cancelable: true });
  Object.defineProperty(event, 'clipboardData', { value: { items } });
  target.dispatchEvent(event);
  return event;
}

const pasted = (file: File, type = file.type): object => ({ kind: 'file', type, getAsFile: () => file });

test('처음 접수하는 창은 주문 이름과 완공 사진을 채우고 처음 접수에 쓰는 칸만 보인다', async () => {
  const { modal, server } = await openWith(NEW);
  expect(modal.hidden).toBe(false);
  expect(document.body.classList.contains('pp-asm-open')).toBe(true);
  expect(document.activeElement).toBe(need(modal, CONTENT));
  expect(server.sentTo(OPENED)).toHaveLength(1);
  expect(textOf(modal, '[data-pp-asm-title]')).toBe('AS 접수');
  expect(textOf(modal, '[data-pp-asm-order]')).toBe('#7 가나다 · 붙박이장');
  expect(textOf(modal, '[data-pp-asm-submit-label]')).toBe('AS 접수 확인');
  const shown = Array.from(modal.querySelectorAll<HTMLElement>('[data-pp-asm-show]')).filter((part) => !part.hidden);
  expect(shown.map((part) => part.dataset.ppAsmShow)).toEqual(['new reintake']);
});

test('완공 사진은 그림이나 파일 이름으로 늘어놓고 고른 장수를 알려 준다', async () => {
  const { modal } = await openWith(NEW);
  expect(need(modal, '[data-pp-asm-picks]').hidden).toBe(false);
  expect(need(modal, 'li:first-child img').getAttribute('src')).toBe('/thumb/31');
  expect(need(modal, 'li:first-child img').getAttribute('alt')).toBe('거실.jpg');
  expect(textsOf(modal, '.pp-photo__file')).toEqual(['점검표.pdf']);
  const boxes = Array.from(modal.querySelectorAll<HTMLInputElement>('[data-pp-asm-pick-list] input'));
  expect(boxes.map((box) => [box.value, box.getAttribute('aria-label')])).toEqual([['31', '거실.jpg 를 AS 에 붙이기'], ['32', '점검표.pdf 를 AS 에 붙이기']]);
  expect(textOf(modal, '[data-pp-asm-pick-count]')).toBe('');
  boxes.forEach((box) => { box.checked = true; box.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(textOf(modal, '[data-pp-asm-pick-count]')).toBe('· 2장 고름');
});

test('다시 접수하는 창은 지난 AS 가운데 값이 있는 줄만 보이고 지난 증상을 불러온다', async () => {
  const { modal } = await openWith(AGAIN);
  expect(textOf(modal, '[data-pp-asm-title]')).toBe('AS 재접수 · 2번째 AS');
  const rows = Array.from(modal.querySelectorAll<HTMLElement>('[data-pp-asm-prev]'));
  expect(rows.map((row) => (row.hidden ? null : textOf(row, '[data-pp-asm-val]')))).toEqual(['1번째 AS', '12-01', null, '문이 내려앉음', '2차까지 처리']);
  expect(need(modal, '[data-pp-asm-picks]').hidden).toBe(true);
  expect(need<HTMLTextAreaElement>(modal, CONTENT).value).toBe('');
  await press(modal, '[data-pp-asm-load-prev]');
  expect(need<HTMLTextAreaElement>(modal, CONTENT).value).toBe('문이 내려앉음');
  expect(need(modal, '[data-pp-asm-load-hint]').hidden).toBe(false);
});

test('지난 증상이 없으면 적던 내용을 건드리지 않는다', async () => {
  const { modal } = await openWith({ ...AGAIN, prev: null });
  write(modal, CONTENT, '적던 내용');
  await press(modal, '[data-pp-asm-load-prev]');
  expect(need<HTMLTextAreaElement>(modal, CONTENT).value).toBe('적던 내용');
  expect(need(modal, '[data-pp-asm-load-hint]').hidden).toBe(true);
});

test('다시 열면 앞서 적던 것을 비우고 고칠 때는 적어 둔 내용을 채운다', async () => {
  const { box, modal, server, files } = await openWith(AGAIN);
  write(modal, CONTENT, '적던 내용');
  write(modal, '#ppAsChangeNote', '적던 말');
  need<HTMLInputElement>(modal, '#ppAsRecurrence').checked = true;
  files.push(image('가.png'));
  server.on(OPENED, () => json({ success: true, data: EDITING }));
  await press(box, '#open');
  expect(textOf(modal, '[data-pp-asm-title]')).toBe('AS 접수 수정');
  expect(textOf(modal, '[data-pp-asm-pushed]')).toBe('AS방에는 12-24 10:00 에 보냈어요.');
  expect(textOf(modal, '[data-pp-asm-submit-label]')).toBe('고친 내용 저장');
  expect(need<HTMLTextAreaElement>(modal, CONTENT).value).toBe('적어 둔 내용');
  expect(need<HTMLInputElement>(modal, '#ppAsChangeNote').value).toBe('');
  expect(need<HTMLInputElement>(modal, '#ppAsRecurrence').checked).toBe(false);
  expect(files).toEqual([]);
});

test('접수할 수 없거나 서버가 거절하거나 연결이 끊기면 알림만 띄우고 창을 열지 않는다', async () => {
  const { box, modal, server, alerts } = await openWith({ mode: null });
  server.on(OPENED, () => json({ success: false, error: '볼 수 없는 주문입니다.' }, 403));
  await press(box, '#open');
  server.on(OPENED, () => page(502));
  await press(box, '#open');
  server.on(OPENED, () => cut);
  await press(box, '#open');
  expect(alerts).toEqual(['지금은 AS 를 접수할 수 없습니다. 시공이 끝난 주문만 받습니다.', '볼 수 없는 주문입니다.', LATER, 'Failed to fetch']);
  expect(modal.hidden).toBe(true);
});

test('취소와 Esc 로 닫고 접수하지 않았으면 화면을 새로 읽지 않는다', async () => {
  const { box, modal, reload } = await openWith(NEW);
  await press(modal, '.modal-footer [data-pp-asm-close]');
  expect(modal.hidden).toBe(true);
  expect(document.body.classList.contains('pp-asm-open')).toBe(false);
  await press(box, '#open');
  need(modal, CONTENT).dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  expect(modal.hidden).toBe(true);
  expect(reload).not.toHaveBeenCalled();
});

test('카메라와 갤러리에서 고른 파일을 올릴 칸에 담고 같은 파일을 다시 고를 수 있게 비운다', async () => {
  const { modal, files } = await openWith(NEW);
  const pick = (selector: string, picked: File[]): void => {
    const input = need<HTMLInputElement>(modal, selector);
    vi.spyOn(input, 'click').mockImplementation(() => {
      Object.defineProperty(input, 'files', { value: picked, configurable: true });
      input.dispatchEvent(new Event('change', { bubbles: true }));
    });
  };
  const emptied = vi.spyOn(need<HTMLInputElement>(modal, '#ppAsFiles'), 'value', 'set');
  pick('#ppAsFiles', [image('가.png')]);
  pick('.foms-photo-capture__gallery-input', [image('나.png'), image('다.png')]);
  await press(modal, '[data-action="camera"]');
  await press(modal, '[data-action="gallery"]');
  expect(files.map(({ name }) => name)).toEqual(['가.png', '나.png', '다.png']);
  expect(emptied.mock.calls).toEqual([['']]);
});

test('붙여넣은 그림만 담고 이름이 image.png 면 서로 다른 이름을 붙인다', async () => {
  const { modal, files } = await openWith(NEW);
  need(modal, CONTENT).blur();
  const area = need(modal, '[data-pp-asm-paste]');
  const text = { kind: 'string', type: 'text/plain', getAsFile: () => null };
  expect(pasteInto(area, [text]).defaultPrevented).toBe(false);
  expect(pasteInto(area, [text, pasted(image('image.png')), pasted(image('image.png')), pasted(image('현장.png'))]).defaultPrevented).toBe(true);
  expect(files.map(({ name }) => name.replace(/\d{13}/, '시각'))).toEqual(['paste-시각-1.png', 'paste-시각-2.png', '현장.png']);
});

test('글을 적는 칸에서 붙여넣으면 가로채지 않는다', async () => {
  const { modal, files } = await openWith(EDITING);
  for (const selector of [CONTENT, '#ppAsChangeNote']) {
    need(modal, selector).focus();
    expect(pasteInto(need(modal, selector), [pasted(image('현장.png'))]).defaultPrevented).toBe(false);
  }
  expect(files).toEqual([]);
});

test('꼭 적어야 하는 칸이 비어 있으면 보내지 않고 그 칸으로 데려간다', async () => {
  const { modal, forms } = await openWith(EDITING);
  write(modal, CONTENT, '  ');
  await press(modal, SUBMIT);
  expect(textOf(modal, STATUS)).toBe('AS 내용을 적어 주세요.');
  expect(need(modal, STATUS).classList.contains('pp-status--error')).toBe(true);
  expect(document.activeElement).toBe(need(modal, CONTENT));
  write(modal, CONTENT, '문이 안 닫힘');
  await press(modal, SUBMIT);
  expect(textOf(modal, STATUS)).toBe('바뀐 내용을 한 줄 적어 주세요.');
  expect(document.activeElement).toBe(need(modal, '#ppAsChangeNote'));
  expect(forms).toEqual([]);
});

test('파일 없이 접수하면 한 번에 보내고 잠시 뒤 화면을 새로 읽는다', async () => {
  const { modal, server, forms, reload } = await openWith(AGAIN);
  server.on(RECEIVE, () => json({ success: true, data: { reception_log_id: 'al_1', push_sent: true, push_note: 'AS방에 보냈습니다.' } }));
  write(modal, CONTENT, ' 또 내려앉음 ');
  need<HTMLInputElement>(modal, '#ppAsRecurrence').checked = true;
  const later = vi.spyOn(window, 'setTimeout');
  need(modal, SUBMIT).click();
  await vi.waitFor(() => { expect(textOf(modal, STATUS)).toBe('AS방에 보냈습니다.'); });
  expect(forms).toEqual([[BASE, 'content', '또 내려앉음', 'idempotency_key', expect.stringMatching(/^pp-as-\d{13}-[a-z0-9]{1,6}$/), 'recurrence', '1']]);
  expect(need<HTMLButtonElement>(modal, SUBMIT).disabled).toBe(true);
  expect(need(modal, RETRY).hidden).toBe(true);
  const [reloadLater] = later.mock.calls.find(([, wait]) => wait === 900)!;
  expect(reload).not.toHaveBeenCalled();
  (reloadLater as () => void)();
  expect(reload).toHaveBeenCalledTimes(1);
});

test('고친 내용은 고치는 주소로 바뀐 내용과 함께 보낸다', async () => {
  const { modal, server, forms } = await openWith(EDITING);
  server.on(EDIT, () => json({ success: true, data: { reception_log_id: 'al_1', push_sent: true, photo_error: '사진을 붙이지 못했습니다.' } }));
  write(modal, '#ppAsChangeNote', ' 문 2짝 ');
  await press(modal, SUBMIT);
  expect(forms).toEqual([[`${BASE}/edit`, 'content', '적어 둔 내용', 'idempotency_key', expect.any(String), 'change_note', '문 2짝']]);
  expect(textOf(modal, STATUS)).toBe('못 올린 파일: 사진을 붙이지 못했습니다.');
  expect(need(modal, STATUS).classList.contains('pp-status--error')).toBe(true);
});

test('파일이 있으면 접수한 뒤 차례대로 올리고 마지막에 AS방으로 보낸다', async () => {
  const { modal, server, forms, files } = await openWith(NEW);
  server.on(RECEIVE, () => json({ success: true, data: { reception_log_id: 'al_1' } }));
  server.on(FILES, () => json({ success: true }));
  server.on(PUSH, () => json({ success: true, data: { push_note: '보냈습니다.' } }));
  files.push(image('나.png'), image('가.png'));
  write(modal, CONTENT, '문이 안 닫힘');
  need<HTMLInputElement>(modal, 'input[value="32"]').checked = true;
  await press(modal, SUBMIT);
  await settled();
  expect(forms).toEqual([
    [BASE, 'content', '문이 안 닫힘', 'idempotency_key', expect.any(String), 'construction_photo_ids', '32', 'defer_push', '1'],
    [`${BASE}/files`, 'file', '나.png', 'as_log_id', 'al_1', 'sort_order', '0'],
    [`${BASE}/files`, 'file', '가.png', 'as_log_id', 'al_1', 'sort_order', '1'],
  ]);
  expect(server.requests[server.requests.length - 1]).toMatchObject({ method: 'POST', path: `${BASE}/push`, body: { change_note: '' } });
  expect(textOf(modal, STATUS)).toBe('보냈습니다.');
});

test('못 올린 파일이 있어도 나머지는 올리고 까닭을 알린 채 창을 남겨 둔다', async () => {
  const { modal, server, forms, files, reload } = await openWith(NEW);
  const big = new File(['영상'], '큰.mp4', { type: 'video/mp4' });
  Object.defineProperty(big, 'size', { value: 50 * 1024 * 1024 + 1 });
  files.push(big, image('나.png'), image('다.png'));
  server.on(RECEIVE, () => json({ success: true, data: { reception_log_id: 'al_1' } }));
  server.on(FILES, () => (forms.length === 4 ? json({ success: true }) : json({ success: false, error: '받을 수 없는 파일입니다.' }, 400)));
  server.on(PUSH, () => json({ success: true, data: {} }));
  write(modal, CONTENT, '문이 안 닫힘');
  const later = vi.spyOn(window, 'setTimeout');
  await press(modal, SUBMIT);
  await settled();
  expect(later.mock.calls.filter(([, wait]) => wait === 900)).toEqual([]);
  expect(server.sentTo(FILES)).toHaveLength(3);
  expect(textOf(modal, STATUS)).toBe('못 올린 파일: 큰.mp4 — 50MB 를 넘습니다, 나.png — 받을 수 없는 파일입니다.');
  await press(modal, '.modal-footer [data-pp-asm-close]');
  expect(reload).toHaveBeenCalledTimes(1);
});

test('AS방에 보내지 못하면 다시 보내는 단추를 내놓고 바뀐 내용을 함께 다시 보낸다', async () => {
  const { modal, server } = await openWith(EDITING);
  server.on(EDIT, () => json({ success: true, data: { reception_log_id: 'al_1', push_sent: false, push_note: '접수는 됐지만 보내지 못했습니다.' } }));
  server.on(PUSH, () => json({ success: false, error: '아직 보낼 수 없습니다.' }, 502));
  write(modal, '#ppAsChangeNote', '문 2짝');
  await press(modal, SUBMIT);
  expect(textOf(modal, STATUS)).toBe('접수는 됐지만 보내지 못했습니다.');
  expect(need(modal, RETRY).hidden).toBe(false);
  await press(modal, RETRY);
  expect(textOf(modal, STATUS)).toBe('아직 보낼 수 없습니다.');
  expect(need<HTMLButtonElement>(modal, RETRY).disabled).toBe(false);
  server.on(PUSH, () => json({ success: true, data: { push_note: '보냈습니다.' } }));
  await press(modal, RETRY);
  expect(textOf(modal, STATUS)).toBe('보냈습니다.');
  expect(need(modal, RETRY).hidden).toBe(true);
  expect(server.sentTo(PUSH).map(({ body }) => body)).toEqual([{ change_note: '문 2짝' }, { change_note: '문 2짝' }]);
});

test('접수를 거절당하면 까닭을 보이고 다시 누를 수 있다', async () => {
  const { modal, server } = await openWith(NEW);
  write(modal, CONTENT, '문이 안 닫힘');
  server.on(RECEIVE, () => json({ success: false, error: '이미 접수된 AS 입니다.' }, 409));
  await press(modal, SUBMIT);
  expect(textOf(modal, STATUS)).toBe('이미 접수된 AS 입니다.');
  expect(need<HTMLButtonElement>(modal, SUBMIT).disabled).toBe(false);
  server.on(RECEIVE, () => cut);
  await press(modal, SUBMIT);
  expect(textOf(modal, STATUS)).toBe('Failed to fetch');
  expect(need(modal, STATUS).classList.contains('pp-status--error')).toBe(true);
});

test('보내는 동안에는 닫히지 않고 두 번 보내지 않는다', async () => {
  const { box, modal, server } = await openWith(NEW);
  const answer = delayed();
  server.on(RECEIVE, () => answer.reply);
  write(modal, CONTENT, '문이 안 닫힘');
  await press(modal, SUBMIT);
  expect(textOf(modal, STATUS)).toBe('접수하는 중…');
  need<HTMLButtonElement>(modal, SUBMIT).disabled = false;
  await press(modal, SUBMIT);
  await press(modal, '.modal-footer [data-pp-asm-close]');
  await press(box, '#open');
  await press(box, '#push');
  expect(modal.hidden).toBe(false);
  expect(server.requests).toHaveLength(2);
  answer.send(json({ success: true, data: { push_sent: true } }));
  await settled();
});

test('화면에 있는 단추로 AS방에 다시 보내고 실패하면 단추를 되살린다', async () => {
  const { box, server, alerts, reload } = openScreen();
  server.on(PUSH, () => json({ success: false, error: '아직 보낼 수 없습니다.' }, 502));
  await press(box, '#push');
  expect(need<HTMLButtonElement>(box, '#push').disabled).toBe(false);
  server.on(PUSH, () => json({ success: true, data: {} }));
  await press(box, '#push');
  expect(server.requests[1]?.body).toEqual({});
  expect(alerts).toEqual(['아직 보낼 수 없습니다.', 'AS방에 보냈습니다.']);
  expect(reload).toHaveBeenCalledTimes(1);
});

test('스크립트가 두 번 실려도 창은 한 번만 묶인다', async () => {
  const { box, server } = openScreen();
  bindAsReceive();
  server.on(OPENED, () => json({ success: true, data: NEW }));
  await press(box, '#open');
  expect(server.sentTo(OPENED)).toHaveLength(1);
});
