/** [저장] 창: 칸 고르기 · 저장 · 전달 · 도면방까지의 차례와 보낸 본문을 옛것과 견준다. */
import { readFileSync } from 'node:fs';
import { beforeEach, expect, test, vi } from 'vitest';
import type { SaveSendConfig, WizardConfig } from '../../../frontend/drawing_wizard/core/types';
import { cut, delayed, json, page as htmlAnswer, type Reply } from '../support/server';
import { html, press, sameFrame, sheet, type Parts, type Scene } from './frame-kit';
import { exact } from './mixed-values';
import { answered } from './old-wizard';

const PENDING = 'GET /api/orders/1/drawing-wizard/pending';
const TRANSFER = 'POST /api/orders/1/transfer-drawing';
const CAN: SaveSendConfig = { user_id: 7, can_transfer: true, hotfix_stage: false, is_partner: false, can_set_factory: false };

type Status = typeof import('../../../frontend/drawing_wizard/save/status');
type Opened = { open(kind: string): boolean };
let opened: Opened | null = null;
let status: Status | null = null;
beforeEach(() => { opened = null; status = null; });

const popup = (): Opened => opened ?? (Reflect.get(window, 'FomsSaveSend') as Opened);
const sig = (scene: Scene, id: string): string => {
  const used = status ?? (Reflect.get(window, 'FomsSaveStatus') as Status);
  return used.tagSig(used.sheetSig(scene.desk.sheets.find((one) => one.id === id)));
};

function send(config: Partial<SaveSendConfig> = {}, prepare: (scene: Scene) => void = () => undefined, more: Partial<WizardConfig> = {}): Parts {
  return {
    old: ['save-status', 'blank-sheet', 'save-send'], options: { config: { save_send: { ...CAN, ...config }, ...more } },
    start: async (core) => {
      status = await import('../../../frontend/drawing_wizard/save/status');
      const made = await import('../../../frontend/drawing_wizard/save/send');
      made.initSaveSend(core as unknown as Parameters<typeof made.initSaveSend>[0]);
      opened = made;
    },
    prepare: (scene) => {
      const { page, note } = scene, pass = window.fetch;
      vi.stubGlobal('fetch', (url: string, init?: RequestInit) => { note('요청', url, init); return pass(url, init); });
      vi.stubGlobal('confirm', (text: string) => { note('물음', text); return true; });
      page.server.on(PENDING, () => json({ success: true, data: { pending: [{ sheet_id: 's1', sig: '' }], current: [] } }));
      page.server.on(TRANSFER, () => json({ success: true }));
      prepare(scene);
    },
  };
}

const box = (name: string): HTMLInputElement => document.querySelector<HTMLInputElement>(`#dws-savesend ${name}`)!;
const look = (): unknown[] => [html('#dws-savesend'), ['="send"', '="push"', '-remember'].map((name) => box(`[data-savesend${name}]`).checked), document.activeElement?.outerHTML.slice(0, 120), Object.entries(localStorage)];

/** 창을 열어 칸을 고르고 아래 단추를 누른다. */
async function go(kind: string, { push = false, remember = true, note = '' } = {}): Promise<unknown[]> {
  const steps: unknown[] = [popup().open(kind)];
  if (push !== box('[data-savesend="push"]').checked) box('[data-savesend="push"]').click();
  if (!box('[data-savesend="send"]').checked) box('[data-savesend="send"]').click();
  if (!remember) box('[data-savesend-remember]').click();
  const memo = document.querySelector<HTMLTextAreaElement>('[data-savesend-note]');
  if (memo) memo.value = note;
  await answered();
  steps.push(look());
  press('[data-savesend-go]');
  await answered();
  return [...steps, look(), memo?.value];
}

test('두 칸은 서로 따라 켜지고 꺼지며, 고른 것을 기억한다', async () => {
  const seen = await sameFrame(send(), async () => {
    const steps: unknown[] = [popup().open('one'), look()];
    for (const name of ['="push"', '="send"', '="send"', '="push"', '="push"']) { box(`[data-savesend${name}]`).click(); steps.push(look()); }
    press('[data-savesend-go]'); await answered();
    steps.push(popup().open('all'), look(), popup().open('all'), look(), popup().open('all'), popup().open('one'), look());
    box('[data-savesend-remember]').click(); press('[data-savesend-go]'); await answered();
    steps.push(popup().open('one'), look());
    press('[data-savesend-cancel]');
    localStorage.setItem('dws.savesend.v1.7', '깨진 글'); popup().open('one'); steps.push(look());
    return steps;
  });
  expect(seen[2]).toContain('저장 + 전달 + 도면방');
});

