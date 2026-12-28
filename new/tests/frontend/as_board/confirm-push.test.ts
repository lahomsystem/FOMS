import { describe, expect, it } from 'vitest';

import { fakeModals, runOld, type Note } from './confirm-kit';
import { board } from './pieces';
import { cut, expectSame, json, late, page, type Options, type Stage } from './support';

const OLD = 'static/js/cs/as-push-confirm.js';
const PREVIEW = 'GET /api/channel/push-preview';
const SEND = 'POST /api/channel/push-manual';
const SELECTED = '#as-push-confirm-selected';
const POOL = '#as-push-confirm-files';
const BUTTON = '#as-push-confirm-send';
const MODAL = `<div class="modal fade" id="asPushConfirmModal"><pre id="as-push-confirm-text"></pre><span id="as-push-confirm-count"></span>
  <p id="as-push-confirm-cap-hint" hidden>앞 20장만 채널톡에 첨부됩니다.</p><div id="as-push-confirm-selected"></div><div id="as-push-confirm-files"></div>
  <button type="button" class="btn btn-primary" id="as-push-confirm-send"><i class="fas fa-paper-plane"></i> 전송</button></div>`;
const AS = board('') + MODAL;
const ELSEWHERE = '<main id="other">다른 화면</main>';
const RESEND = '재전송 시 변경 내용을 적어 주세요.';
const file = (id: number, more: object = {}) => ({
  id, filename: `사진${id}.jpg`, source: 'AS 접수', url: `/files/${id}?a=1&b=2`, is_image: true, selected: true, ...more,
});
const FILES = [file(1), file(2), file(3, { is_image: false, filename: '"견적" <b>&.pdf', source: '' }), file(4, { selected: false })];
const preview = (files: object[] = FILES) => json({ success: true, text: '홍길동 AS\n<방문>', files });
const sent = json({ success: true, files_count: 3 });
const answers = (send: object = sent, shown: object = preview()): Options['answers'] =>
  ({ [PREVIEW]: shown, [SEND]: send } as Options['answers']);
let note: Note;
const tools: Options['tools'] = (record) => {
  note = record;
  return { bootstrap: fakeModals(record) };
};
const options = (more: Partial<Options> = {}): Options => ({ html: AS, scripts: [OLD], tools, answers: answers(), ...more });

/** 주문 화면처럼 창 이름으로 부르고, 돌아온 답을 적는다. */
async function call(stage: Stage, request: object | undefined = { orderId: 7 }): Promise<void> {
  const send = Reflect.get(window, 'fomsConfirmAndSendAsPush') as (value?: object) => Promise<unknown>;
  send(request).then((answer) => note('답', answer), (error: Error) => note('던짐', error.name));
  await stage.settle();
}
/**
 * 차례 바꾸기 버튼을 누른다. 버튼이 label 안에 있어 시험 화면(jsdom)은 체크 칸까지 눌러 버린다.
 * 진짜 브라우저는 label 안의 버튼을 눌러도 체크 칸을 건드리지 않으므로 누르는 동안만 막는다.
 */
async function nudge(stage: Stage, card: string, dir: -1 | 1): Promise<void> {
  const box = document.querySelector<HTMLInputElement>(`${card} input`)!;
  box.disabled = true;
  await stage.press(`${card} [data-dir="${dir}"]`);
  box.disabled = false;
}
const sends = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === SEND);
const answersIn = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === '답').map((one) => (one as unknown[])[1]);

