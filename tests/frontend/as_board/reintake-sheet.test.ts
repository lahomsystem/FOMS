/** 휴대폰에서 AS 를 다시 접수하는 서랍. */
import { describe, expect, it, vi } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { choose } from './photo-events';
import { board } from './pieces';
import { BARE, opener, SHEET, UNKNOWN } from './sheet-pieces';
import { cut, expectSame, json, late, page, type Options, type Stage } from './support';

const OLD = 'static/js/cs/as-reintake-sheet.js';
const OLD_ASK = 'static/js/cs/as-finish-ask.js';
const ASKED = 'GET /api/orders/7/as/finish-ask';
const SEND = 'POST /api/orders/7/as/register';
const OPEN = '.as-reintake-btn';
const CONTENT = '[data-as-reintake-content]';
const SUBMIT = '[data-as-reintake-submit]';
const FILES = '[data-as-reintake-files]';
const AS = board(opener() + UNKNOWN + BARE + SHEET);
const ELSEWHERE = '<main id="other">다른 화면</main>';
const done = (more: object = {}) => json({ success: true, cycle_no: 3, is_new_cycle: true, reception_log_id: 41, ...more });
const asked = (ask = false) => json({ success: true, data: { ask } });
const PHOTOS = [new File(['1'], '가.jpg', { type: 'image/jpeg' }), new File(['2'], '나.mp4', { type: 'video/mp4' })];

let note: Note = () => undefined;

interface Upload {
  files: File[];
  onUploadProgress(info: { done: number; total: number }): void;
}

/** 올리는 함수 흉내. `ms` 뒤에 `ok` 개가 됐다고 답한다. */
const uploading = (ok: number, ms = 0) => async (request: Upload): Promise<object> => {
  note('올리기', { ...request, files: request.files.map((one) => one.name), onUploadProgress: undefined });
  request.onUploadProgress({ done: 1.4, total: request.files.length });
  if (ms) await new Promise((resolve) => { setTimeout(resolve, ms); });
  return { ok, total: request.files.length };
};

/** 확인 창을 흉내 낸다. `showModal` 이 없으면 브라우저 확인 창으로 묻는다. */
function dialogs(showModal: (() => void) | undefined): void {
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: showModal });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', {
    configurable: true,
    value(this: HTMLDialogElement) { this.dispatchEvent(new Event('close')); },
  });
}

/** 서랍을 여닫는 일을 적는다. */
function offcanvas(): object {
  const open = (element: Element) => ({ show: () => note('서랍 열기', element.id), hide: () => note('서랍 닫기', element.id) });
  return { getOrCreateInstance: open, getInstance: open };
}

interface Setup {
  answers?: Options['answers'];
  upload?: ReturnType<typeof uploading> | null;
  more?: Partial<Options>;
}

function setup({ answers = {}, upload = uploading(2), more = {} }: Setup = {}): Options {
  const { before, ...rest } = more;
  return {
    html: AS,
    answers: { [ASKED]: asked(), [SEND]: done(), ...answers },
    scripts: [OLD_ASK, OLD],
    tools: (given) => {
      note = given;
      return upload ? { fomsUploadOrderAttachmentsBatch: upload } : {};
    },
    before: () => {
      Object.assign(Reflect.get(window, 'bootstrap') as object, { Offcanvas: offcanvas() });
      vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      before?.();
    },
    ...rest,
  };
}

async function write({ press, put }: Stage, text = ' 문이 안 닫혀요 '): Promise<void> {
  await press(OPEN);
  await put(CONTENT, text, 'input');
}

async function submit(stage: Stage): Promise<void> {
  await write(stage);
  await stage.press(SUBMIT);
}

const sends = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === SEND);
const text = (log: unknown[]) => JSON.stringify(log);