test.each<[Partial<SaveSendConfig>]>([[{ can_transfer: false }], [{ is_partner: true }], [{ user_id: 0 }], [{ hotfix_stage: true }]])('권한이 %j 인 사람의 창', async (config) => {
  await sameFrame(send(config, () => { localStorage.setItem(`dws.savesend.v1.${config.user_id ?? 7}`, '{"send":true,"push":true}'); }), async () => {
    const steps = [popup().open('one'), look()];
    box('[data-savesend="push"]').click(); await answered();
    return [...steps, look()];
  });
});

test.each([[{ canSave: false }], [{ hydrated: false }]])('아직 띄울 수 없으면(%j) 거짓을 준다', async (state) => {
  const seen = await sameFrame(send({}, ({ desk }) => { Object.assign(desk, state); }), () => [popup().open('one'), look()]);
  expect(seen[0]).toBe('false');
});

test('글쇠와 창 밖 누르기', async () => {
  await sameFrame(send(), async ({ note }) => {
    document.addEventListener('keydown', (event) => { note('밖까지', event.key); });
    const steps: unknown[] = [];
    const tap = async (el: Element, key: string): Promise<void> => {
      const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
      popup().open('one'); el.dispatchEvent(event); await answered();
      steps.push([key, event.defaultPrevented, document.getElementById('dws-savesend')!.hidden]);
      press('[data-savesend-cancel]');
    };
    await tap(box('[data-savesend="send"]'), 'Escape'); await tap(box('[data-savesend="send"]'), 'Enter');
    await tap(box('[data-savesend-cancel]'), 'Enter'); await tap(box('[data-savesend="send"]'), 'a');
    for (const selector of ['.dws-savesend-sub', '#dws-btn-save', '#dws-btn-save-all', '#dws-stage']) { popup().open('one'); press(selector); steps.push(document.getElementById('dws-savesend')!.hidden); }
    return steps;
  });
});

test.each([[false, 1], [true, 2]])('한 장을 저장하고 보낸다(도면방 %s)', async (push, factories) => {
  const seen = await sameFrame(send({}, ({ note }) => {
    Reflect.set(window, 'FomsHotfixFactory', { wizardPicks: (ids: string[]) => [{ sheet_id: ids[0], factory: factories }], wizardSent: (picks: unknown) => { note('공장 보냄', picks); } });
  }), ({ desk }) => { desk.sheets = [sheet('s1', '첫째')]; return go('one', { push, note: '' }); });
  const body = seen.find((line) => line.includes('transfer-drawing'))!;
  expect(body).toContain('\\"pending_sheet_ids\\":[\\"s1\\"],\\"mode\\":\\"APPEND\\"');
  expect(seen.some((line) => line.includes('"도면방"'))).toBe(push);
});

test.each([[true, 2], [false, 1]])('펜으로 적은 최종 도면이 빠지면 묻는다(보내겠다 %s)', async (agrees, count) => {
  const lost = { code: 'PEN_FINAL_LOST', warnings: [{ no: 1, ident: 'pen:k', text: '1번 도면은 펜으로 적었습니다.' }] };
  const seen = await sameFrame(send({}, ({ note, page }) => {
    const answers = [json({ success: false, message: '1번', data: lost }, 409), json({ success: true })];
    page.server.on(TRANSFER, () => answers.shift()!);
    vi.stubGlobal('confirm', (text: string) => { note('물음', text); return agrees; });
    (new Function(readFileSync('static/js/drawing/pen-final-ask.js', 'utf8')) as () => void)();
  }), ({ desk }) => { desk.sheets = [sheet('s1', '첫째')]; return go('one'); });
  Reflect.deleteProperty(window, 'FomsPenFinal');
  const bodies = seen.filter((line) => line.includes('transfer-drawing'));
  expect(bodies).toHaveLength(count);
  expect(bodies.pop()!.includes('pen:k')).toBe(agrees);
  expect(seen.join()).toContain('그래도 보낼까요?');
});

