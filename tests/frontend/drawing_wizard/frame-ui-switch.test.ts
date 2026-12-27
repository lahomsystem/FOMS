/** 예전 화면과 새 화면 갈아타기, 알림 소켓 잇기. */
import { afterEach, expect, test, vi } from 'vitest';
import { sameFrame, type Parts, type Scene } from './frame-kit';
import { answered } from './old-wizard';

function screen(ui: 'v1' | 'v2', prepare: (scene: Scene) => void = () => undefined): Parts {
  return {
    old: ['wizard-ui-switch'], options: { ui },
    start: async (core) => { (await import('../../../frontend/drawing_wizard/frame/ui-switch')).initUiSwitch(core); },
    prepare: (scene) => {
      vi.spyOn(document, 'cookie', 'set').mockImplementation((text) => { scene.note('쿠키', text); });
      vi.spyOn(window.location, 'replace').mockImplementation((to) => { scene.note('다시 연다', String(to)); });
      document.body.insertAdjacentHTML('beforeend', '<button data-dws-ui-switch="v3"></button><button data-dws-ui-switch="v1"></button><button data-dws-ui-switch="v2"></button>');
      prepare(scene);
    },
  };
}

async function pressAll(): Promise<unknown[]> {
  for (const button of document.querySelectorAll<HTMLElement>('[data-dws-ui-switch]')) { button.click(); await answered(); }
  return [];
}

test.each(['v1', 'v2'] as const)('%s 에서 다른 화면으로만 간다', async (ui) => {
  const other = ui === 'v1' ? 'v2' : 'v1';
  const seen = await sameFrame(screen(ui), pressAll);
  expect(seen).toContain(`["쿠키","dws_ui=${other}; Max-Age=31536000; Path=/erp/drawing-workbench; SameSite=Lax"]`);
  expect(seen.join()).not.toContain(`dws_ui=${ui};`);
});

test.each([
  ['저장됨', () => Promise.resolve(true), true], ['저장 못 함', () => Promise.resolve(false), true],
  ['저장 못 했고 그만둠', () => Promise.resolve(false), false], ['끊김', () => Promise.reject(new Error('끊김')), false],
])('고치던 것이 있으면 먼저 저장한다: %s', async (_name, save, answer) => {
  await sameFrame(screen('v1', ({ desk, note }) => {
    Object.assign(desk, { isDirty: true, save });
    vi.stubGlobal('confirm', (text: string) => { note('물음', text); return answer; });
  }), pressAll);
});

test('저장하지 못했어도 그사이 고친 것이 없어졌으면 묻지 않는다', async () => {
  const seen = await sameFrame(screen('v1', ({ desk, note }) => {
    Object.assign(desk, { isDirty: true, save: () => { desk.isDirty = false; return Promise.resolve(false); } });
    vi.stubGlobal('confirm', (text: string) => { note('물음', text); return true; });
  }), pressAll);
  expect(seen.join()).not.toContain('물음');
});

test.each([{ canSave: false }, { hydrated: false }])('저장할 수 없으면(%j) 그냥 바꾼다', async (state) => {
  const seen = await sameFrame(screen('v1', ({ desk }) => { Object.assign(desk, { isDirty: true }, state); }), pressAll);
  expect(seen.join()).not.toContain('저장');
});

const OUTSIDE = ['io', 'FOMSDrawingAlert', 'FOMSUrgentAlert', 'FOMS_DEBUG', '__wizardAlertSocket'];
afterEach(() => { OUTSIDE.forEach((name) => { Reflect.deleteProperty(window, name); }); });

const bridge = (prepare: (scene: Scene) => void = () => undefined): Parts => ({
  old: ['wizard-alert-bridge'], start: async () => { (await import('../../../frontend/drawing_wizard/frame/alert-bridge')).connect(); },
  prepare: (scene) => { OUTSIDE.forEach((name) => { Reflect.deleteProperty(window, name); }); prepare(scene); },
});

/** 소켓 라이브러리와 알림 창을 흉내 낸다. */
function giveOutside({ note }: Scene, names: string[], isDebugging = false): void {
  const socket = { on: (name: string, listener: () => void) => { note('소켓 듣기', name); listener(); } };
  names.forEach((name) => {
    Reflect.set(window, name, name === 'io' ? (options: object) => { note('소켓 열기', options); return socket; } : { bindSocket: (given: unknown) => { note(name, given === socket); } });
  });
  Reflect.set(window, 'FOMS_DEBUG', isDebugging);
  vi.spyOn(console, 'log').mockImplementation((...given: unknown[]) => { note('기록', ...given); });
}

test.each([[['io', 'FOMSDrawingAlert', 'FOMSUrgentAlert'], true], [['io', 'FOMSUrgentAlert'], false]] as const)('알림 창 %j 에 소켓을 건넨다', async (names, isDebugging) => {
  const seen = await sameFrame(bridge((scene) => { giveOutside(scene, [...names], isDebugging); }), () => { vi.advanceTimersByTime(20_000); return []; });
  expect(seen).toContain('["FOMSUrgentAlert",true]');
  expect(seen.filter((line) => line.includes('소켓 열기'))).toHaveLength(1);
});

test.each([0, 699, 700, 7_699, 7_700, 9_000])('늦게 실린 스크립트를 기다린다(%i ms 뒤에 실림)', async (late) => {
  const seen = await sameFrame(bridge(({ note }) => { Reflect.set(window, 'FOMS_DEBUG', note !== undefined); }), (scene) => {
    vi.advanceTimersByTime(late);
    giveOutside(scene, ['io', 'FOMSDrawingAlert'], true);
    vi.advanceTimersByTime(20_000);
    return [];
  });
  expect(seen.join().includes('소켓 열기')).toBe(late < 7_700);
});

test('소켓을 만들다 실패하면 적기만 한다', async () => {
  const seen = await sameFrame(bridge((scene) => {
    giveOutside(scene, ['FOMSDrawingAlert']);
    Reflect.set(window, 'io', () => { throw new Error('소켓 없음'); });
  }), () => { vi.advanceTimersByTime(20_000); return []; });
  expect(seen).toEqual(['["경고","[wizard-alert] 소켓 생성 실패:","Error: 소켓 없음"]']);
});
