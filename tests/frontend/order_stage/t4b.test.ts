/** 단계 바꾸기 창을 열고, 보내고, 단추를 잇는 일이 옛 스크립트와 똑같은지 견준다. */

import { describe, expect, it, vi } from 'vitest';
import modalTemplate from '../../../templates/order_rules/shared/erp_stage_override_modal.html?raw';
import sheetTemplate from '../../../templates/partials/shared/foms_reason_sheet.html?raw';
import oldAdminText from '../../../static/js/foms/foms-admin-override.js?raw';
import sheetText from '../../../static/js/foms/foms-reason-sheet.js?raw';
import oldStageText from '../../../static/js/orders/erp-stage-override.js?raw';
import type { BulkHandlers, OpenOptions, OrderPage, PickedOrder, StageAnswer } from '../../../frontend/order_stage/override/types';
import { need, plainHtml } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { nextTurn } from '../support/turn';

interface StageTool {
  openModal(options?: OpenOptions | null): Promise<StageAnswer>;
  interceptStatusChange(id: number, from: string, to: string, onDone?: (ok: boolean) => void): boolean;
  interceptBulkStatusChange(items: PickedOrder[] | null, to: string, handlers?: BulkHandlers): boolean;
  noteCurrentStage(code: string): void;
  noteServerStage(code: string): void;
}
type Page = Omit<OrderPage, 'bootstrap'> & { FOMS_STAGE_OVERRIDE?: StageTool; bootstrap?: unknown };
const screen = window as unknown as Page;
type Answer = () => Response;

const OPEN_BUTTON = '<button id="open" class="d-none" data-erp-stage-override-open data-order-id="7" data-drawing-status="RETURNED"></button>';
const STAGE_FIELD = `<select id="erp-workflow-stage">${
  ['RECEIVED', 'MEASURE', 'DRAWING', 'CONFIRM', 'PRODUCTION', 'CS', 'COMPLETED', 'AS_RECEIVED', 'AS'].map((code) => `<option>${code}</option>`).join('')
}</select>`;
const SCREEN = '<i data-erp-order-id="7"></i>' + plainHtml(sheetTemplate) + plainHtml(modalTemplate) + OPEN_BUTTON + STAGE_FIELD;

// 까닭 창은 문서에 듣기를 한 번만 묶으므로 여기서 한 번 싣는다
new Function(sheetText)();

/** 부트스트랩 창을 흉내 낸다. 닫을 때 진짜처럼 신호를 먼저 보낸다. */
function fakeBootstrap(log: unknown[]): unknown {
  const made = new Map<Element, { show(): void; hide(): void }>();
  return {
    Modal: {
      getInstance: (element: Element) => made.get(element) ?? null,
      getOrCreateInstance(element: Element) {
        const modal = {
          show: () => { log.push('창 열림'); element.classList.add('show'); },
          hide: () => {
            element.dispatchEvent(new Event('hide.bs.modal'));
            log.push('창 닫힘');
            element.classList.remove('show');
          },
        };
        if (!made.has(element)) made.set(element, modal);
        return made.get(element);
      },
    },
  };
}

/** 시험 하나가 화면에서 하는 일. 일어난 일은 log 에 차례로 남는다. */
interface Act {
  log: unknown[];
  tool: StageTool;
  /** 다음 요청의 답. 먼저 넣은 것부터 쓴다. */
  answers: (Answer | Promise<Answer>)[];
  /** `confirm` 창의 답. 비면 '확인'을 누른 것으로 친다. */
  confirms: boolean[];
  /** 창에 적고 실행을 누른다. */
  submit(to?: string | null, reason?: string, agreed?: boolean): Promise<void>;
  /** 화면을 새것으로 갈아 끼운다. `again` 이면 스크립트도 다시 실린다. */
  swap(again: boolean): Promise<void>;
  cancel(): void;
  look(): void;
}
/** 옛 스크립트는 아무도 안 듣는 거절을 남긴다. 시험이 그것 때문에 멈추지 않게 듣는 이를 하나 둔다. */
class HeardPromise<T> extends Promise<T> {
  static override get [Symbol.species](): PromiseConstructor { return Promise; }

  constructor(run: (resolve: (value: T | PromiseLike<T>) => void, reject: (reason?: unknown) => void) => void) {
    super(run);
    this.then(undefined, () => undefined);
  }
}
type Kind = '옛' | '새';