/** 서버가 가진 그림이 여러 가지일 때 어느 시트를 다시 그리고 보내는지 본다. */
test('고친 다른 시트는 다시 그려 함께 보낸다', async () => {
  const boxOf = (scene: Scene): Reply => () => json({ success: true, data: {
    pending: [{ sheet_id: 's2', sig: sig(scene, 's2') }, { sheet_id: 's3', sig: 'v2:옛' }, { sheet_id: 's5' }, { sheet_id: 's7', sig: '' }], current: [{ sheet_id: 's4', sig: sig(scene, 's4') }, { sheet_id: 's5', sig: sig(scene, 's5') }, { sheet_id: 's6', sig: 'v2:옛' }],
  } });
  const seen = await sameFrame(send({}, (scene) => {
    scene.desk.sheets = [...Array.from({ length: 7 }, (_, index) => sheet(`s${index + 1}`, `시트 ${index + 1}`)), sheet('s8', '빈 것', []), sheet('s9', '잠긴 것')];
    scene.page.server.on(PENDING, boxOf(scene));
    scene.core.queueSheets = (ids?: string[]) => { scene.note('다시 그림', ids); return Promise.resolve({ ok: ids!.length, total: ids!.length, fail: [] }); };
  }, { as_drawing: { round: null, as_received_date: '', original_construction_date: '', locked_sheet_ids: ['s9'] } }), () => go('one', { push: true }));
  expect(seen).toContain('["다시 그림",["s3","s5","s6","s7"]]');
  expect(seen.join()).toContain('(고친 다른 시트 4장 포함)');
});

test.each<[string, unknown]>([['답 없음', null], ['못 넣음', { ok: 0, total: 1, fail: ['둘째'] }], ['모자람', { ok: 0, total: 1, fail: [] }], ['까닭 칸 없음', { ok: 1 }]])('다시 그리다 실패하면 전달하지 않는다: %s', async (_name, result) => {
  await sameFrame(send({}, ({ core }) => { core.queueSheets = () => Promise.resolve(result); }), () => go('one'));
});

const REFUSALS: [string, Reply][] = [
  ['까닭', () => json({ success: false, message: '권한 없음' }, 403)], ['교체', () => json({ success: false, message: '교체할 도면을 골라 주세요' })], ['error 칸', () => json({ success: false, error: '막힘' })],
  ['까닭 없음', () => json({ success: false })], ['그만둠', () => json({ success: false, cancelled: true })], ['빈 답', () => json(null)], ['글 화면', () => htmlAnswer(502)], ['끊김', () => cut],
];
test.each(REFUSALS)('전달이 막히면 저장은 됐다고 알린다: %s', async (_name, reply) => {
  await sameFrame(send({}, ({ page, desk }) => { desk.sheets = [sheet('s1', '첫째')]; page.server.on(TRANSFER, reply); }), async () => [await go('one', { push: true }), await go('one')]);
});

test('까닭이 묶음으로 와도 글만 보인다', async () => {
  const { start, prepare, options } = send({}, ({ page, desk }) => { desk.sheets = [sheet('s1', '첫째')]; page.server.on(TRANSFER, () => json({ success: false, error: { code: 'X', message: '막힌 까닭' } })); });
  const { openWizard } = await import('./old-wizard');
  const notes: string[] = [], page = await openWizard(options);
  const core = { ...stub(notes) };
  prepare!({ page, desk: core.desk, note: () => undefined, core: core as never, emit: () => undefined });
  core.sheets = core.desk.sheets;
  await start(core as never);
  await go('one');
  expect(notes).toEqual(['저장은 됐어요 · 전달 못 함: 막힌 까닭']);
});

/** 새것만 볼 때 쓰는 작은 창구. */
function stub(notes: string[]) {
  const desk = { sheets: [sheet('s1', '첫째')] } as Scene['desk'];
  return { desk, sheets: desk.sheets, canSave: () => true, hydrated: () => true, state: () => ({ sheets: desk.sheets }), sheet: () => desk.sheets[0], save: () => Promise.resolve(true), toast: (text: string) => { notes.push(text); } };
}

test.each<[string, Reply]>([['거절', () => json({ success: false })], ['끊김', () => cut], ['글 화면', () => htmlAnswer(500)], ['빈 상자', () => json({ success: true })]])('전달 대기함을 읽지 못하면: %s', async (_name, reply) => {
  await sameFrame(send({}, ({ page }) => { page.server.on(PENDING, reply); }), () => go('one'));
});

test.each<[string, (scene: Scene) => void]>([
  ['저장 실패', ({ desk }) => { desk.save = () => Promise.resolve(false); }], ['저장하다 멈춤', ({ desk }) => { desk.save = () => Promise.reject(new Error('멈춤')); }],
  ['빈 시트', ({ desk }) => { desk.sheets = [sheet('s1', '첫째', [])]; }], ['시트 없음', ({ desk }) => { desk.sheets = []; }],
])('보낼 수 없는 때: %s', async (_name, prepare) => {
  await sameFrame(send({}, prepare), () => go('one', { push: true }));
});

