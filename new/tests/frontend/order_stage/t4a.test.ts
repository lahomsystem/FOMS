/** 단계 바꾸기의 말 · 규칙 · 관리자 넘기기가 옛 스크립트와 똑같이 움직이는지 견준다. */

import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import modalTemplate from '../../../templates/order_rules/shared/erp_stage_override_modal.html?raw';
import sheetTemplate from '../../../templates/partials/shared/foms_reason_sheet.html?raw';
import oldAdminText from '../../../static/js/foms/foms-admin-override.js?raw';
import sheetText from '../../../static/js/foms/foms-reason-sheet.js?raw';
import oldStageText from '../../../static/js/orders/erp-stage-override.js?raw';
import * as admin from '../../../frontend/order_stage/override/admin-ask';
import * as rules from '../../../frontend/order_stage/override/rules';
import type { RetryRequest, RetryResult } from '../../../frontend/order_stage/override/types';
import * as words from '../../../frontend/order_stage/override/words';
import { need, plainHtml, settled } from '../support/screen';
import { cut, json, page } from '../support/server';

interface AdminTool {
  canOverride(): boolean;
  retry(options: RetryRequest): Promise<RetryResult<{ success?: boolean }>>;
  RETRYABLE_CODES: string[];
}
type OldPage = Window & {
  MY_ROLE?: string | null;
  __erpLastMutationVersion?: unknown;
  FomsAdminOverride?: AdminTool;
  FomsReasonSheet?: unknown;
};
const screen = window as OldPage;

const WORD_NAMES = [
  'RANK', 'LABELS', 'ERROR_MESSAGES', 'ITEMS_OPEN_CODE', 'CLOSE_ITEMS_CONFIRM', 'closeItemsText', 'adminTargetKind',
  'asOverlayKeptText', 'REV_CONFLICT_MSG', 'isRevConflictCode', 'isAdminRole', 'drawingWarningText',
  'resolveDrawingStatus', 'BLOCK_MSG',
];
const RULE_NAMES = [
  'forceMoveNotice', 'confirmForceMove', 'confirmForceMoveBulk', 'formatFromStages', 'classifyMove', 'needsOverride',
  'resolveOrderId', 'canOverride', 'currentStageFromUi', 'currentMutationVersion', 'showError', 'syncModeHint',
];

/** 옛 스크립트에서 이벤트를 거는 끝부분만 빼고 돌려, 안에 숨은 이름을 꺼낸다. */
function openOldStage(): typeof words & typeof rules {
  const text = oldStageText.replace(/\r\n/g, '\n');
  const end = text.indexOf('\n  window.FOMS_STAGE_OVERRIDE = {');
  const start = text.indexOf('(function () {');
  expect(Math.min(start, end)).toBeGreaterThan(0);
  const names = [...WORD_NAMES, ...RULE_NAMES].join(', ');
  return new Function(`return ${text.slice(start, end)}\nreturn { ${names} };\n})();`)();
}

const oldStage = openOldStage();
const newStage: typeof words & typeof rules = { ...words, ...rules };
new Function(oldAdminText)();
const oldAdmin = screen.FomsAdminOverride as AdminTool;
const newAdmin: AdminTool = { canOverride: admin.canOverride, retry: admin.retry, RETRYABLE_CODES: [] };
new Function(sheetText)();
const reasonSheet = screen.FomsReasonSheet;

/** 같은 일을 옛것과 새것에 시켜 본다. 새것의 결과를 돌려준다. */
function same<T>(run: (stage: typeof newStage) => T): T {
  const now = run(newStage);
  expect(now).toEqual(run(oldStage));
  return now;
}

beforeEach(() => {
  document.body.innerHTML = plainHtml(sheetTemplate) + plainHtml(modalTemplate);
  screen.MY_ROLE = 'ADMIN';
  screen.__erpLastMutationVersion = undefined;
  screen.FomsReasonSheet = reasonSheet;
});

const CODES = [
  'RECEIVED', 'MEASURE', 'DRAWING', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION', 'CS', 'COMPLETED', 'AS_RECEIVED', 'AS',
  'AS_COMPLETED', 'DELETED', 'SCHEDULED', 'ON_HOLD', 'toString', ' MEASURE ', '모르는 단계', '', null, undefined,
];