async function loadStart(kind: Kind): Promise<() => void> {
  if (kind === '옛') {
    return () => { new Function(oldAdminText)(); new Function('Promise', oldStageText)(HeardPromise); };
  }
  vi.resetModules();
  const admin = await import('../../../frontend/order_stage/override/admin-ask');
  const wire = await import('../../../frontend/order_stage/override/wire');
  return () => { admin.startAdminOverride(); wire.startStageOverride(); };
}

function snapshot(): unknown {
  const values = Array.from(document.querySelectorAll<HTMLInputElement>('[id^="erp-stage-override"], #erp-workflow-stage'))
    .map((node) => [node.id, node.value, node.checked, node.disabled]);
  return [document.body.innerHTML, values];
}

/** 한쪽 스크립트로 처음부터 끝까지 해 보고 일어난 일을 돌려준다. */
async function runOne(kind: Kind, steps: (act: Act) => void | Promise<void>, prepare: () => void): Promise<unknown[]> {
  const log: unknown[] = [];
  const answers: Act['answers'] = [];
  const confirms: boolean[] = [];
  const listened = vi.spyOn(document, 'addEventListener');
  const spies = [
    vi.spyOn(window.location, 'reload').mockImplementation(() => { log.push('새로 읽기'); }),
    vi.spyOn(crypto, 'randomUUID').mockReturnValue('11111111-1111-4111-8111-111111111111'),
  ];
  vi.stubGlobal('alert', (text: string) => { log.push(['알림', text]); });
  vi.stubGlobal('confirm', (text: string) => { log.push(['물음', text]); return confirms.shift() ?? true; });
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    log.push(['보냄', url, init.method, init.headers, init.body]);
    const answer = answers.shift();
    if (!answer) throw new Error('답을 정하지 않은 요청입니다');
    return (await answer)();
  });
  document.body.innerHTML = SCREEN;
  Object.assign(screen, {
    MY_ROLE: 'ADMIN', __erpLastMutationVersion: 4, __erpLastStructuredData: undefined,
    __FOMS_STAGE_OVERRIDE_BOUND: undefined, bootstrap: fakeBootstrap(log),
  });
  for (const name of ['FOMS_STAGE_OVERRIDE', 'FomsAdminOverride', 'fomsHub']) Reflect.deleteProperty(window, name);
  prepare();
  const start = await loadStart(kind);
  start();

  const act: Act = {
    log, answers, confirms,
    get tool() { return screen.FOMS_STAGE_OVERRIDE as StageTool; },
    async submit(to = 'MEASURE', reason = '치수를 다시 잰다', agreed = true) {
      if (to !== null) need<HTMLSelectElement>(document, '#erp-stage-override-to').value = to;
      need<HTMLTextAreaElement>(document, '#erp-stage-override-reason').value = reason;
      need<HTMLInputElement>(document, '#erp-stage-override-confirm').checked = agreed;
      need(document, '#erp-stage-override-submit').click();
      await rest();
    },
    async swap(again) {
      document.body.innerHTML = SCREEN;
      if (again || kind === '새') start();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
      await rest();
    },
    cancel() { need(document, '#erpStageOverrideModal').dispatchEvent(new Event('hide.bs.modal')); },
    look() { log.push(snapshot()); },
  };
  try {
    await steps(act);
    await rest();
    log.push(snapshot(), screen.__FOMS_STAGE_OVERRIDE_BOUND, screen.__erpLastMutationVersion, screen.__erpLastStructuredData);
  } finally {
    for (const [type, listener] of listened.mock.calls) document.removeEventListener(type, listener);
    listened.mockRestore();
    spies.forEach((spy) => { spy.mockRestore(); });
    vi.unstubAllGlobals();
  }
  return log;
}

async function rest(): Promise<void> {
  for (let turn = 0; turn < 6; turn += 1) await nextTurn();
}

/** 같은 일을 옛것과 새것에 시켜 견주고, 새것에서 일어난 일을 돌려준다. */
async function same(steps: (act: Act) => void | Promise<void>, prepare: () => void = () => undefined): Promise<unknown[]> {
  const now = await runOne('새', steps, prepare);
  expect(now).toEqual(await runOne('옛', steps, prepare));
  return now;
}

const sentIn = (log: unknown[]): { url: string; headers: Record<string, string>; body: Record<string, unknown> }[] =>
  (log.filter((line) => Array.isArray(line) && line[0] === '보냄') as [string, string, string, Record<string, string>, string][])
    .map(([, url, , headers, body]) => ({ url, headers, body: JSON.parse(body) }));

