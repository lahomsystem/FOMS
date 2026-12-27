/** 자재표 계산 칸과 규칙 창을 옛것과 똑같이 눌러 보고, 화면 · 시트에 남긴 계산 · 보낸 요청을 견준다. */
import { expect, test, vi } from 'vitest';
import type { BomRulesInfo } from '../../../frontend/drawing_wizard/bom/rules';
import type * as Panel from '../../../frontend/drawing_wizard/bom/panel';
import type { Product, Sheet } from '../../../frontend/drawing_wizard/core/types';
import { cut, json, page as htmlAnswer, type Reply } from '../support/server';
import { html, press, sameFrame, sheet as plainSheet, type Parts, type Scene } from './frame-kit';
import { exact } from './mixed-values';
import { answered } from './old-wizard';

const URL_RULES = '/api/orders/drawing-wizard/bom-rules';
const GET = `GET ${URL_RULES}`, POST = `POST ${URL_RULES}`;
const NUMBERS = {
  door_gap_phoenix_pair: 34, door_gap_phoenix_single: 30, door_gap_other_pair: 8, door_gap_other_single: 4,
  door_std_heights: [1960, 2060, 2160, 2260, 2360], door_ceiling_margin: 90, nomold_cut: 45, nomold_step: 5, rod_cut: 35,
  maida_w_cut: 5, maida_h_cut: 15, drawer_zone: 753, sr_small_gap: 55, sr_small_value: 60, sr_minus: 30, sr_step: 10, sheet_len: 2440, ep_plus_hinged: 10,
};
const rules = (more: Partial<BomRulesInfo> = {}): BomRulesInfo => ({ rules: { ...NUMBERS, rod_cut: 40 }, defaults: NUMBERS, label: 's2', version: 2, can_edit: true, changed_by: '홍길동', changed_at: '2026-03-01 14:03', ...more });
const PRODUCT = { index: 0, name: '몰딩 피닉스 붙박이장', spec: '3660×600×2300', price: null } as Product;
const TEXT = '[SR]\n60*2440=2\n[DOOR]\n483*2160=4\nㄴ피닉스바 2EA\n[옷봉]\n960=1';
const mods = (count: number): object[] => Array.from({ length: count }, (_, at) => ({ w: 900 - at, doors: 2, drawers: at % 2 ? 3 : 0, rods: 1 }));
const filled = (more: object = {}): Sheet => ({
  ...plainSheet('s1', '첫째', [{ id: 't', type: 'text', text: TEXT }, { id: 'n', type: 'text', text: '60*2440=1' }, { id: 'g', type: 'image' }]),
  calc: { in: { line: 'mold', handle: 'phoenix', nomold: 'ceiling', W: 3660, D: 600, H: 2300, zone: 753, door_h: 0, ep: 1, sr_l: 0, sr_r: 0, mods: mods(4), ...more }, mode: 'shadow' },
} as unknown as Sheet);

let panel: typeof Panel | null = null;
const api = (): typeof Panel => panel ?? (Reflect.get(window, 'FomsBomPanel') as typeof Panel);

let start: () => boolean = () => false;

interface Setting { info?: Partial<BomRulesInfo>; product?: Product | null; reply?: Reply; posted?: Reply; before?(scene: Scene): void }