describe('안내 글', () => {
  it('이름표와 고정된 글이 같다', () => {
    for (const name of ['RANK', 'LABELS', 'ERROR_MESSAGES', 'ITEMS_OPEN_CODE', 'CLOSE_ITEMS_CONFIRM', 'REV_CONFLICT_MSG', 'BLOCK_MSG'] as const) {
      same((stage) => stage[name]);
      expect(newStage[name]).toBeTruthy();
    }
  });

  it('남은 제품이 있는 주문을 줄마다 적는다', () => {
    const blocked = [{ order_id: 12, remaining_summary: '11/17 부엌가구' }, { order_id: 13 }];
    expect(same((stage) => stage.closeItemsText({ data: { blocked } })))
      .toBe('남은 제품 시공이 있는 주문 2건\n#12 11/17 부엌가구\n#13 남은 제품');
    for (const answer of [null, undefined, {}, { data: null }, { data: { blocked: [] }, message: '막혔습니다' }, { error: '안 됩니다' }]) {
      same((stage) => stage.closeItemsText(answer));
    }
  });

  it('AS 표시가 남은 주문을 센다', () => {
    const kept = { as_overlay_kept: true };
    expect(same((stage) => stage.asOverlayKeptText({ results: [kept, {}, kept] }))).toContain('주문 2건: ');
    for (const data of [null, {}, kept, { results: null }, { results: [kept] }]) same((stage) => stage.asOverlayKeptText(data));
  });

  it('도면이 확정되지 않았다고 알린다', () => {
    for (const to of CODES) {
      for (const status of ['CONFIRMED', ' confirmed ', 'RETURNED', 'TRANSFERRED', 'PENDING', '', null, undefined]) {
        same((stage) => stage.drawingWarningText(status, to));
      }
    }
    expect(words.drawingWarningText('RETURNED', 'CS')).toContain('수정 중');
  });

  it('거절 코드와 관리자만 고르는 단계를 가린다', () => {
    for (const code of [...CODES, 'REVISION_CONFLICT', 'IDEMPOTENCY_KEY_EXPIRED', 'HOLD_ACTIVE']) {
      same((stage) => [stage.adminTargetKind(code), stage.isRevConflictCode(code)]);
    }
  });

  it('검사를 건너뛰는 사람은 관리자뿐이고, 창은 매니저도 연다', () => {
    const seen = ['ADMIN', 'admin', 'MANAGER', 'STAFF', '', null, undefined].map((role) => {
      screen.MY_ROLE = role;
      return same((stage) => [stage.isAdminRole(), stage.canOverride()]);
    });
    expect(seen.slice(0, 4)).toEqual([[true, true], [true, true], [false, true], [false, false]]);
    need(document, '#erpStageOverrideModal').setAttribute('data-can-stage-override', '1');
    expect(same((stage) => stage.canOverride())).toBe(true);
  });

  it('도면 상태를 그 주문의 여는 단추에서 읽는다', () => {
    document.body.insertAdjacentHTML('beforeend', `
      <button data-erp-stage-override-open data-order-id="7"></button>
      <button data-erp-stage-override-open data-order-id="8" data-drawing-status="RETURNED"></button>
      <button data-erp-stage-override-open data-order-id="7" data-drawing-status="CONFIRMED"></button>
      <button data-erp-stage-override-open data-order-id="7" data-drawing-status="TRANSFERRED"></button>`);
    expect(same((stage) => stage.resolveDrawingStatus({}, [7]))).toBe('CONFIRMED');
    expect(same((stage) => stage.resolveDrawingStatus({ drawingStatus: '' }, [7]))).toBe('');
    for (const ids of [[8], [9], [7, 8], [], null]) {
      same((stage) => stage.resolveDrawingStatus({ drawingStatus: null }, ids));
      same((stage) => stage.resolveDrawingStatus(null, ids));
    }
  });
});

