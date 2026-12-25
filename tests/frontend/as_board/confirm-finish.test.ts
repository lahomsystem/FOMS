import { afterEach, describe, expect, it } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { board } from './pieces';
import { cut, expectSame, json, late, page, type Options, type Stage } from './support';

const OLD = 'static/js/cs/as-finish-ask.js';
const ASKED = 'GET /api/orders/7/as/finish-ask';
const AS = board('<div class="modal" id="host"></div>');
const ELSEWHERE = '<main id="other">다른 화면</main>';
const YES = '.foms-as-finish__btn--yes';
const NO = '.foms-as-finish__btn:not(.foms-as-finish__btn--yes)';

interface FinishAsk {
  ask(orderId: number, host?: Element | null): Promise<string>;
  resultNote(answer: string, data?: object | null): string;
}

const yes = json({ success: true, data: { ask: true } });
let note: Note;
const own = ['showModal', 'close'] as const;

/** 시험 화면에는 `<dialog>` 를 열고 닫는 일이 없어 흉내 낸다. `plain` 이면 없는 브라우저다. */
function dialogs(plain = false): void {
  const proto = window.HTMLDialogElement.prototype;
  if (plain) {
    Object.defineProperty(proto, 'showModal', { configurable: true, value: undefined });
    return;
  }
  Object.defineProperty(proto, 'showModal', {
    configurable: true,
    value(this: HTMLElement) { this.setAttribute('open', ''); note('창', this.parentElement?.id || this.parentElement?.tagName); },
  });
  Object.defineProperty(proto, 'close', {
    configurable: true,
    value(this: HTMLElement) { this.removeAttribute('open'); this.dispatchEvent(new Event('close')); },
  });
}

afterEach(() => {
  for (const name of own) Reflect.deleteProperty(window.HTMLDialogElement.prototype, name);
});

const options = (more: Partial<Options> = {}): Options => ({
  html: AS,
  scripts: [OLD],
  answers: { [ASKED]: yes },
  tools: (record) => { note = record; return {}; },
  before: () => dialogs(),
  ...more,
});

const api = (): FinishAsk => Reflect.get(window, 'FomsAsFinishAsk') as FinishAsk;

/** 주문 화면처럼 창 이름으로 부르고, 돌아온 답을 적는다. */
async function call(stage: Stage, host: string | null = null): Promise<void> {
  api().ask(7, host ? document.querySelector(host) : null).then((answer) => note('답', answer));
  await stage.settle();
}
const answersIn = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === '답').map((one) => (one as unknown[])[1]);

describe('시공 완료를 묻는 창을 옮기면', () => {
  it.each<[string, string]>([['네', YES], ['아니요', NO]])('%s 를 누르면 창을 걷고 답을 준다', async (_name, button) => {
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage);
      stage.keep();
      await stage.press(button);
    });
    expect(answersIn(log)).toEqual([button === YES ? 'yes' : 'no']);
  });

  it('바깥 창 안에 붙이고, Esc 는 밖으로 새지 않고, 그냥 닫으면 cancel 이다', async () => {
    const { log } = await expectSame(options(), async (stage) => {
      await call(stage, '#host');
      const seen = (): void => { note('바깥에서 들음'); };
      document.getElementById('host')!.addEventListener('keydown', seen);
      await stage.key(YES, 'Escape');
      await stage.key(YES, 'Enter');
      stage.keep();
      (document.querySelector('dialog') as HTMLDialogElement).close();
      await stage.settle();
    });
    expect(answersIn(log)).toEqual(['cancel']);
    expect(log.filter((one) => (one as unknown[])[0] === '바깥에서 들음')).toHaveLength(1);
  });

  it.each<[string, object]>([
    ['묻지 말라고 하면', json({ success: true, data: { ask: false } })],
    ['거절하면', json({ success: false, error: '권한이 없습니다.' }, 403)],
    ['로그인 화면을 주면', page(200)],
    ['끊기면', cut],
  ])('서버가 %s 창 없이 no 다', async (_name, reply) => {
    const { log } = await expectSame(options({ answers: { [ASKED]: reply } as Options['answers'] }), async (stage) => {
      await call(stage);
    });
    expect(answersIn(log)).toEqual(['no']);
  });

  it.each<[boolean]>([[true], [false]])('창 요소를 못 여는 브라우저는 확인 창으로 묻는다(%s)', async (confirmed) => {
    const { log } = await expectSame(options({ before: () => dialogs(true), confirms: [confirmed] }), async (stage) => {
      await call(stage);
    });
    expect(answersIn(log)).toEqual([confirmed ? 'yes' : 'no']);
  });

  it('접수 결과에 붙일 글이 같다', async () => {
    await expectSame(options(), () => {
      for (const data of [{ main_flow_closed: true }, { main_flow_closed: false }, {}, null, undefined]) {
        for (const answer of ['yes', 'no', 'cancel']) note('글', api().resultNote(answer, data));
      }
    });
  });

  it('화면을 떠난 뒤에 불러도, 답을 기다리다 떠나도 같다', async () => {
    const { log } = await expectSame(options({ answers: { [ASKED]: [late(100, () => new Response('{"success":true,"data":{"ask":true}}')), yes] } }), async (stage) => {
      await call(stage);
      await stage.swap(ELSEWHERE);
      await stage.pass(100);
      await stage.press(YES);
      await call(stage);
      await stage.press(NO);
      await stage.swap(AS);
      await call(stage);
      await stage.press(YES);
    });
    expect(answersIn(log)).toEqual(['yes', 'no', 'yes']);
  });

  it.each<[string, boolean]>([['먼저', true], ['나중에', false]])('옛 스크립트가 %s 켜져도 창은 하나다', async (_name, first) => {
    let drop = (): void => {};
    let kept: FinishAsk | undefined;
    const before = (): void => {
      dialogs();
      if (first) drop = runOld(OLD);
    };
    const { log } = await expectSame(options({ before }), async (stage) => {
      if (!first) drop = runOld(OLD);
      kept = api();
      await stage.swap(AS);
      note('처음 것 그대로', api() === kept);
      await call(stage);
      note('창 수', document.querySelectorAll('dialog').length);
      await stage.press(YES);
      drop();
    });
    expect(answersIn(log)).toEqual(['yes']);
  });
});