/** 칸을 켜는 것까지 해 둔다. 여는 일은 장면이 한다. */
function parts({ info = {}, product = PRODUCT, reply, posted, before }: Setting = {}): Parts {
  panel = null;
  return {
    old: ['bom-calc', 'bom-rules', 'bom-rules-dialog', 'bom-results', 'bom-form', 'bom-panel'],
    start: async () => { panel = await import('../../../frontend/drawing_wizard/bom/panel'); },
    prepare: (scene) => {
      const { page, note, core } = scene, pass = window.fetch;
      vi.stubGlobal('fetch', (url: string, init?: RequestInit) => { note('요청', url, init); return pass(url, init); });
      vi.stubGlobal('confirm', (text: string) => { note('물음', text); return true; });
      vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element, options) { note('보이게', this.outerHTML.slice(0, 80), options); });
      const focus = Reflect.get(HTMLElement.prototype, 'focus') as (options?: FocusOptions) => void;
      vi.spyOn(HTMLElement.prototype, 'focus').mockImplementation(function (this: HTMLElement, options) { note('초점', this.outerHTML.slice(0, 80), options); focus.call(this, options); });
      page.server.on(GET, reply ?? (() => json({ success: true, data: rules(info) })));
      page.server.on(POST, posted ?? ((sent) => json({ success: true, data: rules({ rules: { ...NUMBERS, ...(sent.body as { rules: object }).rules }, label: 's3', version: 3, can_edit: undefined }) })));
      scene.desk.sheets[0] = filled();
      before?.(scene);
      start = () => api().init({
        host: document.getElementById('dws-calc')!, button: document.getElementById('dws-btn-calc'), getSheet: core.sheet, getProduct: () => product,
        canSave: core.canSave, onChange: core.markDirty, toast: core.toast, onOpenChange: (on) => { note('여닫음', on); },
      });
    },
  };
}
const HOST = '#dws-calc', DIALOG = '#dws-calc-rules-dialog';
const at = <T extends HTMLElement>(selector: string, nth = 0): T => document.querySelectorAll<T>(selector)[nth]!;
const values = (): unknown[] => [...document.querySelectorAll<HTMLInputElement | HTMLSelectElement>(`${HOST} input, ${HOST} select, ${DIALOG} input`)].map((one) => one.value);
const focused = (): string | undefined => document.activeElement?.outerHTML.slice(0, 160);
const look = ({ desk }: Scene): unknown[] => [html(HOST), html('#dws-btn-calc'), html(DIALOG), values(), at(`${HOST} .dws-calc-top`)?.scrollTop, focused(), exact(desk.sheets), Object.entries(localStorage)];
const button = (text: string): HTMLElement => [...document.querySelectorAll<HTMLElement>(`${HOST} button, ${DIALOG} button`)].find((one) => one.textContent.includes(text))!;
function enter(box: HTMLInputElement | HTMLSelectElement, value: string): void {
  box.value = value;
  box.dispatchEvent(new Event(box instanceof HTMLSelectElement ? 'change' : 'input', { bubbles: true }));
}

/** 칸을 켜고 연 다음 `acts` 를 하나씩 하며 그때마다 본 것을 적는다. */
const walk = (setting: Setting, acts: ((scene: Scene) => unknown)[]): Promise<string[]> => sameFrame(parts(setting), async (scene) => {
  const steps: unknown[] = [start(), look(scene)];
  press('#dws-btn-calc');
  steps.push(look(scene));
  await answered();
  steps.push(look(scene));
  for (const act of acts) {
    steps.push(act(scene));
    await answered();
    steps.push(look(scene));
  }
  return steps;
});

test('칸을 열어 값을 고치면 다시 셈하고 시트에 남긴다', async () => {
  const fields = `${HOST} .dws-calc-field`, box = (name: string): HTMLInputElement => [...document.querySelectorAll(fields)].find((one) => one.textContent.startsWith(name))!.querySelector('input,select')!;
  await walk({}, [
    () => { press(`${HOST} .dws-calc-info`); }, () => { press(`${HOST} .dws-calc-more`); }, () => { at(`${HOST} .dws-calc-top`).scrollTop = 40; api().sync(); }, () => { press(`${HOST} .dws-calc-more`); },
    () => { button('제품·치수').click(); }, () => { button('계산식 보기').click(); },
    ...['제품 종류', '손잡이', '무몰딩 문', '드러난 옆면'].map((name, i) => () => { enter(box(name), ['nomold', 'other', 'std', '2'][i]!); }),
    ...['전체 폭', '깊이', '천장 높이', '서랍 칸', '문 높이', '옆벽 SR 왼쪽', '옆벽 SR 오른쪽'].map((name, i) => () => { box(name).focus(); enter(box(name), ['3700.4', '-5', '2400', '', '2100', '30', 'x'][i]!); }),
    () => { button('제품 규격 다시 넣기').click(); }, () => { button('제품·치수').click(); },
    () => { button('+ 모듈').click(); }, () => { enter(at(`${HOST} tbody input`, 4), '450'); }, () => { enter(at(`${HOST} tbody select`, 1), '3'); }, () => { at(`${HOST} .dws-calc-del`, 1).click(); },
    () => { press(`${HOST} .dws-calc-close`); }, ({ desk }) => { desk.sheets[0]!.objects = []; api().sync(); }, () => { press('#dws-btn-calc'); },
  ]);
});