/** 창을 열고 끝을 log 에 적는다. */
function open({ tool, log }: Act, options?: OpenOptions | null): void {
  tool.openModal(options).then(
    (answer) => { log.push(['끝', answer]); },
    (reason: Error) => { log.push(['그만', reason.message]); },
  );
}

const errorText = (): string => need(document, '#erp-stage-override-error').textContent ?? '';
const setRole = (role: string) => (): void => { screen.MY_ROLE = role; };
const OK = json({ success: true, data: { mutation_version: 9 } });
const refused = (code: string, status = 409, more: object = {}): Answer => json({ success: false, code, error: '서버가 막은 까닭', ...more }, status);

/** 관리자 까닭 창에 적고 확인을 누른다. */
async function writeReason(text: string): Promise<void> {
  const sheet = need(document, '[data-foms-reason-sheet]');
  expect(sheet.hidden).toBe(false);
  need<HTMLTextAreaElement>(sheet, '[data-foms-reason-detail]').value = text;
  need(sheet, text ? '[data-foms-reason-submit]' : 'button[data-foms-reason-close]').click();
  await rest();
}

describe('창 열기', () => {
  it('권한 · 주문 번호 · 창이 없으면 알리고 거절한다', async () => {
    expect(await same((act) => { open(act, { orderId: 7 }); }, setRole('STAFF'))).toContainEqual(['그만', 'forbidden']);
    expect(await same((act) => { open(act); open(act, null); open(act, { orderIds: [0, 'x'] }); })).toContainEqual(['그만', 'no-order']);
    for (const id of ['erpStageOverrideModal', 'erp-stage-override-from', 'erp-stage-override-to']) {
      expect(await same((act) => { open(act, { orderId: 7 }); }, () => { need(document, `#${id}`).remove(); })).toContainEqual(['그만', 'no-ui']);
    }
  });

  it('넘긴 값대로 칸을 채운다', async () => {
    const options: OpenOptions[] = [
      { orderId: 7, fromStage: ' CS ', toStage: ' DRAWING ' },
      { orderId: 7, toStage: '모르는 단계' },
      { orderId: 7, toStage: 'PRODUCTION', drawingStatus: 'CONFIRMED' },
      { orderId: 8, toStage: 'PRODUCTION' },
      { orderIds: ['3', 0, 5], fromStages: ['CS', null, 'MEASURE', 'CS'], toStage: 'PRODUCTION' },
      { orderIds: [3], bulk: true, fromStages: [], toStage: 'DRAWING' },
      { orderIds: [], orderId: '7', fromStages: ['', 'CS'] },
    ];
    for (const option of options) await same((act) => { open(act, option); });
    await same(async (act) => {
      open(act, { orderIds: [3, 5], toStage: 'DRAWING' });
      need<HTMLInputElement>(document, '#erp-stage-override-include-as').checked = true;
      await act.submit('MEASURE', '적던 글', false);
      act.look();
      open(act, { orderId: 7, toStage: 'DRAWING' });
      expect(errorText()).toBe('');
    });
  });

  it('없어도 되는 칸이 없으면 그 칸만 건너뛴다', async () => {
    await same((act) => { open(act, { orderIds: [3, 5], toStage: 'DRAWING' }); }, () => {
      for (const name of ['bulk-hint', 'include-as-row', 'reason', 'confirm']) need(document, `#erp-stage-override-${name}`).remove();
    });
  });

  it('또 열면 앞의 것은 취소로 치고, 뒷정리가 넘어져도 끝까지 한다', async () => {
    const seen = await same((act) => {
      open(act, { orderId: 7, onCancel: () => { act.log.push('첫째 취소'); throw new Error('넘어짐'); } });
      open(act, { orderId: 8, onCancel: () => { act.log.push('둘째 취소'); } });
      act.log.push('둘째 열림');
      act.cancel();
      act.cancel();
    });
    expect(seen.filter((line) => typeof line === 'string' && line.includes('취소'))).toEqual(['첫째 취소', '둘째 취소']);
  });

  it('부트스트랩이 없는 화면에서도 열고 닫는다', async () => {
    const none = (): void => { screen.bootstrap = undefined; };
    await same((act) => { open(act, { orderId: 7 }); expect(need(document, '#erpStageOverrideModal').style.display).toBe('block'); }, none);
    await same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(OK);
      await act.submit();
      expect(need(document, '#erpStageOverrideModal').style.display).toBe('none');
    }, none);
  });
});

