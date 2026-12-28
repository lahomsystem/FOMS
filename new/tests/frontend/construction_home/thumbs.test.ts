import { expect, test } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { ORDER, closeOld, openThumbs } from './gate-parts-screen';
import type { GateScreen } from './gate-parts-screen';

const ATTACHMENTS = `GET /api/orders/${ORDER}/attachments`;
const EVIDENCE = `DELETE /api/orders/${ORDER}/construction/evidence`;
const REMOVE = '[data-foms-cgate-remove]';
const TILE = '.foms-cgate-tile';
const REST = { before: [], after: [12], signature_att_id: null };
const SAVED = [
  { id: 11, filename: '거실.jpg', view_url: '/full/11', small_url: '/small/11', thumbnail_view_url: '/thumb/11' },
  { id: 12, filename: '문.jpg', view_url: '/full/12', thumbnail_view_url: '/thumb/12' },
  { id: 13, filename: '서랍.MOV', view_url: '/full/13', small_url: '/small/13' },
  { id: 14, filename: null, file_type: 'video', view_url: '/full/14' },
  { id: 15, filename: '전 <사진>.png', view_url: '/full/15' },
  { id: 99, filename: '남의 것.jpg', view_url: '/full/99' },
];
const saved: Reply = () => json({ success: true, attachments: SAVED });
const view = (attId: string) => ({ video: false, src: `/small/${attId}`, full: `/full/${attId}`, name: `${attId}.jpg`, attId });

const column = (screen: GateScreen, kind: string): HTMLElement => need(screen.sheet(), `[data-foms-cgate-thumbs="${kind}"]`);
const drawn = (screen: GateScreen): string => ['after', 'before'].map((kind) => column(screen, kind).innerHTML).join('|');

/** 같은 일을 옛 스크립트와 새 코드에 시키고, 남긴 것과 그린 것이 한 글자도 다르지 않은지 본다. */
async function same(scene: (screen: GateScreen) => Promise<void>, options: Parameters<typeof openThumbs>[1] = {}): Promise<string[]> {
  const logs: string[][] = [];
  for (const side of ['old', 'new'] as const) {
    const screen = await openThumbs(side, options);
    await scene(screen);
    await settled();
    logs.push([...screen.log, drawn(screen)]);
    closeOld();
  }
  expect(logs[1]).toEqual(logs[0]);
  return logs[1] ?? [];
}

test('올리는 중인 사진과 동영상은 × 를 감추고, 다 올라가면 번호를 단다', async () => {
  const log = await same(async (screen) => {
    const { thumbs } = screen;
    const photo = thumbs.addThumb(column(screen, 'after'), 'after', { video: false, src: 'blob:1', full: '', name: '거실 "큰".jpg', attId: '' });
    thumbs.addThumb(column(screen, 'before'), 'before', { video: true, src: 'blob:2', full: '', name: '', attId: '' });
    thumbs.addThumb(column(screen, 'before'), 'before', { video: false, src: '', full: '', name: '', attId: '' });
    screen.log.push(drawn(screen), String(column(screen, 'before').querySelector('video')?.muted));
    thumbs.finishThumb(photo, '31');
  });
  expect(log[0]).toContain('foms-cgate-tile is-uploading');
  expect(log[2]).toContain('data-att-id="31"');
});

test('창을 다시 열면 증빙에 적힌 사진 가운데 아직 없는 것만 그린다', async () => {
  const log = await same(async (screen) => {
    screen.server.on(ATTACHMENTS, saved);
    screen.thumbs.addThumb(column(screen, 'after'), 'after', view('12'));
    screen.thumbs.seedThumbs(screen.sheet(), ORDER, { after: [11, 12, 13, 14, 404], before: [15] });
  });
  expect(log[0]).toBe(`GET /api/orders/${ORDER}/attachments?category=construction same-origin `);
  expect(log[1]?.match(/data-att-id="\d+"/g)).toEqual(['12', '11', '13', '14', '15'].map((id) => `data-att-id="${id}"`));
});

test.each([[null], [undefined], [{}], [{ before: null, after: [] }]])('증빙에 사진이 없으면(%j) 서버를 부르지 않는다', async (evidence) => {
  const log = await same(async (screen) => { screen.thumbs.seedThumbs(screen.sheet(), ORDER, evidence); });
  expect(log).toEqual(['|']);
});