test('남는 폭을 옆벽 SR 에 나눠 넣는다', async () => {
  await walk({}, [() => { button('나눠 넣기').click(); }]);
  const widths = [0, 3500, 3594, 3595, 4194, 4195];
  await walk({}, widths.map((W) => ({ desk }) => { desk.sheets[0] = filled({ W }); api().sync(); }));
  await walk({}, [{ mods: [] }, { mods: [], W: 0 }, { sr_l: 20 }, { mods: null }, { W: 0, door_h: 2000, sr_r: 3 }].map((more) => ({ desk }) => { desk.sheets[0] = filled(more); api().sync(); }));
});

test('열어 보기만 해서는 시트가 바뀌지 않고, 처음 고칠 때 계산이 붙는다', async () => {
  const bare = (scene: Scene): void => { scene.desk.sheets[0] = plainSheet('s1', '첫째', []); };
  await walk({ before: bare }, [() => { button('+ 모듈').click(); }, () => { button('+ 모듈').click(); }, ({ desk }) => { desk.at = 1; api().sync(); }, ({ desk }) => { desk.at = 0; api().sync(); }, ({ desk }) => { desk.at = 5; api().sync(); }]);
  const width = (): HTMLInputElement => at(`${HOST} .dws-calc-field input`);
  await walk({ before: bare, product: null }, [() => { width().focus(); enter(width(), '3000'); }, () => { api().sync(); }]);   // 치던 칸이 새로 그려지지 않는다
  await walk({ before: ({ desk }) => { desk.sheets[0] = { ...filled(), calc: { mode: 'insert' } } as unknown as Sheet; } }, [() => { enter(width(), '3000'); }]);
  await walk({}, [({ desk }) => { desk.sheets[0]!.calc = filled({ W: 1 }).calc; enter(width(), '3000'); }]);   // 다시 맞추기 전에 계산이 바뀌었다
  await walk({ before: bare, product: null, info: { label: 'd1', version: 0 } }, [() => { button('제품·치수').click(); }, ({ desk }) => { desk.at = 1; api().sync(); }]);
  await walk({ before: (scene) => { scene.desk.canSave = false; }, info: { can_edit: false } }, [() => { button('모듈').click(); }, () => { enter(at(`${HOST} tbody input`), '500'); }, () => { button('규칙 보기').click(); }]);
  await walk({ before: (scene) => { bare(scene); scene.desk.canSave = false; } }, []);
});

test('모듈은 스물넷까지 더한다', async () => {
  await walk({ before: (scene) => { scene.desk.sheets[0] = filled({ mods: mods(23) }); } }, [() => { button('+ 모듈').click(); }, () => { button('+ 모듈').click(); }]);
});

test('규칙을 못 받으면 알리고, 다시 열면 다시 받는다', async () => {
  for (const reply of [() => cut, () => htmlAnswer(502), () => json({ success: false }), () => json({ success: true, data: null }), () => json({ success: true, data: rules() }, 500)] as Reply[]) {
    await walk({ reply }, [({ page }) => { page.server.on(GET, () => json({ success: true, data: rules() })); press('#dws-btn-calc'); }, () => { press('#dws-btn-calc'); }]);
  }
  await sameFrame(parts(), async (scene) => {   // 받는 사이에 닫았다가 다시 연다
    start();
    api().toggle(); api().toggle();
    await answered();
    const closed = look(scene);
    api().toggle();
    await answered();
    return [...closed, ...look(scene)];
  });
});

test('칸 폭은 끌거나 글쇠로 바꾸고 이 브라우저에 기억한다', async () => {
  const grip = `${HOST} .dws-calc-grip`;
  const drag = (name: string, clientX: number) => () => { const event = new MouseEvent(name, { clientX, cancelable: true }); at(grip).dispatchEvent(event); return event.defaultPrevented; };
  const key = (name: string) => ({ note }: Scene) => {
    const heard = (): void => { note('바깥 글쇠', name); };
    document.addEventListener('keydown', heard);
    const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
    at(grip).dispatchEvent(event);
    document.removeEventListener('keydown', heard);
    return event.defaultPrevented;
  };
  await walk({}, [drag('pointermove', 5), drag('pointerdown', 500), drag('pointermove', 460), drag('pointermove', 10), drag('pointerup', 10), drag('pointermove', 600), drag('pointerdown', 10), drag('pointercancel', 10), key('ArrowRight'), key('ArrowLeft'), key('ArrowUp')]);
  for (const kept of ['300', '900', '모름']) await walk({ before: () => { localStorage.setItem('dws-calc-width', kept); } }, [key('ArrowRight')]);
});