test.each<[string, unknown]>([
  ['모두 넣음', { ok: 2, total: 2, fail: [] }], ['못 넣은 것 있음', { ok: 1, total: 2, fail: ['둘째'] }], ['넣을 것 없음', { ok: 0, total: 0, fail: [] }], ['저장 못 함', null], ['까닭 칸 없음', { ok: 1, total: 1 }],
])('일괄 저장하고 보낸다: %s', async (_name, result) => {
  await sameFrame(send({}, ({ core, desk }) => { desk.sheets.push(sheet('s3', '빈 것', [])); desk.at = 2; core.saveAll = () => Promise.resolve(result); }), async () => {
    const sent = await go('all', { push: true });
    popup().open('all'); box('[data-savesend="send"]').click(); press('[data-savesend-go]'); await answered();
    return [sent, look()];
  });
});

test('보내는 동안에는 창을 다시 띄우지 않는다', async () => {
  const seen = await sameFrame(send(), async ({ desk }) => {
    const late: { answer(ok: boolean): void } = { answer: () => undefined };
    desk.save = () => new Promise((resolve) => { late.answer = resolve; });
    const first = await go('one'), again = popup().open('one');
    press('[data-savesend-go]');
    late.answer(true); await answered();
    return [first, again, popup().open('one')];
  });
  expect(seen.slice(1, 3)).toEqual(['false', 'true']);
});

const HOT = { hotfix_stage: true };

test('생산 · 시공 단계에서는 메모를 꼭 적고, 물은 뒤에 보낸다', async () => {
  const seen = await sameFrame(send(HOT, ({ desk }) => { desk.sheets = [sheet('s1', '첫째')]; }), async () => {
    const without = await go('one', { note: '  ' });
    const memo = document.querySelector<HTMLTextAreaElement>('[data-savesend-note]')!;
    memo.value = ' 문짝 폭 고침 '; memo.dispatchEvent(new Event('input'));
    const typed = look();
    press('[data-savesend-go]'); await answered();
    vi.stubGlobal('confirm', () => false);
    return [without, typed, look(), memo.value, await go('one', { note: '또' })];
  });
  expect(seen.filter((line) => line.includes('transfer-drawing'))).toHaveLength(1);
  expect(seen.join()).toContain('\\"note\\":\\"문짝 폭 고침\\"');
});

test.each([true, false])('미리 보기와 확인 창 스크립트가 있으면 그것으로 묻고 보낸다(보냄: %s)', async (ok) => {
  const seen = await sameFrame(send(HOT, ({ note }) => {
    Reflect.set(window, 'FomsFixSend', {
      noAck: () => ({ idents: [], orderMade: false }), preview: (id: number, about: unknown) => { note('미리', id, about); return Promise.resolve({ changed_line: '바뀜' }); },
      setChanged: (el: HTMLElement, plan: unknown) => { note('바뀐 도면', el.className, plan); },
      gate: async (id: number, about: Promise<unknown>, text: string) => { note('문', id, await about, text); return { ok, ack: { idents: ['열쇠'], orderMade: true } }; },
      post: (url: string, body: unknown) => { note('보냄', url, body); return Promise.resolve({ success: true }); },
    });
  }), async ({ core, desk }) => {
    core.saveAll = () => Promise.resolve({ ok: 2, total: 2, fail: [] });
    const first = [await go('one', { note: '고침' }), await go('all', { note: '고침' })];
    desk.sheets = []; popup().open('one'); await answered();
    return [first, look()];
  });
  expect(seen.some((line) => line.startsWith('["보냄"'))).toBe(ok);
});

test('바뀐 도면은 답이 온 차례대로 적는다', async () => {
  await sameFrame(send(HOT, ({ note }) => {
    Reflect.set(window, 'FomsFixSend', { noAck: () => ({ idents: [], orderMade: false }), preview: (_id: number, about: object) => Promise.resolve(exact(about)), setChanged: (_el: unknown, plan: unknown) => { note('바뀐 도면', plan); } });
  }), async ({ page }) => {
    const late = delayed();
    page.server.on(PENDING, () => late.reply);
    popup().open('one'); box('[data-savesend="send"]').click();
    page.server.on(PENDING, () => json({ success: true, data: {} }));
    popup().open('all'); await answered();
    late.send(json({ success: true, data: {} })); await answered();
    return [];
  });
});
