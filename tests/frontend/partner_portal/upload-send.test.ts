import { expect, onTestFinished, test, vi } from 'vitest';
import { errorText, postJson, setStatus, uploadFiles, uploadOne, withOrderId } from '../../../frontend/partner_portal/upload/send';
import { need, settled, textOf } from '../support/screen';
import { cut, delayed, json, page, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

const SAVE = 'POST /orders';
const UPLOAD = 'POST /orders/7/files';
const FILES_URL = '/orders/7/files';
const TRY_LATER = '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.';

const fileOf = (name: string, type = 'image/jpeg') => new File([name], name, { type });

function openStatus(): HTMLElement {
  const box = document.createElement('div');
  box.id = 'ppStatus';
  document.body.append(box);
  onTestFinished(() => { box.remove(); });
  return box;
}

/** 서버 흉내에 더해, 보낸 요청의 머리글과 파일까지 적어 둔다. */
function listen(): { server: Server; sent: RequestInit[]; parts(): unknown[][] } {
  const server = startServer();
  const reply = window.fetch;
  const sent: RequestInit[] = [];
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => { sent.push(init); return reply(url, init); });
  const parts = () => sent.map(({ body }) => Array.from(body as FormData, ([key, value]) => [key, value instanceof File ? value.name : value]).flat());
  return { server, sent, parts };
}

/** 답을 차례대로 하나씩 준다. */
function inTurn(...replies: Reply[]): Reply {
  return (sent) => replies.shift()!(sent);
}

const accept: Reply = () => json({ success: true, data: null });

test('주문을 JSON 으로 보내고 답의 내용을 돌려준다', async () => {
  const { server, sent } = listen();
  server.on(SAVE, () => json({ success: true, data: { order_id: 7 } }));
  expect(await postJson('/orders', { memo: '빠르게' })).toEqual({ order_id: 7 });
  expect(server.sentTo(SAVE).map(({ body }) => body)).toEqual([{ memo: '빠르게' }]);
  expect(sent[0]).toMatchObject({ credentials: 'same-origin', headers: { 'Content-Type': 'application/json' } });
});

const refusals: [string, Reply, string, string][] = [
  ['까닭을 글로 적은 거절', () => json({ success: false, error: '이미 접수된 주문입니다.' }, 409), '이미 접수된 주문입니다.', '이미 접수된 주문입니다.'],
  ['까닭을 묶음으로 적은 거절', () => json({ success: false, error: { code: 'TOO_BIG', message: '파일이 너무 큽니다.' } }, 413), '파일이 너무 큽니다.', '파일이 너무 큽니다.'],
  ['묶음에 글이 없는 거절', () => json({ success: false, error: { code: 'X' } }, 500), TRY_LATER, '올리지 못했습니다.'],
  ['까닭 없는 거절', () => json({ success: false }), TRY_LATER, '올리지 못했습니다.'],
  ['JSON 이 아닌 답', () => page(502), TRY_LATER, '올리지 못했습니다.'],
];

test.each(refusals)('주문을 못 보내면(%s) 까닭을 던진다', async (_, reply, words) => {
  const { server } = listen();
  server.on(SAVE, reply);
  await expect(postJson('/orders', {})).rejects.toThrow(new Error(words));
});

test('인터넷이 끊겨 주문을 못 보내면 브라우저가 준 글을 그대로 던진다', async () => {
  const { server } = listen();
  server.on(SAVE, () => cut);
  await expect(postJson('/orders', {})).rejects.toThrow('Failed to fetch');
});

test('파일은 종류와 함께 보내고, 제품 사진에만 제품 차례를 붙인다', async () => {
  const { server, sent, parts } = listen();
  server.on(UPLOAD, accept);
  await uploadOne(FILES_URL, fileOf('도면.pdf'), 'draft', null);
  await uploadOne(FILES_URL, fileOf('싱크대.jpg'), 'photo', 0);
  expect(parts()).toEqual([
    ['file', '도면.pdf', 'kind', 'draft'],
    ['file', '싱크대.jpg', 'kind', 'photo', 'item_index', '0'],
  ]);
  expect(sent[0]).not.toHaveProperty('headers');
  expect(sent[0]?.credentials).toBe('same-origin');
});

test.each(refusals)('파일을 못 올리면(%s) 파일 이름과 까닭을 던진다', async (_, reply, __, words) => {
  const { server } = listen();
  server.on(UPLOAD, reply);
  await expect(uploadOne(FILES_URL, fileOf('거실.jpg'), 'photo', null)).rejects.toThrow(new Error(`거실.jpg: ${words}`));
});

test('올릴 때 사진은 줄이고 초안 도면은 PNG 로 둔다. 실패한 글에는 줄인 파일의 이름이 나온다', async () => {
  const { server, parts } = listen();
  const shrink = vi.fn(async (file: File, { pngToJpeg }: { pngToJpeg: boolean }) => (pngToJpeg ? fileOf('거실.jpg') : file));
  vi.stubGlobal('compressImageFile', shrink);
  server.on(UPLOAD, inTurn(accept, () => json({ success: false })));
  await uploadOne(FILES_URL, fileOf('도면.png'), 'draft', null);
  await expect(uploadOne(FILES_URL, fileOf('거실.png'), 'photo', null)).rejects.toThrow('거실.jpg: 올리지 못했습니다.');
  expect(parts().map(([, name]) => name)).toEqual(['도면.png', '거실.jpg']);
});