describe('옮길 수 있는지 가리기', () => {
  it('어느 단계에서 어느 단계로 가든 판단과 글이 같다', () => {
    const asked = vi.fn((_text: string) => true);
    vi.stubGlobal('confirm', asked);
    onTestFinished(() => { vi.unstubAllGlobals(); });
    for (const from of CODES) {
      for (const to of CODES) {
        same((stage) => [stage.classifyMove(from, to), stage.needsOverride(from, to), stage.forceMoveNotice(from, to)]);
        same((stage) => {
          asked.mockClear();
          const answer = [stage.confirmForceMove(from, to), stage.confirmForceMoveBulk(3, to)];
          return [answer, asked.mock.calls.slice()];
        });
      }
    }
    expect(rules.classifyMove('RECEIVED', 'MEASURE')).toBe('advance');
    expect(rules.forceMoveNotice('', 'CS')).toContain('「현재 단계」에서 「CS」');
  });

  it('지금 단계를 겹치지 않게 적는다', () => {
    expect(same((stage) => stage.formatFromStages(['DRAWING']))).toBe('도면 (DRAWING)');
    expect(same((stage) => stage.formatFromStages(['DRAWING', 'CS', ' DRAWING ', '', null, '처음 보는 것'])))
      .toBe('여러 단계: 도면 (DRAWING), CS (CS), 처음 보는 것 (처음 보는 것)');
    for (const stages of [[], [''], null, undefined]) expect(same((stage) => stage.formatFromStages(stages))).toBe('—');
  });

  it('주문 번호 · 지금 단계 · 판 번호를 화면에서 읽는다', () => {
    const read = () => same((stage) => [stage.resolveOrderId(), stage.resolveOrderId('5'), stage.currentStageFromUi()]);
    expect(read()).toEqual([0, 5, '']);
    document.body.insertAdjacentHTML('beforeend', '<div data-erp-order-id="31"></div>');
    expect(read()).toEqual([31, 5, '']);
    document.body.insertAdjacentHTML('beforeend', `<div id="erp-order-config" data-order-id="32"></div>
      <select id="erp-workflow-stage"><option value="CS" selected>CS</option></select>`);
    expect(read()).toEqual([32, 5, 'CS']);
    for (const version of [4, 0, NaN, Infinity, '4', null] as never[]) {
      screen.__erpLastMutationVersion = version;
      same((stage) => stage.currentMutationVersion());
    }
  });

  it('창 안의 안내와 오류 칸을 똑같이 채운다', () => {
    const html = () => need(document, '#erpStageOverrideModal').innerHTML;
    const modal = need(document, '#erpStageOverrideModal');
    const to = need<HTMLSelectElement>(document, '#erp-stage-override-to');
    need(document, '#erp-stage-override-from').setAttribute('data-stage-code', 'DRAWING');
    modal.setAttribute('data-drawing-status', 'RETURNED');
    const badge = document.createElement('span');
    badge.setAttribute('data-erp-as-status', 'AS_RECEIVED');
    const setups = [
      () => undefined,
      () => { modal.setAttribute('data-drawing-known', '1'); },
      () => { document.body.append(badge); },
      () => { need(document, '#erp-stage-override-include-as-row').classList.remove('d-none'); },
      () => { need<HTMLInputElement>(document, '#erp-stage-override-include-as').checked = true; },
    ];
    const seen = new Set<string>();
    for (const setup of setups) {
      setup();
      for (const option of to.options) {
        to.value = option.value;
        seen.add(same((stage) => { stage.syncModeHint(); return html(); }));
      }
    }
    expect(seen.size).toBeGreaterThan(12);
    for (const text of ['안 됩니다', '', null]) same((stage) => { stage.showError(text); return html(); });
  });
});

/** 막힌 요청을 한 번 다시 보내게 하고, 사람이 `act` 를 한 뒤의 결과와 보낸 요청을 적는다. */
async function tryAgain(tool: AdminTool, options: RetryRequest, act: () => void, answer: () => Response): Promise<unknown> {
  const sent = vi.fn(async (_url: string, _init: RequestInit) => answer());
  vi.stubGlobal('fetch', sent);
  onTestFinished(() => { vi.unstubAllGlobals(); });
  const waiting = tool.retry(options);
  const sheet = document.querySelector<HTMLElement>('[data-foms-reason-sheet]');
  const looks = [sheet?.hidden, sheet?.textContent];
  act();
  await settled();
  return { result: await waiting, sent: sent.mock.calls, looks };
}

async function sameTry(options: RetryRequest, act: () => void = () => undefined, answer: () => Response = json({ success: true })): Promise<unknown> {
  const now = await tryAgain(newAdmin, options, act, answer);
  expect(now).toEqual(await tryAgain(oldAdmin, options, act, answer));
  return now;
}

const write = (reason: string) => () => {
  need<HTMLTextAreaElement>(document, '[data-foms-reason-detail]').value = reason;
  need(document, '[data-foms-reason-submit]').click();
};
const cancel = () => { need(document, '[data-foms-reason-close].foms-btn').click(); };
const BLOCKED: RetryRequest = {
  url: '/api/orders/7/stage',
  method: 'put',
  headers: { 'If-Match': '"4"', 'idempotency-key': 'old', 'X-Page': 'orders' },
  body: { to: 'CS', idempotency_key: 'old' },
  code: ' hold_active ',
  message: '보류 중입니다',
};