test.each<[string, Reply]>([
  ['끊김', () => cut], ['거절 403', () => json({ success: false }, 403)], ['거절', () => json({ success: false })], ['success 칸 없음', () => json({ attachments: SAVED })],
  ['JSON 이 아닌 답', () => page(200)], ['목록 없음', () => json({ success: true })],
])('앞서 올린 사진을 못 받으면(%s) 말없이 비워 둔다', async (_name, reply) => {
  const log = await same(async (screen) => {
    screen.server.on(ATTACHMENTS, reply);
    screen.thumbs.seedThumbs(screen.sheet(), ORDER, { after: [11] });
  });
  expect(log.slice(1)).toEqual(['|']);
});

test('사진을 받는 사이 다른 주문 창으로 바뀌면 그리지 않는다', async () => {
  const log = await same(async (screen) => {
    const { reply, send } = delayed();
    screen.server.on(ATTACHMENTS, () => reply);
    screen.thumbs.seedThumbs(screen.sheet(), ORDER, { after: [11] });
    screen.sheet().setAttribute('data-order-id', '8');
    send(json({ success: true, attachments: SAVED }));
  });
  expect(log.slice(1)).toEqual(['|']);
});

test('사진을 누르면 같은 칸의 사진을 모두 넘겨 볼 수 있게 크게 연다', async () => {
  const log = await same(async (screen) => {
    screen.server.on(ATTACHMENTS, saved);
    screen.thumbs.seedThumbs(screen.sheet(), ORDER, { after: [11, 13, 14], before: [15] });
    await settled();
    await press(column(screen, 'after'), `${TILE}:nth-child(3) .foms-cgate-thumb`);
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(column(screen, 'before'), TILE).dispatchEvent(click);
    screen.log.push(String(click.defaultPrevented));
  });
  expect(log[1]).toBe('크게 2 [{"view_url":"/full/11","filename":"거실.jpg"},{"view_url":"/full/13","filename":"서랍.MOV"},{"view_url":"/full/14","filename":"video.mp4"}]');
  expect(log[2]).toContain('크게 0 [{"view_url":"/full/15"');
  expect(log[3]).toBe('true');
});

test('이름에 확장자가 없는 동영상은 크게 볼 때 붙여 준다', async () => {
  const log = await same(async (screen) => {
    screen.thumbs.addThumb(column(screen, 'after'), 'after', { video: true, src: '/s', full: '/f', name: '현장', attId: '1' });
    await press(column(screen, 'after'), TILE);
  });
  expect(log[0]).toContain('"filename":"현장.mp4"');
});

test.each([403, 200])('지우면 증빙에서 뺀 뒤 첨부를 지우고, 첨부의 답(%i)은 보지 않는다', async (status) => {
  const log = await same(async (screen) => {
    screen.server.on(EVIDENCE, () => json({ success: true, data: REST }));
    screen.server.on(`DELETE /api/orders/${ORDER}/attachments/11`, () => json({ success: status === 200 }, status));
    for (const id of ['11', '12']) screen.thumbs.addThumb(column(screen, 'after'), 'after', view(id));
    await press(screen.sheet(), REMOVE);
  });
  expect(log.slice(0, 3)).toEqual([
    `DELETE /api/orders/${ORDER}/construction/evidence same-origin {"kind":"after","attachment_id":11}`,
    `증빙 ${ORDER} true ${JSON.stringify(REST)}`,
    `DELETE /api/orders/${ORDER}/attachments/11 same-origin `,
  ]);
  expect(log).toHaveLength(4);
  expect(log[3]).not.toContain('data-att-id="11"');
});

test.each<[string, boolean, Reply, string]>([
  ['거절 400', true, () => json({ success: false, error: '시공 사진이 아닙니다.' }, 400), '시공 사진이 아닙니다.'],
  ['거절 403', true, () => json({ success: false }, 403), '권한이 없습니다.'],
  ['거절 409', true, () => json({ success: false, message: '이미 끝난 주문입니다.' }, 409), '이미 끝난 주문입니다.'],
  ['끊김', true, () => cut, '네트워크 오류가 발생했습니다. 다시 시도하세요.'],
  ['공용 저장 없이 끊김', false, () => cut, '네트워크 오류가 발생했습니다.'],
  ['공용 저장 없이 까닭 없는 거절', false, () => json({ success: false }, 400), '사진을 지우지 못했습니다. 다시 눌러 주세요.'],
])('지우지 못하면(%s) 알리고 사진을 남기며, 다시 누를 수 있다', async (_name, sender, reply, text) => {
  const log = await same(async (screen) => {
    screen.server.on(EVIDENCE, reply);
    screen.thumbs.addThumb(column(screen, 'before'), 'before', view('15'));
    await press(screen.sheet(), REMOVE);
    await press(screen.sheet(), REMOVE);
  }, { sender });
  expect(log.filter((line) => line === `알림 ${text}`)).toHaveLength(2);
  expect(log.filter((line) => line.startsWith('DELETE'))).toHaveLength(2);
  expect(log.slice(-1)[0]).toContain('class="foms-cgate-tile"');
});