describe('보내기', () => {
  it('빠진 칸을 차례로 알리고, 다 적기 전에는 보내지 않는다', async () => {
    const seen = await same(async (act) => {
      await act.submit();
      open(act, { orderId: 7 });
      for (const [to, reason, agreed] of [['', '', false], ['MEASURE', '  ', false], ['MEASURE', '까닭', false]] as const) {
        await act.submit(to, reason, agreed);
        act.log.push(errorText());
      }
    });
    expect(seen).toEqual(expect.arrayContaining(['목표 단계를 선택하세요.', '사유를 입력하세요.', '확인 체크가 필요합니다.']));
    expect(sentIn(seen)).toEqual([]);
  });

  it('한 건은 판 번호를 붙여 보낸다', async () => {
    const seen = await same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(OK);
      await act.submit('MEASURE', '  치수를 다시 잰다 ');
    });
    expect(sentIn(seen)).toEqual([{
      url: '/api/orders/7/workflow/stage-override',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'If-Match': '4' },
      body: { to_stage: 'MEASURE', reason: '치수를 다시 잰다', confirm: true },
    }]);
    expect(seen).toContain('새로 읽기');
    const unknown = await same(async (act) => { open(act, { orderId: 7 }); act.answers.push(OK); await act.submit(); },
      () => { screen.__erpLastMutationVersion = null; });
    expect(sentIn(unknown)[0]?.headers).not.toHaveProperty('If-Match');
  });

  it('여러 건은 판 번호 없이 보내고 AS 를 넣을지 함께 보낸다', async () => {
    for (const includeAs of [true, false]) {
      const seen = await same(async (act) => {
        open(act, { orderIds: [3, 5] });
        need<HTMLInputElement>(document, '#erp-stage-override-include-as').checked = includeAs;
        act.answers.push(OK);
        await act.submit();
      });
      expect(sentIn(seen)).toMatchObject([{ url: '/api/orders/workflow/stage-override/bulk', body: { order_ids: [3, 5], include_as: includeAs } }]);
      expect(sentIn(seen)[0]?.headers).not.toHaveProperty('If-Match');
    }
    const single = await same(async (act) => { open(act, { orderIds: [3], bulk: true }); act.answers.push(OK); await act.submit(); });
    expect(sentIn(single)[0]?.body).toHaveProperty('order_ids', [3]);
  });

  it('AS · 삭제와 관리자의 완료에만 까닭을 한 번 더 싣는다', async () => {
    const forced = async (to: string, role: string): Promise<boolean> => {
      const seen = await same(async (act) => { open(act, { orderId: 7 }); act.answers.push(OK); await act.submit(to); }, setRole(role));
      return 'admin_override' in (sentIn(seen)[0]?.body ?? {});
    };
    for (const to of ['AS_RECEIVED', 'AS', 'AS_COMPLETED', 'DELETED', 'COMPLETED']) expect(await forced(to, 'ADMIN')).toBe(true);
    expect(await forced('COMPLETED', 'MANAGER')).toBe(false);
    expect(await forced('CS', 'ADMIN')).toBe(false);
  });

  it('보내는 동안 단추를 잠그고, 끝나면 푼다', async () => {
    for (const answer of [OK, refused('X', 400), cut]) {
      await same(async (act) => {
        const later = delayed();
        open(act, { orderId: 7 });
        act.answers.push(later.reply);
        await act.submit();
        expect(need<HTMLButtonElement>(document, '#erp-stage-override-submit').disabled).toBe(true);
        act.look();
        later.send(answer);
        await rest();
        expect(need<HTMLButtonElement>(document, '#erp-stage-override-submit').disabled).toBe(false);
      }, setRole('MANAGER'));
    }
  });
});

