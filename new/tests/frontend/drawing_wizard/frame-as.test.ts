/** 완료 주문의 AS 도면: 탭 표시 · 도장 · AS 시트 만들기 창 · 도면방으로 보내기. */
import { expect, test } from 'vitest';
import type { AsDrawing } from '../../../frontend/drawing_wizard/core/types';
import { html, press, sameFrame, sheet, type Parts, type Scene } from './frame-kit';
import { answered } from './old-wizard';

const ROUND = { round_id: 'r1', no: 2, status: 'OPEN', opened_at: '2026-03-01', memo: '' };

function as(more: Partial<AsDrawing> = {}, prepare: (scene: Scene) => void = () => undefined): Parts {
  const as_drawing = { round: ROUND, as_received_date: '2026-03-02T10:00', original_construction_date: '2025-11-20', locked_sheet_ids: ['s1', 's2'], ...more };
  return {
    old: ['wizard-as'], options: { config: { as_drawing } },
    start: async (core) => { (await import('../../../frontend/drawing_wizard/frame/as')).initAs(core); },
    prepare: (scene) => { drawTabs(3); prepare(scene); },
  };
}

function drawTabs(count: number): void {
  document.getElementById('dws-tabbar')!.innerHTML = Array.from({ length: count }, (_, index) => `<div class="dws-tab">탭${index}</div>`).join('');
}

const look = (): string[] => [html('#dws-tabbar'), html('#dws-as-stamp'), html('.dws-as-dialog')];
const names = (scene: Scene): string[] => scene.desk.sheets.map((one) => `${one.id}:${one.name}`);

test('잠긴 시트와 AS 시트를 탭에 표시하고, AS 시트를 볼 때만 도장을 찍는다', async () => {
  const seen = await sameFrame(as({}, ({ desk }) => { desk.sheets.push(sheet('s3', '붙박이장'), sheet('s4', 'AS 2 문짝')); drawTabs(5); }), (scene) => {
    const first = look();
    scene.desk.at = 2; scene.emit('sheet');
    const second = look();
    drawTabs(4); scene.emit('sheet');
    scene.desk.at = 0; scene.emit('loaded');
    return [first, second, look()];
  });
  expect(seen[0]).toContain('dws-tab-lock');
  expect(seen[0]).toContain('hidden');
  expect(seen[1]).toContain('<strong>AS 2차</strong><span>AS 접수 03-02 · 원래 시공 11-20</span>');
});

test.each([['', ''], ['2026-03-02', ''], ['', '짧은 글']])('접수일 "%s" 시공일 "%s" 도장', async (received, built) => {
  await sameFrame(as({ as_received_date: received, original_construction_date: built, locked_sheet_ids: ['s1'] }, ({ desk }) => { desk.at = 1; }), look);
});

test.each([0, 1])('원래 시트 %i 를 복사해 AS 시트를 만든다', async (index) => {
  const seen = await sameFrame(as({}, ({ desk }) => { desk.sheets[1]!.name = '<b>&"둘째" 복사 2'; }), (scene) => {
    const opened = [look(), document.activeElement?.outerHTML];
    document.querySelector<HTMLSelectElement>('.dws-as-src-sel')!.value = String(index);
    press('[data-as-make]');
    return [opened, look(), names(scene)];
  });
  expect(seen[0]).toContain('&lt;b&gt;');
  expect(seen[2]).toMatch(/AS2 (첫째|<b>)/);
  expect(seen.join()).toContain('AS 시트를 만들었어요');
});

test('빈 시트로 만들거나 닫는다. 창은 한 번만 뜬다', async () => {
  await sameFrame(as(), (scene) => {
    press('[data-as-close]');
    scene.emit('loaded');
    return [look(), names(scene)];
  });
  const seen = await sameFrame(as({ locked_sheet_ids: [] }, ({ desk }) => { desk.sheets = []; desk.at = -1; }), (scene) => {
    const opened = look();
    press('.dws-as-dialog h3');
    press('[data-as-make]');
    return [opened, look(), names(scene)];
  });
  expect(seen[2]).toContain('AS2 도면 9');
  await sameFrame(as(), (scene) => {
    document.querySelector<HTMLInputElement>('input[value="blank"]')!.checked = true;
    document.querySelector<HTMLInputElement>('input[value="copy"]')!.checked = false;
    press('[data-as-make]');
    return names(scene);
  });
});

test('시트가 꽉 찼으면 만들지 않고, 이미 AS 로 시작하는 이름은 그대로 둔다', async () => {
  await sameFrame(as({ locked_sheet_ids: Array.from({ length: 10 }, (_, index) => `s${index}`) }, ({ desk }) => {
    desk.sheets = Array.from({ length: 10 }, (_, index) => sheet(`s${index}`, `시트 ${index}`));
  }), (scene) => { press('[data-as-make]'); return names(scene); });
  await sameFrame(as({}, ({ desk }) => { desk.sheets[0]!.name = 'AS2 장'; }), (scene) => { press('[data-as-make]'); return names(scene); });
  await sameFrame(as({}, ({ desk }) => { desk.sheets[0]!.name = '가'.repeat(60); }), (scene) => { press('[data-as-make]'); return names(scene); });
});

test('볼 수만 있거나 아직 불러오지 않았으면 만들기 창을 띄우지 않는다', async () => {
  await sameFrame(as({}, ({ desk }) => { desk.canSave = false; }), look);
  await sameFrame(as({}, ({ desk }) => { desk.hydrated = false; }), (scene) => { const before = look(); scene.emit('loaded'); return [before, look()]; });
});

test.each([true, false])('도면방에는 AS 도면만 보낸다(차수 있음: %s)', async (hasRound) => {
  const seen = await sameFrame(as({ round: hasRound ? ROUND : null }), async (scene) => {
    const without = await scene.core.pushRoom({ skipConfirm: true });
    Reflect.set(window, 'FomsAsRoomPush', { send: (id: number, options: { skipConfirm: boolean; toast: unknown }) => {
      scene.note('보냄', id, options.skipConfirm, options.toast === scene.core.toast);
      return Promise.resolve('답');
    } });
    const asked = [without, await scene.core.pushRoom({ skipConfirm: true }), await scene.core.pushRoom()];
    await answered();
    return [look(), asked];
  });
  expect(seen.join()).toContain(hasRound ? '["보냄",1,true,true]' : '[AS 도면 시작]');
});

test('AS 주문이 아니면 아무것도 하지 않는다', async () => {
  const { start } = as();
  const seen = await sameFrame({ old: [], start }, look);
  expect(seen).toHaveLength(3);
});