test('사진을 줄이지 못하면 원본을 올린다', async () => {
  const { server, parts } = listen();
  vi.stubGlobal('compressImageFile', () => Promise.reject(new Error('그릴 수 없는 사진')));
  server.on(UPLOAD, accept);
  await uploadOne(FILES_URL, fileOf('거실.png'), 'photo', null);
  expect(parts()).toEqual([['file', '거실.png', 'kind', 'photo']]);
});

test('공통 사진, 초안 도면, 제품 사진 차례로 올린다', async () => {
  openStatus();
  const { server, parts } = listen();
  server.on(UPLOAD, accept);
  const items = [{ index: 0, files: [fileOf('가.jpg'), fileOf('나.jpg')] }, { index: 2, files: [fileOf('다.jpg')] }];
  const failed = await uploadFiles(document.createElement('form'), FILES_URL, items, [[fileOf('현장.jpg'), 'photo'], [fileOf('초안.pdf'), 'draft']]);
  expect(failed).toEqual([]);
  expect(parts().map((part) => part.slice(1).join(' '))).toEqual([
    '현장.jpg kind photo', '초안.pdf kind draft', '가.jpg kind photo item_index 0', '나.jpg kind photo item_index 0', '다.jpg kind photo item_index 2',
  ]);
});

test('폼에 파일을 바로 고르는 칸이 있으면 그 파일을 먼저 올린다', async () => {
  const { server, parts } = listen();
  server.on(UPLOAD, accept);
  const form = document.createElement('form');
  form.innerHTML = '<input type="file" name="drafts"><input type="file" name="photos">';
  for (const input of form.querySelectorAll('input')) {
    const list = new DataTransfer();
    list.items.add(fileOf(`${input.name}.jpg`));
    input.files = list.files;
  }
  await uploadFiles(form, FILES_URL, [], [[fileOf('현장.jpg'), 'photo']]);
  expect(parts().map(([, name, , kind]) => `${name} ${kind}`)).toEqual(['photos.jpg photo', 'drafts.jpg draft', '현장.jpg photo']);
});

test('앞 파일의 답이 온 뒤에 다음 파일을 올리고, 몇 번째인지 보인다', async () => {
  openStatus();
  const { server, sent } = listen();
  const first = delayed();
  const second = delayed();
  server.on(UPLOAD, inTurn(() => first.reply, () => second.reply));
  const done = uploadFiles(document.createElement('form'), FILES_URL, [], [[fileOf('가.jpg'), 'photo'], [fileOf('나.jpg'), 'photo']]);
  await settled();
  expect(sent).toHaveLength(1);
  expect(textOf(document, '#ppStatus')).toBe('파일 올리는 중 1 / 2');
  first.send(json({ success: true }));
  await settled();
  expect(sent).toHaveLength(2);
  expect(textOf(document, '#ppStatus')).toBe('파일 올리는 중 2 / 2');
  second.send(json({ success: true }));
  expect(await done).toEqual([]);
});

test('거절당하거나 끊긴 파일이 있어도 나머지를 마저 올리고 실패한 글을 모아 돌려준다', async () => {
  const { server, sent } = listen();
  server.on(UPLOAD, inTurn(() => json({ success: false, error: '형식이 다릅니다.' }, 400), () => cut, accept));
  const failed = await uploadFiles(document.createElement('form'), FILES_URL, [], [
    [fileOf('가.jpg'), 'photo'], [fileOf('나.jpg'), 'photo'], [fileOf('다.jpg'), 'photo'],
  ]);
  expect(failed).toEqual(['가.jpg: 형식이 다릅니다.', '나.jpg: 전송이 중간에 끊겼습니다.']);
  expect(sent).toHaveLength(3);
});

test('올릴 파일이 없으면 아무것도 보내지 않고 상태 글도 그대로 둔다', async () => {
  openStatus().textContent = '저장하는 중…';
  const { sent } = listen();
  expect(await uploadFiles(document.createElement('form'), FILES_URL, [], [])).toEqual([]);
  expect(sent).toEqual([]);
  expect(textOf(document, '#ppStatus')).toBe('저장하는 중…');
});

test('상태 글은 오류일 때만 붉게 보이고, 상태 자리가 없는 화면에서는 아무 일도 없다', () => {
  setStatus('자리가 없다', true);
  const box = openStatus();
  setStatus('고객 이름을 넣어 주세요.', true);
  expect([box.textContent, box.className]).toEqual(['고객 이름을 넣어 주세요.', 'pp-status--error']);
  setStatus('저장하는 중…');
  expect([need(document, '#ppStatus').textContent, box.className]).toEqual(['저장하는 중…', '']);
});

test('주소의 0 자리만 주문 번호로 바꾼다', () => {
  expect(withOrderId('/api/partner/orders/0/files', 15)).toBe('/api/partner/orders/15/files');
  expect(withOrderId('/partner/orders/0', 15)).toBe('/partner/orders/15');
  expect(withOrderId('/partner/orders/10/files', 15)).toBe('/partner/orders/10/files');
  expect(withOrderId(null, 15)).toBe('');
});

test('답이 없으면 까닭도 빈 글이다', () => {
  expect(errorText(null)).toBe('');
});