describe('되었을 때', () => {
  it('화면이 들고 있는 단계와 판 번호를 고친다. AS · 삭제면 단계는 그대로 둔다', async () => {
    for (const to of ['MEASURE', 'AS', 'DELETED']) {
      for (const saved of [{ workflow: { stage: 'CS' } }, {}, null]) {
        const seen = await same(async (act) => {
          screen.__erpLastStructuredData = saved && structuredClone(saved);
          open(act, { orderId: 7 });
          act.answers.push(OK);
          await act.submit(to);
        });
        expect(seen[seen.length - 2]).toBe(9);
        if (to === 'MEASURE' && saved) expect(seen[seen.length - 1]).toEqual({ workflow: { stage: 'MEASURE' } });
      }
    }
    await same(async (act) => { open(act, { orderId: 7 }); act.answers.push(json({ success: true })); await act.submit(); });
  });

  it('뺀 AS 주문과 남은 AS 표시를 차례로 알린다', async () => {
    const data = { skipped_as: [{ order_id: 3 }, { order_id: 5 }], warning: 'AS 화면에서 바꾸세요', results: [{ as_overlay_kept: true }] };
    for (const more of [data, { ...data, warning: null }, { as_overlay_kept: true }]) {
      await same(async (act) => { open(act, { orderIds: [3, 5, 6] }); act.answers.push(json({ success: true, data: more })); await act.submit(); });
    }
  });

  it('부른 쪽이 할 일을 주면 그것을 부르고, 새로 읽지 말라면 읽지 않는다', async () => {
    const reloads = async (more: OpenOptions): Promise<boolean> => {
      const seen = await same(async (act) => {
        const onSuccess = more.onSuccess && ((answer: StageAnswer): void => { act.log.push(['부름', answer]); });
        open(act, { orderId: 7, ...more, onSuccess, onCancel: () => { act.log.push('취소'); } });
        act.answers.push(OK);
        await act.submit();
      });
      expect(seen).not.toContain('취소');
      return seen.includes('새로 읽기');
    };
    expect([await reloads({}), await reloads({ skipReload: true }), await reloads({ onSuccess: () => undefined })]).toEqual([true, false, false]);
  });

  it('보내는 사이에 창을 닫았으면 되었을 때 새로 읽는다', async () => {
    const seen = await same(async (act) => {
      const later = delayed();
      open(act, { orderId: 7, skipReload: true });
      act.answers.push(later.reply);
      await act.submit();
      act.cancel();
      later.send(OK);
      await rest();
    });
    expect(seen).toContain('새로 읽기');
  });
});