const inputs = (): HTMLInputElement[] => [...document.querySelectorAll<HTMLInputElement>(`${DIALOG} input`)];
const openRules = (): void => { const opener = button('규칙 고치기'); opener.focus(); opener.click(); };

test('규칙을 저장하면 보낸 본문이 같고, 새 규칙으로 다시 셈한다', async () => {
  const seen = await walk({}, [
    openRules, () => { enter(inputs()[8]!, '35'); }, () => { enter(inputs()[4]!, '1900 2000,2100'); }, () => { enter(inputs()[0]!, '1.5'); button('규칙 저장').click(); },
    () => { enter(inputs()[0]!, '3 4'); button('규칙 저장').click(); }, () => { enter(inputs()[0]!, ''); button('규칙 저장').click(); }, () => { enter(inputs()[0]!, ' 40 '); button('규칙 저장').click(); },
    openRules, () => { button('기본값으로').click(); }, openRules, () => { vi.stubGlobal('confirm', () => false); button('기본값으로').click(); button('규칙 저장').click(); },
  ]);
  expect(seen.filter((one) => one.includes('"method":"POST"')).length).toBe(2);
});

test('규칙을 저장하지 못하면 까닭을 알리고, 남이 먼저 고쳤으면 새 값을 불러온다', async () => {
  const conflict: Reply = () => json({ success: false, code: 'REVISION_CONFLICT' }, 409);
  const refused: Reply[] = [() => json({ success: false, message: '범위를 벗어났습니다.' }, 400), () => json({ success: false, error: '권한이 없습니다.' }, 403), () => htmlAnswer(500), () => cut, () => json({ success: true, data: rules() }, 500)];
  for (const posted of refused) await walk({ posted }, [openRules, () => { button('규칙 저장').click(); }]);
  await walk({ posted: conflict }, [openRules, ({ page }) => { page.server.on(GET, () => json({ success: true, data: rules({ label: 's9', version: 9, changed_by: '' }) })); enter(inputs()[8]!, '1'); button('규칙 저장').click(); }]);
  await walk({ posted: conflict }, [openRules, ({ page }) => { page.server.on(GET, () => cut); button('규칙 저장').click(); }]);
});

test('규칙 창이 열린 동안 누른 글쇠는 도면에 닿지 않는다', async () => {
  const key = (from: () => EventTarget, init: KeyboardEventInit) => ({ note }: Scene) => {
    const heard = (): void => { note('도면이 들음', init.key); };
    document.addEventListener('keydown', heard);
    const event = new KeyboardEvent('keydown', { bubbles: true, cancelable: true, ...init });
    from().dispatchEvent(event);
    document.removeEventListener('keydown', heard);
    return event.defaultPrevented;
  };
  const inside = (): EventTarget => inputs()[0]!, outside = (): EventTarget => document.body;
  const save: KeyboardEventInit = { key: 'ㄴ', code: 'KeyS', ctrlKey: true };
  const acts = [key(inside, { key: 'a' }), key(outside, { key: 'Delete' }), key(inside, save), key(outside, { ...save, key: 's', code: '', ctrlKey: false, metaKey: true }), key(inside, { ...save, repeat: true }), key(inside, { key: 's' })];
  await walk({}, [openRules, ...acts, () => { button('닫기').click(); }, key(outside, save), key(outside, { key: 'a' }), openRules, () => { at<HTMLElement>(`${DIALOG} .dws-calc-close`).click(); },
    openRules, () => { button('계산식 보기').click(); api().sync(); at<HTMLElement>(`${HOST} .dws-calc-rules-row button`).remove(); at<HTMLElement>(`${DIALOG} .dws-calc-close`).click(); }]);
  await walk({ info: { can_edit: false, changed_at: undefined, label: '모르는 판' } }, [() => { button('규칙 보기').click(); }, key(inside, save)]);
});

test('칸이 시트를 가릴 때만 배율과 제품 목록을 바꾼다', async () => {
  const rooms = [500, 0, 1000, 1181, 1182, 1183, 1477, 1478, 2000].flatMap((avail) => [0.5, 0.8, 1, 1.2].flatMap((zoom) => [true, false].map((productsOpen) => ({ avail, zoom, stageW: 1478, productsOpen }))));
  const seen = await sameFrame(parts(), () => [...rooms.map((one) => api().roomPlan(one)), api().roomPlan(null), api().roomPlan({ ...rooms[0]!, stageW: 0 }), api().sync()]);
  expect(new Set(seen).size).toBeGreaterThan(6);
});