describe('AS방 전송 확인 창', () => {
  it('글과 파일을 보여 주고 전송하면 창을 닫고 답을 준다', async () => {
    const { log, screens } = await expectSame(options(), async (stage) => {
      await call(stage);
      stage.keep();
      await stage.press(BUTTON);
    });
    expect(sends(log)).toHaveLength(1);
    expect(answersIn(log)).toEqual([{ success: true, files_count: 3 }]);
    expect(screens[0]).toContain('3건 전송');
  });

  it.each<[string, object[]]>([
    ['하나도 없을', []],
    ['모두 골라졌을', [file(1)]],
    ['하나도 안 골라졌을', [file(1, { selected: false })]],
    ['20장이 넘을', Array.from({ length: 22 }, (_, i) => file(i + 1))],
  ])('파일이 %s 때', async (_name, files) => {
    await expectSame(options({ answers: answers(sent, preview(files)) }), async (stage) => {
      await call(stage);
    });
  });

  it('빼고 되살리고 차례를 바꾼 대로 보낸다', async () => {
    const card = (id: number) => `.as-push-confirm__file[data-file-id="${id}"]`;
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      await stage.press(`${SELECTED} ${card(1)} input`);
      stage.keep();
      await stage.press(`${POOL} ${card(4)} input`);
      stage.keep();
      await nudge(stage, card(2), 1);
      await nudge(stage, card(4), -1);
      await nudge(stage, card(3), -1);
      await nudge(stage, card(3), -1);
      stage.keep();
      await stage.press(BUTTON);
    });
    expect((sends(log)[0] as unknown[])[2]).toMatchObject({ attachment_ids: [3, 4, 2] });
  });

  it('끌어다 놓아 차례를 바꾼다', async () => {
    const card = (id: number) => `${SELECTED} .as-push-confirm__file[data-file-id="${id}"]`;
    const drag = (name: string) => new Event(name, { bubbles: true, cancelable: true });
    await expectSame(options(), async (stage) => {
      await call(stage);
      // 끌기 시작한 적이 없으면 놓아도 그대로다.
      await stage.send(card(3), drag('drop'));
      stage.keep();
      for (const [from, to] of [[1, 3], [3, 2], [2, 2]] as const) {
        await stage.send(card(from), drag('dragstart'));
        note('덮기', await stage.send(card(to), drag('dragover')));
        note('놓기', await stage.send(card(to), drag('drop')));
        stage.keep();
      }
      await stage.send(card(1), drag('drop'));
      note('목록 밖', await stage.send(`${POOL} .as-push-confirm__file`, drag('dragover')));
      await stage.send(`${POOL} .as-push-confirm__file`, drag('drop'));
      await stage.send(`${POOL} .as-push-confirm__file`, drag('dragstart'));
    });
  });

  it.each<[string, object]>([
    ['거절', json({ success: false, error: '방이 없습니다.' })],
    ['message 로 거절', json({ success: false, message: '권한이 없습니다.' }, 403)],
    ['까닭 없는 거절', json({ success: false })],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('전송이 %s이면 답을 주고 창은 남는다', async (_name, send) => {
    await expectSame(options({ answers: answers(send) }), async (stage) => {
      await call(stage);
      await stage.press(BUTTON);
      stage.keep();
      await stage.press(BUTTON);
      await call(stage);
    });
  });

  it.each<[string, string, number]>([
    ['적으면 한 번 더 보낸다', '  방문일 변경 ', 2],
    ['안 적으면 창을 두고 그만둔다', '   ', 1],
  ])('이미 보낸 건이면 변경 내용을 묻고, %s', async (_name, reason, count) => {
    const send = [json({ success: false, error: RESEND }), sent];
    const { log } = await expectSame(options({ answers: answers(send), reason }), async (stage) => {
      await call(stage);
      await stage.press(BUTTON);
      stage.keep();
      await call(stage);
    });
    expect(sends(log)).toHaveLength(count);
  });

  it('변경 내용을 실어 불렀으면 다시 묻지 않는다', async () => {
    const { log } = await expectSame(options({ answers: answers(json({ success: false, error: RESEND })) }), async (stage) => {
      await call(stage, { orderId: '7', changeNote: '기사 변경' });
      await stage.press(BUTTON);
    });
    expect(sends(log)).toHaveLength(1);
  });

  it('보내는 동안 다시 누르거나 다시 불러도 한 번만 나간다', async () => {
    const { log } = await expectSame(options({ answers: answers(late(500, () => new Response('{"success":true}'))) }), async (stage) => {
      await call(stage);
      await stage.press(BUTTON);
      stage.keep();
      await stage.press(BUTTON);
      await call(stage);
      await stage.pass(500);
    });
    expect(sends(log)).toHaveLength(1);
  });

  it('창을 그냥 닫으면 취소로 답하고, 다시 열 수 있다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      await stage.send('#asPushConfirmModal', new Event('hidden.bs.modal', { bubbles: true }));
      await stage.press(BUTTON);
      await call(stage);
      await stage.press(BUTTON);
    });
    expect(answersIn(log)).toEqual([{ cancelled: true }, { success: true, files_count: 3 }]);
  });

  it.each<[string, object | undefined, Partial<Options>]>([
    ['주문 번호 없이', {}, {}],
    ['아무것도 없이', undefined, {}],
    ['미리보기를 거절당한 채', { orderId: 7 }, { answers: answers(sent, json({ success: false, message: '권한이 없습니다.' })) }],
    ['까닭 없이 거절당한 채', { orderId: 7 }, { answers: answers(sent, json({ success: false })) }],
    ['미리보기가 끊긴 채', { orderId: 7 }, { answers: answers(sent, cut) }],
    ['로그인 화면을 받은 채', { orderId: 7 }, { answers: answers(sent, page(200)) }],
    ['창이 없는 화면에서', { orderId: 7 }, { html: board('') }],
    ['창 도구가 없이', { orderId: 7 }, { tools: (record) => { note = record; return { bootstrap: { Toast: class {} } }; } }],
  ])('%s 부르면', async (_name, request, more) => {
    await expectSame(options(more), async (stage) => {
      await call(stage, request);
    });
  });
});