describe('막혔을 때', () => {
  const failWith = (answer: Answer, role = 'MANAGER'): Promise<unknown[]> => same(async (act) => {
    open(act, { orderId: 7 });
    act.answers.push(answer);
    await act.submit();
    act.log.push(['오류', errorText()]);
  }, setRole(role));

  it('코드마다 옛것과 같은 글을 띄운다', async () => {
    const codes = ['AS_ACTIVE', 'HOLD_ACTIVE', 'INVALID_STAGE', 'REVISION_CONFLICT', 'IDEMPOTENCY_KEY_EXPIRED', 'ADMIN_ONLY', 'FORBIDDEN', ''];
    for (const code of codes) for (const status of [400, 409]) await failWith(refused(code, status));
    expect(await failWith(refused('REVISION_CONFLICT'))).toContainEqual(['오류', expect.stringContaining('다른 탭')]);
    expect(await failWith(refused('REVISION_CONFLICT', 400))).toContainEqual(['오류', '서버가 막은 까닭']);
    expect(await failWith(json({ message: '안내만 있음' }, 400))).toContainEqual(['오류', '안내만 있음']);
    expect(await failWith(json({ success: false }, 400))).toContainEqual(['오류', '변경 실패']);
    expect(await failWith(json(null, 500))).toContainEqual(['오류', '변경 실패']);
    for (const answer of [page(502), cut]) expect(await failWith(answer)).toContainEqual(['오류', '서버 통신 오류']);
  });

  const blocked = { data: { blocked: [{ order_id: 7, remaining_summary: '11/17 부엌가구' }] } };

  it('남은 제품이 있으면 물어보고, 그러자고 하면 끝낸 것으로 찍어 다시 보낸다', async () => {
    const seen = await same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(refused('ITEMS_CONSTRUCTION_OPEN', 409, blocked), OK);
      await act.submit('CS');
    });
    expect(seen).toContainEqual(['물음', expect.stringContaining('#7 11/17 부엌가구\n\n남은 제품도')]);
    expect(sentIn(seen).map(({ body }) => body.close_remaining_items)).toEqual([undefined, true]);
    expect(seen).toContain('새로 읽기');
    const bare = await same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(json({ code: 'ITEMS_CONSTRUCTION_OPEN' }, 409), OK);
      await act.submit('CS');
    });
    expect(bare).toContainEqual(['물음', '남은 제품도 시공 끝으로 찍고 넘길까요?']);
  });

  it('남은 제품을 두겠다고 하거나 다시 보내도 막히면 까닭을 띄우고 관리자 까닭은 묻지 않는다', async () => {
    const declined = await same(async (act) => {
      open(act, { orderId: 7 });
      act.confirms.push(false);
      act.answers.push(refused('ITEMS_CONSTRUCTION_OPEN', 409, blocked));
      await act.submit('CS');
      act.log.push(['오류', errorText()]);
    });
    expect(sentIn(declined)).toHaveLength(1);
    for (const again of [refused('HOLD_ACTIVE'), refused('ITEMS_CONSTRUCTION_OPEN'), cut]) {
      const seen = await same(async (act) => {
        open(act, { orderId: 7 });
        act.answers.push(refused('ITEMS_CONSTRUCTION_OPEN', 409, blocked), again);
        await act.submit('CS');
        act.log.push(['오류', errorText()]);
        expect(need(document, '[data-foms-reason-sheet]').hidden).toBe(true);
      });
      expect(sentIn(seen)).toHaveLength(2);
    }
    // 409 가 아니면 남은 제품을 묻지 않는다
    expect(await failWith(refused('ITEMS_CONSTRUCTION_OPEN', 400))).not.toContainEqual(['물음', expect.anything()]);
  });

  it('관리자에게는 까닭을 물어 한 번 다시 보낸다', async () => {
    const tryAgain = (text: string, second: Answer): Promise<unknown[]> => same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(refused('HOLD_ACTIVE', 409, { message: '보류 중입니다' }), second);
      await act.submit();
      act.look();
      await writeReason(text);
      act.log.push(['오류', errorText()]);
    });
    const seen = await tryAgain('급한 일', OK);
    expect(sentIn(seen)).toMatchObject([
      { headers: { 'If-Match': '4' }, body: { reason: '치수를 다시 잰다' } },
      { headers: { 'If-Match': '4', 'Idempotency-Key': expect.any(String) }, body: { reason: '치수를 다시 잰다', admin_override: true, override_reason: '급한 일' } },
    ]);
    expect(seen).toContain('새로 읽기');
    expect(sentIn(await tryAgain('', OK))).toHaveLength(1);
    expect(await tryAgain('급한 일', refused('REVISION_CONFLICT'))).toContainEqual(['오류', expect.stringContaining('다른 탭')]);
    expect(await tryAgain('급한 일', cut)).toContainEqual(['오류', '변경 실패']);
  });

  it('관리자라도 넘길 수 없는 코드거나 까닭 창이 없으면 처음 까닭을 띄운다', async () => {
    await failWith(refused('REVISION_CONFLICT'), 'ADMIN');
    const seen = await same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(refused('HOLD_ACTIVE'));
      await act.submit();
    }, () => { need(document, '[data-foms-reason-sheet]').remove(); });
    expect(sentIn(seen)).toHaveLength(1);
  });

  it('막힌 뒤 창은 그대로 있고 다시 보낼 수 있다', async () => {
    const seen = await same(async (act) => {
      open(act, { orderId: 7 });
      act.answers.push(refused('X', 400), OK);
      await act.submit();
      await act.submit();
    }, setRole('MANAGER'));
    expect(sentIn(seen)).toHaveLength(2);
    expect(seen).toContain('새로 읽기');
  });
});