describe('관리자가 까닭을 적고 넘기기', () => {
  beforeEach(() => {
    const key = vi.spyOn(crypto, 'randomUUID').mockReturnValue('11111111-1111-4111-8111-111111111111');
    onTestFinished(() => { key.mockRestore(); });
  });

  it('까닭을 붙이고 열쇠를 바꿔 한 번 다시 보낸다', async () => {
    const seen = await sameTry(BLOCKED, write('  손님이 급히 부탁함 '));
    const key = '11111111-1111-4111-8111-111111111111';
    expect(seen).toMatchObject({
      result: { retried: true, ok: true, status: 200, data: { success: true }, reason: '손님이 급히 부탁함' },
      looks: [false, expect.stringContaining('사유(필수) — 보류 중입니다')],
      sent: [['/api/orders/7/stage', {
        method: 'PUT',
        headers: { 'If-Match': '"4"', 'X-Page': 'orders', 'Content-Type': 'application/json', 'Idempotency-Key': key },
      }]],
    });
    const [[, init]] = (seen as { sent: [[string, { body: string; headers: object }]] }).sent;
    expect(JSON.parse(init.body)).toEqual({ to: 'CS', idempotency_key: key, admin_override: true, override_reason: '손님이 급히 부탁함' });
    expect(init.headers).not.toHaveProperty('idempotency-key');
  });

  it('머리글과 몸이 없어도 보내고, 넘긴 값은 그대로 둔다', async () => {
    const least = { url: '/api/a', code: 'AS_ACTIVE' };
    await sameTry(least, write('확인함'));
    await sameTry({ ...least, headers: null, body: null, title: '제목' }, write('확인함'));
    await sameTry({ ...least, headers: { 'Content-Type': 'text/plain' }, body: [1, 2] }, write('확인함'));
    const headers = { 'Idempotency-Key': 'old' };
    const body = { to: 'CS' };
    await sameTry({ ...least, headers, body }, write('확인함'));
    expect([headers, body]).toEqual([{ 'Idempotency-Key': 'old' }, { to: 'CS' }]);
  });

  it('또 막히거나, JSON 이 아니거나, 끊겨도 그 결과를 그대로 돌려준다', async () => {
    const answers = [json({ success: false, code: 'HOLD_ACTIVE' }, 409), json({ success: true }, 500), json({ success: false }), json(null), page(502), cut];
    for (const answer of answers) {
      const seen = await sameTry(BLOCKED, write('확인함'), answer);
      expect(seen).toMatchObject({ result: { retried: true, ok: false } });
      expect((seen as { sent: unknown[] }).sent).toHaveLength(1);
    }
  });

  it('취소하면 보내지 않고, 빈 까닭은 창에 남는다', async () => {
    expect(await sameTry(BLOCKED, cancel)).toMatchObject({ result: { retried: false, reason: 'cancelled' }, sent: [] });
    await sameTry(BLOCKED, () => { write('  ')(); expect(need(document, '[data-foms-reason-sheet]').hidden).toBe(false); cancel(); });
  });

  it('관리자가 아니거나 넘길 수 없는 코드면 묻지 않는다', async () => {
    for (const code of ['REVISION_CONFLICT', '', null, undefined]) {
      expect(await sameTry({ ...BLOCKED, code })).toMatchObject({ result: { reason: 'not-retryable' }, looks: [true, expect.anything()] });
    }
    screen.MY_ROLE = 'MANAGER';
    expect(await sameTry(BLOCKED)).toMatchObject({ result: { reason: 'not-admin' }, sent: [] });
  });

  it('묻는 창이나 그 스크립트가 없는 화면에서는 알리기만 한다', async () => {
    screen.FomsReasonSheet = undefined;
    expect(await sameTry(BLOCKED)).toMatchObject({ result: { retried: false, reason: 'no-sheet' }, sent: [] });
    screen.FomsReasonSheet = reasonSheet;
    need(document, '[data-foms-reason-sheet]').remove();
    expect(await sameTry(BLOCKED)).toMatchObject({ result: { retried: false, reason: 'no-sheet' }, sent: [] });
  });

  it('열쇠를 만들어 주지 않는 브라우저에서도 새 열쇠를 만든다', async () => {
    vi.spyOn(crypto, 'randomUUID').mockImplementation(() => { throw new Error('없음'); });
    const clock = vi.spyOn(Date, 'now').mockReturnValue(1000);
    const dice = vi.spyOn(Math, 'random').mockReturnValue(0.5);
    onTestFinished(() => { clock.mockRestore(); dice.mockRestore(); });
    expect(await sameTry(BLOCKED, write('확인함'))).toMatchObject({ sent: [[BLOCKED.url, { headers: { 'Idempotency-Key': 'ovr-1000-8' } }]] });
  });

  it('옛 스크립트가 부르는 이름으로 내놓는다', () => {
    admin.startAdminOverride();
    onTestFinished(() => { screen.FomsAdminOverride = oldAdmin; });
    const offered = screen.FomsAdminOverride as AdminTool;
    expect(offered.retry).toBe(admin.retry);
    expect(offered.canOverride()).toBe(true);
    expect(offered.RETRYABLE_CODES).toEqual(oldAdmin.RETRYABLE_CODES);
  });
});
