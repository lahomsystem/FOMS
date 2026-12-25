import { describe, expect, it, vi } from 'vitest';

import { fakeModals, runOld, type Note } from './confirm-kit';
import { board, table } from './pieces';
import { cut, expectSame, json, late, page, type Options, type Stage } from './support';

const OLD = ['static/js/orders/erp-as-cancel.js', 'static/js/orders/erp-as-close-no-visit.js'];
const CANCEL = 'POST /api/orders/7/as/cancel';
const CLOSE = 'POST /api/orders/7/as/close-no-visit';
const ELSEWHERE = '<main id="other">다른 화면</main>';
const SHEET = '<div data-foms-reason-sheet></div>';

const cancelButton = (order = '7') => `<button type="button" data-erp-as-cancel data-order-id="${order}">AS 접수 취소</button>`;
const closeButton = (visit = '2026-12-05', attrs = 'data-order-id="7"') =>
  `<button type="button" data-erp-as-close-no-visit data-visit-date="${visit}" ${attrs}>방문 없이 종료</button>`;
const inRow = table(`<tr data-order-id="7"><td>${closeButton('2026-01-09', '')}</td></tr>`);
const inModal = (button: string) => `<div class="modal fade show" id="asReceiveModal">${button}</div>`;

const ok = json({ success: true });
const answers = (answer: unknown = ok): Options['answers'] =>
  ({ [CANCEL]: answer, [CLOSE]: answer } as Options['answers']);

let note: Note;
/** 사유 시트에 마지막으로 넘긴 확인 함수. */
let submit: ((code: string, detail: string) => void) | null = null;
const sheet = {
  open(request: { onSubmit: (code: string, detail: string) => void }): void {
    const { onSubmit, ...shown } = request;
    submit = onSubmit;
    note('사유 시트', shown);
  },
};

function reloading(): void {
  vi.spyOn(window.location, 'reload').mockImplementation(() => { note('다시 읽기'); });
}

function options(html: string, more: Partial<Options> = {}, extra: Record<string, unknown> = {}): Options {
  submit = null;
  return {
    html: board(html),
    scripts: OLD,
    answers: answers(),
    reason: '  잘못 접수 ',
    before: reloading,
    tools: (record) => { note = record; return { ...extra }; },
    ...more,
  };
}
const withSheet = (html: string, more: Partial<Options> = {}, extra: Record<string, unknown> = {}): Options =>
  options(html + SHEET, more, { FomsReasonSheet: sheet, ...extra });

const answer = async (stage: Stage, detail: string): Promise<void> => {
  submit!('', detail);
  await stage.settle();
};
const logged = (log: unknown[], what: string) => log.filter((one) => (one as unknown[])[0] === what);

const KINDS = [
  { name: 'AS 접수 취소', button: cancelButton(), press: '[data-erp-as-cancel]', route: CANCEL },
  { name: '방문 없이 종료', button: closeButton(), press: '[data-erp-as-close-no-visit]', route: CLOSE },
];