test('두 번 눌러도 한 번만 지우고, 지울 것이 없는 칸은 보내지 않는다', async () => {
  const log = await same(async (screen) => {
    const { reply, send } = delayed();
    screen.server.on(EVIDENCE, () => reply);
    screen.server.on(`DELETE /api/orders/${ORDER}/attachments/11`, () => json({ success: true }));
    screen.thumbs.addThumb(column(screen, 'after'), 'after', view('11'));
    screen.thumbs.addThumb(column(screen, 'before'), 'before', view(''));
    await press(column(screen, 'before'), REMOVE);
    await press(column(screen, 'after'), REMOVE);
    screen.log.push(drawn(screen));
    await press(column(screen, 'after'), REMOVE);
    send(json({ success: true }));
  });
  expect(log[1]).toContain('foms-cgate-tile is-removing');
  expect(log.filter((line) => line.includes('/evidence'))).toHaveLength(1);
  expect(log[2]).toBe(`증빙 ${ORDER} true {}`);
});

test('지우는 사이 화면을 떠났다 돌아와도 하던 일을 끝내고, 돌아온 화면에서는 한 번만 지운다', async () => {
  const log = await same(async (screen) => {
    const { reply, send } = delayed();
    screen.server.on(EVIDENCE, () => reply);
    for (const id of ['11', '12']) screen.server.on(`DELETE /api/orders/${ORDER}/attachments/${id}`, () => json({ success: true }));
    screen.thumbs.addThumb(column(screen, 'after'), 'after', view('11'));
    await press(screen.sheet(), REMOVE);
    await screen.reopen();
    send(json({ success: true, data: REST }));
    await settled();
    screen.thumbs.addThumb(column(screen, 'after'), 'after', view('12'));
    await press(screen.sheet(), TILE);
    await press(screen.sheet(), REMOVE);
  });
  expect(log.map((line) => line.split(' ').slice(0, 3).join(' '))).toEqual([
    `DELETE /api/orders/${ORDER}/construction/evidence same-origin`, `증빙 ${ORDER} false`, `DELETE /api/orders/${ORDER}/attachments/11 same-origin`,
    '크게 0 [{"view_url":"/full/12","filename":"12.jpg"}]',
    `DELETE /api/orders/${ORDER}/construction/evidence same-origin`, `증빙 ${ORDER} true`, `DELETE /api/orders/${ORDER}/attachments/12 same-origin`, '|',
  ]);
});

test('창 밖에 있는 같은 이름의 칸은 건드리지 않는다', async () => {
  const log = await same(async (screen) => {
    screen.sheet().insertAdjacentHTML('beforebegin', '<span class="foms-cgate-tile" id="outside"></span>');
    await press(document, '#outside');
    await press(screen.sheet(), '.foms-cgate-group__title');
  });
  expect(log).toEqual(['|']);
});

test('지울 때 더 붙는 머리글은 되풀이를 막는 열쇠 하나이고 요청마다 다르다', async () => {
  const screen = await openThumbs('new');
  screen.server.on(EVIDENCE, () => json({ success: true, data: REST }));
  screen.server.on(`DELETE /api/orders/${ORDER}/attachments/11`, () => json({ success: true }));
  screen.thumbs.addThumb(column(screen, 'after'), 'after', view('11'));
  await press(screen.sheet(), REMOVE);
  const [first, second] = screen.headers;
  expect(first).toEqual({ 'Content-Type': 'application/json', 'Idempotency-Key': expect.any(String) });
  expect(second).toEqual({ 'Idempotency-Key': expect.any(String) });
  expect(first?.['Idempotency-Key']).not.toBe(second?.['Idempotency-Key']);
});
