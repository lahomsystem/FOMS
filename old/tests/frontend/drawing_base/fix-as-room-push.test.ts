/** AS 도면을 도면방으로 보내기. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. 채널톡 주소는 서버 흉내가 받는다. */
import { describe, expect, it } from 'vitest';
import { json, page, type Reply, startServer } from '../support/server';
import { answer, run, runAgain } from './fix-screen';

const PUSH = 'POST /api/channel/push-manual';
const ASK = '채널톡 도면방에 [AS] AS 도면을 보내요.\n담당 영업 개인방에도 같이 가요.';
const ASK_REASON = '이미 보낸 AS 도면이에요. 다시 보내는 까닭을 적어 주세요. (예: 손잡이 위치 고침)';
const BODY = { order_id: 7, push_kind: 'drawing_room', as_drawing: true };
const DONE = json({ success: true, message: '보냈습니다.' });
const NO_ROOM = json({ success: false, error: 'manager_room_unresolved', message: '담당자 방이 없어요.' }, 409);
const AGAIN = json({ success: false, message: '재전송 사유를 적어 주세요.' }, 400);

describe.each(['옛', '새'] as const)('%s 도면방으로 보내기', (side) => {
  /** 답을 차례대로 준다. */
  async function open(...replies: ReturnType<Reply>[]) {
    const server = startServer();
    const { send } = await run(side, 'FomsAsRoomPush');
    server.on(PUSH, () => {
      const reply = replies.shift();
      if (!reply) throw new Error('답을 정하지 않은 보내기입니다.');
      return reply;
    });
    const toasts: unknown[][] = [];
    const toast = (...args: unknown[]): void => { toasts.push(args); };
    return { send, toast, toasts, bodies: () => server.requests.map((sent) => sent.body) };
  }

  it('물어보고 그만두면 보내지 않는다', async () => {
    const { send, bodies } = await open(DONE);
    const asked = answer('confirm', false);
    expect(await send(7)).toBe(false);
    expect(asked).toEqual([ASK]);
    expect(bodies()).toEqual([]);
  });

  it('보내겠다고 하면 AS 표시를 실어 보내고 알린다', async () => {
    const { send, toast, toasts, bodies } = await open(DONE);
    answer('confirm', true);
    expect(await send('7', { toast })).toBe(true);
    expect(bodies()).toEqual([BODY]);
    expect(toasts).toEqual([['보냈습니다.', undefined]]);
  });

  it('부르는 쪽이 이미 물었으면 다시 묻지 않고, 알림 자리가 없으면 알림 창으로 알린다', async () => {
    const { send } = await open(json({ success: true }));
    const asked = answer('confirm');
    const alerts = answer('alert', undefined);
    expect(await send(7, { skipConfirm: true })).toBe(true);
    expect(asked).toEqual([]);
    expect(alerts).toEqual(['도면방에 [AS] AS 도면을 보냈어요.']);
  });

  it('담당자 방이 없으면 공용 도면방에만 보낼지 묻는다', async () => {
    const { send, toast, bodies } = await open(NO_ROOM, DONE);
    const asked = answer('confirm', true);
    expect(await send(7, { skipConfirm: true, toast })).toBe(true);
    expect(asked).toEqual(['담당자 방이 없어요.\n공용 도면방에만 보낼까요?']);
    expect(bodies()).toEqual([BODY, { ...BODY, allow_without_manager_room: true }]);
  });

  it('공용 도면방에만 보내지 않겠다고 하면 알리지 않고 그친다', async () => {
    const { send, toast, toasts, bodies } = await open(json({ error: 'manager_room_unresolved' }, 409));
    const asked = answer('confirm', false);
    expect(await send(7, { skipConfirm: true, toast })).toBe(false);
    expect(asked).toEqual(['담당자 개인방을 찾지 못했어요.\n공용 도면방에만 보낼까요?']);
    expect(bodies()).toHaveLength(1);
    expect(toasts).toEqual([]);
  });

  it('이미 보낸 도면이면 까닭을 물어 500자까지 싣는다', async () => {
    const { send, toast, bodies } = await open(AGAIN, DONE);
    const asked = answer('prompt', `  ${'가'.repeat(600)} `);
    expect(await send(7, { skipConfirm: true, toast })).toBe(true);
    expect(asked).toEqual([ASK_REASON]);
    expect(bodies()).toEqual([BODY, { ...BODY, change_note: '가'.repeat(500) }]);
  });

  it.each([null, '   '])('까닭을 적지 않으면(%j) 다시 보내지 않는다', async (reason) => {
    const { send, toast, toasts, bodies } = await open(AGAIN);
    answer('prompt', reason);
    expect(await send(7, { skipConfirm: true, toast })).toBe(false);
    expect(bodies()).toHaveLength(1);
    expect(toasts).toEqual([]);
  });

  it('담당자 방이 없고 이미 보낸 도면이면 두 가지를 모두 싣는다', async () => {
    const { send, toast, bodies } = await open(NO_ROOM, AGAIN, DONE);
    answer('confirm', true);
    answer('prompt', '문짝 고침');
    expect(await send(7, { skipConfirm: true, toast })).toBe(true);
    expect(bodies()[2]).toEqual({ ...BODY, allow_without_manager_room: true, change_note: '문짝 고침' });
  });

  it.each([
    ['까닭이 적힌 거절', json({ success: false, message: 'AS 도면이 없어요.', error: 'x' }, 400), 'AS 도면이 없어요.'],
    ['이름만 적힌 거절', json({ success: false, error: 'forbidden' }, 403), 'forbidden'],
    ['상태가 다른 재전송 글', json({ success: false, message: '재전송' }, 500), '재전송'],
    ['상태가 다른 담당자 방 거절', json({ success: false, error: 'manager_room_unresolved' }, 400), 'manager_room_unresolved'],
    ['까닭이 다른 409', json({ success: false, error: 'busy' }, 409), 'busy'],
    ['JSON 이 아닌 답', page(502), '도면방에 보내지 못했어요.'],
    ['빈 답', json(null), '도면방에 보내지 못했어요.'],
    ['끊긴 인터넷', () => { throw new TypeError('Failed to fetch'); }, '인터넷 연결을 확인해 주세요.'],
  ])('%s은 되묻지 않고 실패로 알린다', async (_, reply, text) => {
    const { send, toast, toasts, bodies } = await open(reply);
    expect(await send(7, { skipConfirm: true, toast })).toBe(false);
    expect(toasts).toEqual([[text, { error: true }]]);
    expect(bodies()).toHaveLength(1);
  });

  it('이름이 이미 있으면 덮지 않는다', async () => {
    const first = await run(side, 'FomsAsRoomPush');
    await runAgain(side, 'FomsAsRoomPush');
    expect(window.FomsAsRoomPush).toBe(first);
  });
});