describe('AS방 전송 확인 창이 있는 화면을 옮기면', () => {
  it('새 화면에서도 앞서 기다리던 보내기가 있으면 같은 답을 주고, 화면을 떠난 뒤에도 같다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      await stage.swap(ELSEWHERE);
      await call(stage);
      await stage.swap(AS);
      await call(stage);
      stage.keep();
      await stage.press(BUTTON);
    });
    // 옛 화면은 문서에서 들으므로, 새로 그려진 창의 버튼으로도 기다리던 보내기가 나간다.
    expect(sends(log)).toHaveLength(1);
  });

  it('닫고 나서 화면을 떠났다가 부르면 창이 없다고 답하고, 돌아오면 다시 보낸다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      await stage.press(BUTTON);
      await stage.swap(ELSEWHERE);
      await call(stage);
      await stage.swap(AS);
      await call(stage);
      await stage.press(BUTTON);
    });
    expect(sends(log)).toHaveLength(2);
  });

  it('보내는 중에 화면을 옮겼다 와도 한 번만 나가고 답을 받는다', async () => {
    const { log } = await expectSame(options({ answers: answers(late(500, () => new Response('{"success":true}'))) }), async (stage) => {
      await call(stage);
      await stage.press(BUTTON);
      await stage.swap(ELSEWHERE);
      await stage.swap(AS);
      await call(stage);
      await stage.pass(500);
    });
    expect(sends(log)).toHaveLength(1);
  });
});

describe('옛 스크립트와 함께 있을 때 AS방 전송', () => {
  const once = async (stage: Stage): Promise<void> => {
    await call(stage);
    await nudge(stage, `${SELECTED} .as-push-confirm__file[data-file-id="1"]`, 1);
    stage.keep();
    await stage.press(BUTTON);
  };

  it('옛 스크립트가 먼저 켜졌으면 한 번만 옮기고 한 번만 보낸다', async () => {
    let drop = (): void => {};
    const { log } = await expectSame(options({ before: () => { drop = runOld(OLD); } }), async (stage) => {
      await once(stage);
      drop();
    });
    expect(sends(log)).toHaveLength(1);
  });

  it('새 화면을 켠 뒤 주문 화면이 옛 스크립트를 실어도 한 번만 보낸다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      const drop = runOld(OLD);
      await once(stage);
      drop();
    });
    expect(sends(log)).toHaveLength(1);
  });

  it('새 창을 한 번 쓴 뒤 옛 스크립트가 켜져도 한 번만 보낸다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      await once(stage);
      const drop = runOld(OLD);
      await once(stage);
      await stage.swap(AS);
      await once(stage);
      drop();
    });
    expect(sends(log)).toHaveLength(3);
  });
});

describe('AS방 전송 확인 창의 뒤늦은 일', () => {
  it('새 화면에서 한 번 보낸 뒤 옛 스크립트가 켜져도 같은 창에서 한 번씩만 나간다', async () => {
    let drop = (): void => {};
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      await stage.press(BUTTON);
      drop = runOld(OLD);
      await call(stage);
      // 두 스크립트가 함께 들으면 차례가 두 칸 밀린다.
      await nudge(stage, `${SELECTED} .as-push-confirm__file[data-file-id="1"]`, 1);
      stage.keep();
      await stage.press(BUTTON);
      drop();
    });
    expect(sends(log)).toHaveLength(2);
  });

  it('화면에서 떨어진 창이 늦게 닫혔다고 알려도 기다리던 보내기는 그대로다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      const modal = document.getElementById('asPushConfirmModal')!;
      await stage.swap(ELSEWHERE);
      modal.dispatchEvent(new Event('hidden.bs.modal', { bubbles: true }));
      await stage.settle();
      await call(stage);
    });
    expect(answersIn(log)).toEqual([{ cancelled: true }]);
  });
});