describe('단추와 단계 칸', () => {
  it('여는 단추는 권한이 있는 사람에게만 보이고 한 번만 묶인다', async () => {
    for (const role of ['ADMIN', 'MANAGER', 'STAFF']) {
      const seen = await same((act) => {
        document.dispatchEvent(new Event('foms:main-content-swapped'));
        need(document, '#open').click();
        act.look();
      }, () => { setRole(role)(); need(document, '#open').classList.toggle('d-none', role !== 'STAFF'); });
      expect(seen.filter((line) => line === '창 열림')).toHaveLength(role === 'STAFF' ? 0 : 1);
    }
  });

  it('화면이 바뀌었다는 신호 가운데 하나만 와도 새 단추를 묶는다', async () => {
    for (const type of ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped', 'DOMContentLoaded']) {
      const seen = await same((act) => {
        need(document, '#open').outerHTML = OPEN_BUTTON;
        document.dispatchEvent(new Event(type));
        need(document, '#open').click();
        act.cancel();
      });
      expect(seen).toContain('창 열림');
    }
  });

  it('목표 단계나 AS 넣기를 바꾸면 안내를 고친다', async () => {
    await same((act) => {
      open(act, { orderIds: [3, 5], fromStages: ['CS'], toStage: 'CS' });
      const to = need<HTMLSelectElement>(document, '#erp-stage-override-to');
      const includeAs = need<HTMLInputElement>(document, '#erp-stage-override-include-as');
      for (const code of ['MEASURE', 'AS', 'DELETED', 'PRODUCTION']) {
        to.value = code;
        to.dispatchEvent(new Event('change'));
        act.look();
      }
      includeAs.checked = true;
      includeAs.dispatchEvent(new Event('change'));
      expect(need(document, '#erp-stage-override-target-warning').textContent).toContain('AS 표시는 그대로');
    });
  });

  const change = (act: Act, to: string, focus = false): void => {
    const field = need<HTMLSelectElement>(document, '#erp-workflow-stage');
    if (focus) field.dispatchEvent(new Event('focus'));
    field.value = to;
    field.dispatchEvent(new Event('change'));
    act.log.push(['칸', field.value]);
    act.cancel();
  };

  it('단계 칸을 되돌리거나 건너뛰면 칸을 돌려놓고 창을 띄운다', async () => {
    for (const role of ['ADMIN', 'STAFF']) {
      for (const agreed of [true, false]) {
        const seen = await same((act) => {
          for (const to of ['MEASURE', 'DRAWING', 'RECEIVED', 'PRODUCTION', 'AS_RECEIVED', 'AS', 'CS']) {
            act.confirms.splice(0, 9, agreed);
            change(act, to);
          }
          change(act, 'MEASURE', true);
        }, setRole(role));
        expect(seen.includes('창 열림')).toBe(role === 'ADMIN');
      }
    }
  });

  it('서버에 저장된 단계를 기준으로 삼는다', async () => {
    await same((act) => {
      act.tool.noteServerStage(' DRAWING ');
      act.tool.noteServerStage('');
      for (const to of ['DRAWING', 'CONFIRM', 'MEASURE', 'DRAWING', 'PRODUCTION']) change(act, to);
    });
    await same((act) => {
      act.tool.noteCurrentStage('PRODUCTION');
      act.tool.noteCurrentStage(' ');
      for (const to of ['CS', 'PRODUCTION', 'MEASURE']) change(act, to);
    });
    // 다른 칸을 고쳐 단계가 저절로 바뀌었으면 칸에 들어갈 때 보이던 단계가 기준이다
    await same((act) => {
      need<HTMLSelectElement>(document, '#erp-workflow-stage').value = 'CS';
      change(act, 'PRODUCTION', true);
      expect(act.log).toContainEqual(['칸', 'CS']);
    });
    // 창으로 단계를 옮기면 옮긴 단계가 기준이 된다
    await same(async (act) => {
      open(act, { orderId: 7, skipReload: true });
      act.answers.push(OK);
      await act.submit('PRODUCTION');
      change(act, 'PRODUCTION');
      change(act, 'DRAWING');
    });
  });
});

describe('현황 화면이 단계를 바꾸기 전에', () => {
  const steps: Record<string, (act: Act) => void | Promise<void>> = {
    '취소': (act) => { act.cancel(); },
    '실행': async (act) => { act.answers.push(OK); await act.submit(); },
    '마다함': () => undefined,
  };

  it('한 건은 되돌리거나 건너뛸 때만 묻는다', async () => {
    for (const [from, to] of [['MEASURE', 'DRAWING'], ['CS', 'MEASURE'], ['RECEIVED', 'CS'], ['CS', '모름']] as const) {
      for (const [name, step] of Object.entries(steps)) {
        for (const heard of [true, false]) {
          await same(async (act) => {
            act.confirms.push(name !== '마다함');
            act.log.push(act.tool.interceptStatusChange(7, from, to, heard ? (ok) => { act.log.push(['결과', ok]); } : undefined));
            if (act.log.includes('창 열림')) await step(act);
          });
        }
      }
    }
  });

  it('여러 건은 물어볼 주문만 창으로 보내고 나머지는 하던 대로 저장하게 한다', async () => {
    const mixed = [{ orderId: 3, fromStage: 'CS' }, { orderId: '4', fromStage: 'RECEIVED' }, { orderId: 5, fromStage: '' }, { orderId: null }, { orderId: 6, fromStage: 'CS' }];
    const lists = [mixed, mixed.filter((order) => order.fromStage === 'CS'), [{ orderId: 4, fromStage: 'RECEIVED' }], [], null];
    for (const list of lists) {
      for (const [name, step] of Object.entries(steps)) {
        for (const applies of [true, false]) {
          const seen = await same(async (act) => {
            act.confirms.push(name !== '마다함');
            act.log.push(act.tool.interceptBulkStatusChange(list, ' MEASURE ', {
              applyNormal: applies ? (ids) => { act.log.push(['저장', ids]); } : undefined,
              onDone: (ok) => { act.log.push(['결과', ok]); },
            }));
            if (act.log.includes('창 열림')) await step(act);
          });
          if (list === mixed && name === '실행') {
            expect(sentIn(seen)[0]?.body.order_ids).toEqual([3, 5, 6]);
            expect(seen).toContainEqual(applies ? ['저장', ['4']] : ['결과', true]);
          }
        }
      }
    }
    for (const to of ['', '모름']) await same((act) => { act.log.push(act.tool.interceptBulkStatusChange(mixed, to)); });
    await same(async (act) => { act.log.push(act.tool.interceptBulkStatusChange(mixed, 'MEASURE')); act.cancel(); });
  });

  it('권한이 없거나 창을 열지 못하면 실패했다고 알려 준다', async () => {
    const both = (act: Act): void => {
      const onDone = (ok: boolean): void => { act.log.push(['결과', ok]); };
      act.log.push(act.tool.interceptStatusChange(7, 'CS', 'MEASURE', onDone));
      act.log.push(act.tool.interceptBulkStatusChange([{ orderId: 3, fromStage: 'CS' }], 'MEASURE', { onDone }));
    };
    expect(await same(both, setRole('STAFF'))).toContainEqual(['결과', false]);
    const seen = await same(both, () => { need(document, '#erp-stage-override-from').remove(); });
    expect(seen.filter((line) => Array.isArray(line) && line[0] === '결과')).toEqual([['결과', false], ['결과', false]]);
  });
});

