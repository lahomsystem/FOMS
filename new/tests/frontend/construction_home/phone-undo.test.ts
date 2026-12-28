import { describe, expect, it } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { bodies, only, same } from './phone-screen';

const URL_UNDO = 'POST /api/orders/7/construction/undo';
const button = (action: string): string => `<button type="button" class="foms-btn" data-cons-undo="7" data-undo-id="31" data-undo-action="${action}"><i></i>취소</button>`;
const html = button('start');
const OK = json({ success: true });

describe('끝낸 일 취소', () => {
  it.each(['start', 'visit', 'complete', 'fail', 'as', 'as_again', '모르는 처리'])('%s 를 되돌리기 전에 옛것과 같은 글로 묻는다', async (action) => {
    const did = await same({ html: button(action), agree: false }, async ({ press }) => { await press('i'); });
    expect(only(did, 'confirm')).toHaveLength(1);
    expect(only(did, 'fetch')).toHaveLength(0);
  });

  it('열쇠를 머리글과 본문에 같이 넣어 보내고, 되면 화면을 다시 읽는다', async () => {
    const did = await same({ html, replies: { [URL_UNDO]: () => OK } }, async ({ press }) => { await press('button'); });
    expect(bodies(did)).toEqual([{ undo_id: '31', idempotency_key: 'cons-undo-7-31' }]);
    expect(only(did, 'fetch')[0]?.[3]).toMatchObject({ 'Idempotency-Key': 'cons-undo-7-31' });
    expect(only(did, 'reload')).toHaveLength(1);
  });

  it.each<[string, Reply, string]>([
    ['거절(409)', () => json({ success: false, message: '이미 다음 단계로 넘어갔습니다.', error: 'CONFLICT' }, 409), '이미 다음 단계로 넘어갔습니다.'],
    ['권한 없음(403)', () => json({ success: false, error: '권한이 없습니다.' }, 403), '권한이 없습니다.'],
    ['까닭 없는 거절(400)', () => json({ success: false }, 400), '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
    ['서버 오류 화면', () => page(500), '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
    ['끊김', () => cut, '인터넷 연결을 확인해 주세요.'],
  ])('%s 이면 까닭을 알리고 다시 누를 수 있다', async (_name, reply, text) => {
    const did = await same({ html, replies: { [URL_UNDO]: reply } }, async ({ press }) => {
      await press('button');
      await press('button');
    });
    expect(only(did, 'alert')).toEqual([[text], [text]]);
    expect(only(did, 'fetch')).toHaveLength(2);
  });

  it('보내는 중에 화면을 떠났다 돌아와 다시 눌러도 한 번만 보낸다', async () => {
    let wait = delayed();
    const did = await same({ html, replies: { [URL_UNDO]: () => wait.reply } }, async ({ press, comeBack }) => {
      wait = delayed();
      await press('button');
      await press('button');
      await comeBack();
      await press('button');
      wait.send(json({ success: false, error: '아직입니다.' }, 409));
    });
    expect(only(did, 'fetch')).toHaveLength(1);
    expect(only(did, 'alert')).toEqual([['아직입니다.']]);
  });

  it('답을 받은 뒤에는 돌아온 화면에서 다시 보낼 수 있다', async () => {
    const did = await same({ html, replies: { [URL_UNDO]: () => json({ success: false }, 409) } }, async ({ press, comeBack }) => {
      await press('button');
      await comeBack();
      await press('button');
    });
    expect(only(did, 'fetch')).toHaveLength(2);
  });

  it('누름을 멈추지 않아 문서에서 듣는 진동도 울린다', async () => {
    let heard = 0;
    const listen = (): void => { heard += 1; };
    document.addEventListener('click', listen);
    await same({ html, agree: false }, async ({ press }) => { await press('button'); });
    document.removeEventListener('click', listen);
    expect(heard).toBe(2);
  });
});