describe('다시 접수 서랍 열기', () => {
  it('누른 카드의 값으로 채우고, 조금 뒤 글 칸에 초점을 준다', async () => {
    const { log } = await expectSame(setup(), async ({ press, keep, pass }) => {
      await press(OPEN);
      keep();
      await pass(320);
      keep();
      await press('[data-order-id="8"][data-as-reintake-open]');
      keep();
      await press('[data-order-id="9"][data-as-reintake-open]');
    });
    expect(text(log)).toContain('shipment-settings');
  });

  it('고르고 적은 것은 다시 열면 비운다', async () => {
    await expectSame(setup(), async (stage) => {
      const { press, put, send, keep } = stage;
      await write(stage);
      await press('[data-as-reintake-recurrence]');
      await press('[data-as-reintake-fault]');
      await put('[data-as-reintake-worker]', '김철수');
      await press('[data-as-reintake-billing="paid"] b');
      await put('[data-as-reintake-amount]', '5000');
      await send(FILES, choose(FILES, ...PHOTOS));
      await press('[data-as-reintake-photo]');
      keep();
      await press(OPEN);
    });
  });

  it('처음에 목록을 못 불러왔으면 서랍을 열 때 다시 묻는다', async () => {
    const names = json({ success: true, settings: { construction_workers: ['김철수', '김철수', ''], as_technicians: [{ name: '홍길동' }] } });
    const { log, screens } = await expectSame(setup({ answers: { 'GET /api/erp/shipment-settings': [cut, names] } }), async ({ press }) => {
      await press(OPEN);
    });
    expect(text(log).split('shipment-settings').length).toBe(3);
    expect(screens[0]).toContain('value="홍길동"');
  });

  it('기사 목록이 이미 있으면 다시 묻지 않는다', async () => {
    const { log } = await expectSame(setup(), async ({ press }) => { await press(OPEN); });
    expect(text(log).split('shipment-settings').length).toBe(2);
  });

  it.each([['거절', json({ success: false })], ['로그인 화면', page(200)], ['끊김', cut]])('기사 목록 답이 %s이면 그냥 둔다', async (_name, answer) => {
    await expectSame(setup({ answers: { 'GET /api/erp/shipment-settings': answer } }), async ({ press }) => { await press(OPEN); });
  });

  it('서랍을 여는 도구가 없으면 열지 않는다', async () => {
    await expectSame({ html: AS, scripts: [OLD] }, async ({ press }) => { await press(OPEN); });
  });
});