describe('화면을 갈아 끼울 때', () => {
  it('새 화면의 단추로 열고 보낼 수 있다', async () => {
    for (const again of [true, false]) {
      const seen = await same(async (act) => {
        await act.swap(again);
        await act.swap(again);
        need(document, '#open').click();
        act.answers.push(OK);
        await act.submit();
      });
      expect(sentIn(seen)).toHaveLength(1);
      expect(seen.filter((line) => line === '창 열림')).toHaveLength(1);
    }
  });

  it('스크립트가 다시 실리는 화면에서는 앞 주문의 단계를 잊는다', async () => {
    const seen = await same(async (act) => {
      act.tool.noteServerStage('CS');
      await act.swap(true);
      const field = need<HTMLSelectElement>(document, '#erp-workflow-stage');
      field.value = 'MEASURE';
      field.dispatchEvent(new Event('change'));
      act.log.push(['칸', field.value]);
    });
    expect(seen).toContainEqual(['칸', 'MEASURE']);
    expect(seen).not.toContain('창 열림');
  });

  it('보내는 사이에 화면을 옮겨도 답이 오면 부른 쪽에 한 번 알린다', async () => {
    for (const again of [true, false]) {
      const seen = await same(async (act) => {
        const later = delayed();
        open(act, { orderId: 7, onSuccess: () => { act.log.push('부름'); }, onCancel: () => { act.log.push('취소'); } });
        act.answers.push(later.reply);
        await act.submit();
        await act.swap(again);
        later.send(OK);
        await rest();
      });
      expect(seen.filter((line) => line === '부름')).toHaveLength(1);
      expect(seen).not.toContain('새로 읽기');
      expect(seen).not.toContain('취소');
    }
  });

  it('창이 떠 있을 때 옮기면 창은 닫힌 새것이고, 다음에 열 때 앞의 것을 취소로 친다', async () => {
    const seen = await same(async (act) => {
      open(act, { orderId: 7, onCancel: () => { act.log.push('첫째 취소'); } });
      await act.swap(false);
      expect(need(document, '#erpStageOverrideModal').classList.contains('show')).toBe(false);
      act.log.push('옮김');
      open(act, { orderId: 8 });
    });
    expect(seen.indexOf('첫째 취소')).toBeGreaterThan(seen.indexOf('옮김'));
  });

  it('갈아 끼운 창도 취소하면 바로 되돌린다. 옛것은 첫 창에만 묶여 되돌리지 못했다', async () => {
    const steps = async (act: Act): Promise<void> => {
      await act.swap(false);
      open(act, { orderId: 7, onCancel: () => { act.log.push('취소'); } });
      act.cancel();
      act.cancel();
    };
    expect((await runOne('새', steps, () => undefined)).filter((line) => line === '취소')).toHaveLength(1);
    expect(await runOne('옛', steps, () => undefined)).not.toContain('취소');
  });
});
