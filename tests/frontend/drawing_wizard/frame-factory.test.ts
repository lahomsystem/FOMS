/** 도면 장의 공장: 탭 표시와 공장 지정 줄. */
import { expect, test } from 'vitest';
import { html, press, sameFrame, sheet, type Parts, type Scene } from './frame-kit';

function factory(by_sheet: Record<string, number>, can_set = true, prepare: (scene: Scene) => void = () => undefined): Parts {
  return {
    old: ['wizard-factory'], options: { config: { factory: { can_set, by_sheet } } },
    start: async (core) => { (await import('../../../frontend/drawing_wizard/frame/factory')).initFactory(core); },
    prepare: (scene) => {
      document.getElementById('dws-tabbar')!.innerHTML = '<div class="dws-tab">첫째</div><div class="dws-tab">둘째</div><div class="dws-tab">셋째</div>';
      prepare(scene);
    },
  };
}

interface Move { before(on: boolean): void; after(res: object): void; onBlocked(res: object): boolean }

/** 공장 창을 흉내 낸다. 부른 쪽이 건넨 것을 꺼내 준다. */
function fakeDialogs(scene: Scene): Move[] {
  const moves: Move[] = [];
  const plain = (given: object): unknown[] => Object.entries(given).map(([key, value]) => [key, value instanceof Element ? value.className : typeof value === 'function' ? '함수' : value]);
  Reflect.set(window, 'FomsSheetFactory', {
    label: (to: number) => `${to}공장`,
    move: (given: Move) => { scene.note('옮기기', plain(given)); moves.push(given); },
    showBlocked: (given: object) => { scene.note('막힘 창', plain(given)); },
  });
  return moves;
}

const look = (): unknown[] => [html('.dws-tabrow'), html('#dsf-toolrow'), html('#dws-tabbar'), document.activeElement?.outerHTML];

test.each([[{ s1: 2 }], [{ s2: 1 }], [{}]])('공장이 %j 일 때 탭 표시와 줄, 펼치고 접기', async (bySheet) => {
  const seen = await sameFrame(factory(bySheet), (scene) => {
    const first = look();
    press('#dsf-fold');
    scene.desk.at = 1; scene.emit('sheet');
    const second = look();
    scene.desk.sheets = []; scene.emit('loaded');
    return [first, second, look()];
  });
  expect(seen[0]).toContain('고르면 바로 저장돼요. [저장]을 안 눌러도 돼요.');
  expect(seen[0]!.includes('dws-tab-has-fac')).toBe('s1' in bySheet);
});

test('고를 수 없는 사람에게는 표시만, 접을 자리가 없으면 펼친 채 보인다', async () => {
  const seen = await sameFrame(factory({ s2: 2 }, false), look);
  expect(seen[1]).toContain('(없음)');
  await sameFrame(factory({}, true, () => { document.getElementById('dws-v2-tabstatus')!.remove(); }), look);
  await sameFrame(factory({}, true, ({ desk }) => { desk.hydrated = false; }), look);
  await sameFrame(factory({}, true, () => { document.querySelector('.dws-tabrow')!.remove(); }), look);
});

test('공장을 고르면 기다리는 동안 잠그고, 답이 오면 탭을 고친다', async () => {
  const seen = await sameFrame(factory({}), (scene) => {
    press('[data-fac="2"]');   // 공장 창 스크립트가 아직 없다
    const moves = fakeDialogs(scene);
    press('[data-fac="1"]');
    press('[data-fac="2"]');
    moves[0]!.before(true);
    const waiting = look();
    press('[data-fac="2"]');
    moves[0]!.before(false);
    const back = look();
    moves[0]!.after({ data: { factory_by_sheet: { s1: 2 } } });
    const done = look();
    press('[data-fac="1"]');
    moves[1]!.after({ data: {} });
    return [waiting, back, done, look(), moves.length];
  });
  expect(seen[0]).toContain('aria-busy=\\"true\\"');
  expect(seen[2]).toContain('dws-tab-has-fac');
  expect(seen[4]).toBe('2');
  expect(seen.join()).toContain('2공장으로 지정했어요.');
});

test.each([
  ['DRAWING_NOT_CURRENT', 's1', true], ['DRAWING_NOT_CURRENT', 's2', false], ['DRAWING_NOT_CURRENT', undefined, false], ['SAVE_FAILED', 's1', false],
])('막힌 까닭 %s · 시트 %s', async (code, sheetId, isUnsaved) => {
  const seen = await sameFrame(factory({}, true, ({ desk }) => { desk.sheets[0] = sheet('s1', ''); }), (scene) => {
    const moves = fakeDialogs(scene);
    press('[data-fac="2"]');
    return [moves[0]!.onBlocked({ code, data: { sheet_id: sheetId } }), look()];
  });
  expect(seen[0]).toBe(String(isUnsaved));
  expect(seen.join().includes('아직 저장되지 않은 시트예요.')).toBe(isUnsaved);
});