describe('다시 접수 보내기', () => {
  it('적지 않으면 보내지 않고 알려 준다', async () => {
    const { log } = await expectSame(setup(), async (stage) => {
      await write(stage, '   ');
      await stage.press(SUBMIT);
    });
    expect(sends(log)).toHaveLength(0);
  });

  it('고른 것을 모두 싣고 사진을 올린 뒤 미완료 탭으로 간다', async () => {
    const { log } = await expectSame(setup({ more: { query: '?tab=completed&mine=1&q=%ED%99%8D&sort_dir=asc&billing=paid&page=2' } }), async (stage) => {
      const { press, put, send } = stage;
      await write(stage);
      await press('[data-as-reintake-recurrence]');
      await press('[data-as-reintake-fault]');
      await put('[data-as-reintake-worker]', ' 김철수, ,이영희 ');
      await press('[data-as-reintake-billing="paid"]');
      await put('[data-as-reintake-amount]', '50000');
      await send(FILES, choose(FILES, ...PHOTOS));
      await press(SUBMIT);
    });
    expect(text(log)).toContain('3번째 AS로 접수했어요.');
    expect(text(log)).toContain('"amount":50000');
  });

  it('접수했다는 알림은 2초 뒤에 닫힌다', async () => {
    const { log } = await expectSame(setup(), async (stage) => {
      await write(stage);
      await stage.press(SUBMIT);
      await stage.pass(1999);
      expect(text(stage.log())).not.toContain('알림 닫기');
      await stage.pass(1);
    });
    expect(text(log)).toContain('알림 닫기');
  });

  it.each([['유상인데 금액이 0', 'paid', '0'], ['유상인데 금액이 빈칸', 'paid', ''], ['무상인데 금액을 적음', 'free', '100']])('%s', async (_name, kind, amount) => {
    const { log } = await expectSame(setup(), async (stage) => {
      await write(stage);
      await stage.press(`[data-as-reintake-billing="${kind}"]`);
      await stage.put('[data-as-reintake-amount]', amount);
      await stage.press(SUBMIT);
    });
    expect(text(log)).not.toContain('"amount"');
  });

  it.each([
    ['같은 건에 덧붙임', done({ is_new_cycle: false })],
    ['첫 건', done({ cycle_no: 1 })],
    ['거절', json({ success: false, message: '이미 열린 AS 가 있습니다.' }, 409)],
    ['까닭 없는 거절', json({ success: false })],
    ['빈 답', json(null)],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('저장 답이 %s일 때', async (_name, answer) => {
    await expectSame(setup({ answers: { [SEND]: answer } }), submit);
  });

  it.each([['하나가 실패', uploading(1)], ['던짐', async () => { throw new Error('올리기 실패'); }], ['없음', null]])('사진 올리는 일이 %s', async (_name, upload) => {
    await expectSame(setup({ upload }), async (stage) => {
      await write(stage);
      await stage.send(FILES, choose(FILES, ...PHOTOS));
      await stage.press(SUBMIT);
    });
  });

  it('알림 띠가 없으면 휴대폰 알림, 그것도 없으면 경고 창으로 알린다', async () => {
    const html = AS.replace('id="saveToast"', 'id="noToast"');
    await expectSame(setup({ more: { html } }), submit);
    const { log } = await expectSame(setup({ more: { html, before: () => { vi.stubGlobal('fomsShowToast', (said: string) => note('폰 알림', said)); } } }), submit);
    expect(text(log)).toContain('폰 알림');
  });

  it.each([['네, 됐다', true, true], ['네, 못 했다', true, false], ['아니요', false, false]])('시공 완료를 묻는 창: %s', async (_name, yes, closed) => {
    const options = setup({ answers: { [ASKED]: asked(true), [SEND]: done({ main_flow_closed: closed }) }, more: { confirms: [yes], before: () => { dialogs(undefined); } } });
    const { log } = await expectSame(options, submit);
    expect(text(log).includes('finish_construction')).toBe(yes);
  });

  it('묻는 창을 닫으면 접수하지 않고 단추를 다시 푼다', async () => {
    const before = (): void => { dialogs(() => undefined); };
    const { log } = await expectSame(setup({ answers: { [ASKED]: asked(true) }, more: { before } }), async (stage) => {
      await submit(stage);
      stage.keep();
      (document.querySelector('dialog') as HTMLDialogElement).close();
      await stage.settle();
    });
    expect(sends(log)).toHaveLength(0);
  });

  it('보내는 동안 다시 눌러도 한 번만 보낸다', async () => {
    const { log } = await expectSame(setup({ answers: { [SEND]: late(500, done()) } }), async (stage) => {
      await submit(stage);
      stage.keep();
      await stage.send(SUBMIT, new MouseEvent('click', { bubbles: true }));
      await stage.pass(500);
    });
    expect(sends(log)).toHaveLength(1);
  });
});

describe('보내는 동안 화면을 옮기면', () => {
  it('돌아와 다시 눌러도 두 번 접수하지 않고, 끝난 뒤에는 다시 보낼 수 있다', async () => {
    const { log } = await expectSame(setup({ answers: { [SEND]: [late(500, done()), done()] } }), async (stage) => {
      await submit(stage);
      await stage.swap(ELSEWHERE);
      await stage.swap(AS);
      await submit(stage);
      stage.keep();
      await stage.pass(500);
      stage.keep();
      await submit(stage);
    });
    expect(sends(log)).toHaveLength(2);
  });

  it('다른 화면에 있는 동안 올리기가 끝나도 알리고 옮겨 간다', async () => {
    await expectSame(setup({ upload: uploading(1, 500) }), async (stage) => {
      await write(stage);
      await stage.send(FILES, choose(FILES, ...PHOTOS));
      await stage.press(SUBMIT);
      await stage.swap(ELSEWHERE);
      await stage.pass(500);
    });
  });
});

describe('옛 서랍 스크립트가 함께 있으면', () => {
  it.each([['먼저 켜졌으면', true], ['나중에 켜지면', false]])('%s 한 번만 열고 한 번만 보낸다', async (_name, first) => {
    let drop = (): void => undefined;
    const before = (): void => { if (first) drop = runOld(OLD); };
    const { log } = await expectSame(setup({ more: { scripts: [OLD_ASK], before } }), async (stage) => {
      if (!first) drop = runOld(OLD);
      await submit(stage);
      drop();
    });
    expect(sends(log)).toHaveLength(1);
    expect(text(log).split('서랍 열기').length).toBe(2);
  });
});
