/** 펜으로 적은 최종 도면이 빠지는 전달을 되묻는 함수. 옛 스크립트와 새 엔트리가 같은 일을 하는지 본다. */
import { describe, expect, it } from 'vitest';
import { answer, run } from './fix-screen';

const LOST = { success: false, message: '까닭', data: { code: 'PEN_FINAL_LOST', warnings: [{ text: '1번', ident: 'pen:a' }, { text: '2번', ident: 'pen:b' }] } };

describe.each(['옛', '새'] as const)('%s 스크립트', (side) => {
  async function sendWith(answers: object[], body: object, ...says: boolean[]): Promise<{ got: unknown; bodies: object[]; asked: string[] }> {
    const { send } = await run(side, 'FomsPenFinal');
    const asked = answer('confirm', ...says);
    const bodies: object[] = [];
    const got = await send((sending) => { bodies.push(sending); return Promise.resolve(answers.shift() ?? null); }, { ...body });
    return { got, bodies, asked };
  }

  it('알고도 보내겠다고 하면 물어본 도면을 앞의 것에 더해 다시 보낸다', async () => {
    const seen = await sendWith([LOST, { success: true }], { note: '메모', ack_worked: ['sheet:s1'] }, true);
    expect(seen).toEqual({
      got: { success: true }, asked: ['1번\n2번\n\n그래도 보낼까요?'],
      bodies: [{ note: '메모', ack_worked: ['sheet:s1'] }, { note: '메모', ack_worked: ['sheet:s1', 'pen:a', 'pen:b'] }],
    });
  });

  it('그만두면 다시 보내지 않고 그만두었다고 답한다', async () => {
    const { got, bodies } = await sendWith([LOST], { note: '' }, false);
    expect([got, bodies.length]).toEqual([{ success: false, cancelled: true, message: '' }, 1]);
  });

  it.each([[{ success: true }], [{ success: false, message: '권한 없음' }], [{ success: false, data: { code: 'WORKED_DRAWING' } }], [null]])('그 밖의 답 %j 은 묻지 않고 그대로 준다', async (reply) => {
    const { got, asked } = await sendWith(reply ? [reply] : [], {});
    expect([got, asked]).toEqual([reply, []]);
  });
});