describe.each(KINDS)('$name 단추를 옮기면', ({ button, press, route }) => {
  it('까닭을 적으면 한 번 보내고 화면을 다시 읽는다', async () => {
    const { log } = await expectSame(options(button), async (stage) => {
      await stage.press(press);
    });
    expect(logged(log, route)).toHaveLength(1);
    expect(logged(log, '다시 읽기')).toHaveLength(1);
  });

  it.each<[string, string | null]>([
    ['그만두면', null],
    ['빈 글이면', '   '],
    ['500자를 넘으면', '가'.repeat(501)],
    ['500자면', '가'.repeat(500)],
  ])('묻는 창에서 %s', async (_name, reason) => {
    await expectSame(options(button, { reason }), async (stage) => {
      await stage.press(press);
    });
  });

  it('사유 시트가 있으면 시트로 묻고 적은 글을 다듬어 보낸다', async () => {
    const { log } = await expectSame(withSheet(button), async (stage) => {
      await stage.press(press);
      await answer(stage, '  고객이 직접 고침 ');
    });
    expect(logged(log, '사유 시트')).toHaveLength(1);
    expect(logged(log, route)).toHaveLength(1);
  });

  it.each<[string, object]>([
    ['error 로 거절', json({ success: false, error: '권한이 없습니다.' }, 403)],
    ['message 로 거절', json({ success: false, message: '이미 끝난 AS 입니다.' }, 409)],
    ['까닭 없는 거절', json({ success: false })],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('답이 %s이면 알리고 단추를 되살린다', async (_name, reply) => {
    const { log } = await expectSame(options(button, { answers: answers(reply) }), async (stage) => {
      await stage.press(press);
      stage.keep();
      await stage.press(press);
    });
    expect(logged(log, route)).toHaveLength(2);
    expect(logged(log, '다시 읽기')).toHaveLength(0);
  });

  it('보내는 동안 또 눌러도 한 번만 나간다', async () => {
    const reply = late(100, () => new Response('{"success":true}'));
    const { log } = await expectSame(withSheet(button, { answers: answers(reply) }), async (stage) => {
      await stage.press(press);
      await answer(stage, '사유');
      await answer(stage, '사유');
      await stage.press(press);
      await stage.pass(100);
    });
    expect(logged(log, route)).toHaveLength(1);
  });

  it('창 안 단추면 창을 닫고 나서 묻는다', async () => {
    const make = (): Options => {
      const more = options(inModal(button));
      more.tools = (record) => {
        note = record;
        const bootstrap = fakeModals(record) as { Modal: { getOrCreateInstance(element: Element): unknown } };
        return { bootstrap };
      };
      more.before = () => {
        reloading();
        const { Modal } = Reflect.get(globalThis, 'bootstrap') as { Modal: { getOrCreateInstance(element: Element): unknown } };
        Modal.getOrCreateInstance(document.getElementById('asReceiveModal')!);
      };
      return more;
    };
    const { log } = await expectSame(make(), async (stage) => {
      await stage.press(press);
    });
    expect(logged(log, '창 닫기')).toHaveLength(1);
    expect(logged(log, route)).toHaveLength(1);
  });

  it.each<[string, () => unknown]>([
    ['곧 끝나면', () => Promise.resolve()],
    ['실패하면', () => Promise.reject(new Error('x'))],
    ['던지면', () => { throw new Error('x'); }],
    ['끝나지 않으면', () => new Promise(() => undefined)],
  ])('접수 초안 지우기가 %s 다시 읽는다', async (_name, clear) => {
    const store = { clear: (id: number) => { note('초안 지우기', [id, Reflect.get(window, '__erpAsReceiveDraftKey')]); return clear(); } };
    const more = options(button, {}, { fomsAsReceiveDraft: store });
    more.before = () => { reloading(); Reflect.set(window, '__erpAsReceiveDraftKey', '7:edit'); };
    const { log } = await expectSame(more, async (stage) => {
      await stage.press(press);
      stage.keep();
      await stage.pass(1499);
      note('1499', null);
      await stage.pass(1);
    });
    expect(logged(log, '다시 읽기')).toHaveLength(1);
  });

  it('사유 시트를 연 채 화면을 떠났다가 확인해도 한 번 보낸다', async () => {
    const { log } = await expectSame(withSheet(button), async (stage) => {
      await stage.press(press);
      await stage.swap(ELSEWHERE);
      await answer(stage, '사유');
    });
    expect(logged(log, route)).toHaveLength(1);
  });

  it('보내는 동안 화면을 옮겼다 와도 같고, 새 단추는 한 번만 듣는다', async () => {
    const reply = late(100, () => new Response('{"success":false,"error":"실패"}'));
    const { log } = await expectSame(options(button, { answers: answers(reply) }), async (stage) => {
      await stage.press(press);
      await stage.swap(ELSEWHERE);
      await stage.swap(board(button));
      await stage.pass(100);
      await stage.press(press);
      await stage.pass(100);
    });
    expect(logged(log, route)).toHaveLength(2);
  });

  it('옛 스크립트가 먼저 켜져 있으면 한 번만 보낸다', async () => {
    let drop: (() => void)[] = [];
    const more = options(button);
    more.before = () => { reloading(); drop = OLD.map(runOld); };
    const { log } = await expectSame(more, async (stage) => {
      await stage.press(press);
      drop.forEach((one) => one());
    });
    expect(logged(log, route)).toHaveLength(1);
  });

  it('새 화면 뒤에 옛 스크립트가 켜져도 한 번만 보낸다', async () => {
    const { log } = await expectSame(options(button), async (stage) => {
      const drop = OLD.map(runOld);
      await stage.press(press);
      await stage.swap(board(button));
      await stage.press(press);
      drop.forEach((one) => one());
    });
    expect(logged(log, route)).toHaveLength(2);
  });
});

describe('두 단추의 화면 글과 주문 번호', () => {
  it.each<[string, string]>([
    ['표의 줄에서 번호를 읽고', inRow],
    ['방문일이 없고', closeButton('')],
    ['방문일 꼴이 아니고', closeButton('내일')],
  ])('방문 없이 종료는 %s 안내 글을 만든다', async (_name, html) => {
    for (const make of [options, withSheet]) {
      await expectSame(make(html), async (stage) => {
        await stage.press('[data-erp-as-close-no-visit]');
        if (submit) await answer(stage, '사유');
      });
    }
  });

  it.each<[string, string, string]>([
    ['취소', cancelButton(''), '[data-erp-as-cancel]'],
    ['취소(음수)', cancelButton('-1'), '[data-erp-as-cancel]'],
    ['종료', closeButton('', ''), '[data-erp-as-close-no-visit]'],
  ])('주문 번호가 없으면 %s 단추는 묻지 않는다', async (_name, html, press) => {
    const { log } = await expectSame(options(html), async (stage) => {
      await stage.press(press);
    });
    expect(log.filter((one) => String((one as unknown[])[0]).startsWith('POST'))).toEqual([]);
    expect(logged(log, '묻기')).toHaveLength(0);
  });
});
