/**
 * 불러오기 · 저장 · 내보내기를 옛 마법사와 새 마법사에 똑같이 시키고 견준다.
 * 바깥으로 나간 것(보낸 요청의 본문 글자 그대로 · 확인 창 · 내려받기 · 콘솔 경고)을 `diary` 에 차례대로 적고, `look` 이 화면과 함께 돌려준다.
 */
import { expect, vi } from 'vitest';
import type { SheetObject, WizardState } from '../../../frontend/drawing_wizard/core/types';
import { json, type Reply } from '../support/server';
import { everything, shown, type Hands } from './both-wizards';
import { exact } from './mixed-values';
import { runNew } from './new-wizard';
import { answered, API, openWizard, PRESETS_API, runOld, type OldWizard, type Options, type Page } from './old-wizard';

export interface SaveHands extends Hands {
  /** 앞으로 뜰 확인 창에 할 답. 다 쓰면 [확인]을 누른다. */
  confirms: boolean[];
  on(route: string, reply: Reply): void;
  diary: string[];
}
export type SaveAct = (hands: SaveHands) => Promise<unknown[]>;
type Names = Record<string, unknown>;

/** 저장할 때 서버가 늘 주는 답. */
export const SAVED = (at = '2026-03-11T12:00:00'): Reply => () => json({ success: true, data: { updated_at: at } });
export const PUT = `PUT ${API}`;
export const PNG = `POST ${API}/sheet-png`;

/** `FormData` 에 담는 것을 차례대로 적어 둔다. happy-dom 은 담은 파일의 이름을 잊는다. */
let packed = new WeakMap<object, unknown[]>();

function watchForms(): void {
  packed = new WeakMap();
  const append = Reflect.get(FormData.prototype, 'append') as (...given: unknown[]) => void;
  vi.spyOn(FormData.prototype, 'append').mockImplementation(function (this: FormData, ...given: unknown[]) {
    packed.set(this, [...(packed.get(this) ?? []), given.map((one) => (one instanceof Blob ? [one.type, one.size] : one))]);
    append.apply(this, given);
  });
}

const bodyText = (body: unknown): unknown => (body instanceof FormData ? packed.get(body) : body ?? null);

function reason(value: unknown): unknown { return value instanceof Error ? `${value.name}: ${value.message}` : value; }

/** 화면 밖으로 나가는 길마다 적는 사람을 세운다. */
function watch(page: Page, diary: string[], confirms: boolean[]): void {
  const note = (...what: unknown[]): void => { diary.push(exact(what)); };
  watchForms();
  const send = window.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    if (url !== PRESETS_API) note('요청', url, { ...init, body: bodyText(init.body) });   // 자주 쓰는 글은 시작할 때 받는 것이라 여기서 보지 않는다
    return send(url, init);
  });
  vi.stubGlobal('confirm', (text: string) => { const answer = confirms.shift() ?? true; note('확인 창', text, answer); return answer; });
  vi.spyOn(console, 'warn').mockImplementation((...given: unknown[]) => { note('경고', ...given.map(reason)); });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) { note('내려받기', this.download, this.href, this.isConnected); });
  let made = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => { made += 1; note('주소 만듦', (blob as Blob).type, (blob as Blob).size); return `blob:test-${made}`; });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { note('주소 버림', url); });
  Reflect.set(window, 'html2canvas', (el: HTMLElement, options: object) => {
    note('찍음', el.id, options, page.root.className, document.getElementById('dws-anno')!.style.visibility, el.style.getPropertyValue('--dws-zoom'), document.getElementById('dws-form')!.textContent.replace(/\s+/g, ' '));
    return Promise.resolve(document.createElement('canvas'));
  });
}

/** 이름표를 기억에 맞추라고 한 때를 적는다. */
function watchMemory(diary: string[]): void {
  Reflect.set(window, 'FomsPartMemory', { labelsChanged: () => { diary.push('이름표 맞춤'); } });
}

const newFiles = (): Promise<Names[]> => Promise.all([
  import('../../../frontend/drawing_wizard/core/load'), import('../../../frontend/drawing_wizard/core/save'),
  import('../../../frontend/drawing_wizard/core/sheet-png'), import('../../../frontend/drawing_wizard/core/export'),
  import('../../../frontend/drawing_wizard/core/export-folder'), import('../../../frontend/drawing_wizard/core/versions'),
  import('../../../frontend/drawing_wizard/core/room-push'), import('../../../frontend/drawing_wizard/core/history'),
  import('../../../frontend/drawing_wizard/core/backup'), import('../../../frontend/drawing_wizard/core/tabs'),
  import('../../../frontend/drawing_wizard/core/save-status'), import('../../../frontend/drawing_wizard/core/tool-mode'),
  import('../../../frontend/drawing_wizard/core/text-edit'), import('../../../frontend/drawing_wizard/core/shape-draw'),
  import('../../../frontend/drawing_wizard/core/pen-draw'), import('../../../frontend/drawing_wizard/core/menus'),
  import('../../../frontend/drawing_wizard/core/els'), import('../../../frontend/drawing_wizard/core/core-events'),
  import('../../../frontend/drawing_wizard/core/tab-delete'), import('../../../frontend/drawing_wizard/core/pending'),
]);

/** 아직 `window` 로 서로를 찾는 조각이 있어 새 조각을 그 이름으로도 놓는다. 모두 import 로 바뀌면 지운다. */
async function nameNewFiles(): Promise<void> {
  const named: Names = {
    FomsSaveStatus: await import('../../../frontend/drawing_wizard/save/status'), FomsWizardToast: await import('../../../frontend/drawing_wizard/frame/toast'),
    FomsWizardChrome: await import('../../../frontend/drawing_wizard/frame/chrome'), FomsReviewMemo: await import('../../../frontend/drawing_wizard/review/memo'),
    FomsReviewCard: await import('../../../frontend/drawing_wizard/review/card'), FomsBomCalc: await import('../../../frontend/drawing_wizard/bom/calc'),
  };
  Object.entries(named).forEach(([name, file]) => { Reflect.set(window, name, file); });
}

async function newCode(): Promise<OldWizard> {
  const files = await newFiles();
  const wiz = (await import('../../../frontend/drawing_wizard/core/state')).wiz as unknown as Names;
  const get = <T>(name: string): T => {
    const file = [wiz, ...files].find((one) => name in one);
    if (!file) throw new Error(`새 코드에 ${name} 이 없습니다.`);
    return file[name] as T;
  };
  return {
    get,
    set: (name, value) => { wiz[name] = value; },
    call: <T>(name: string, ...args: unknown[]) => get<(...given: unknown[]) => T>(name)(...args),
  };
}

/** 처음 다른 자리의 앞뒤만 보인다. 화면을 통째로 적으면 무엇이 다른지 찾을 수 없다. */
function firstDifference(before: unknown[], after: unknown[]): object | null {
  const step = Array.from({ length: Math.max(before.length, after.length) }, (_, index) => index).find((index) => before[index] !== after[index]);
  if (step === undefined) return null;
  const [old, now] = [String(before[step]), String(after[step])];
  const at = Array.from({ length: old.length + 1 }, (_, index) => index).find((index) => old[index] !== now[index]) ?? 0;
  const near = (text: string): string => text.slice(Math.max(0, at - 400), at + 400).replace(/\\+/g, '');
  return { step, old: near(old), now: near(now) };
}

/** 스크립트가 돌기 전에 화면을 손본다. */
type Prepare = (page: Page, diary: string[]) => void;

export async function sameSaving(options: Options, act: SaveAct, prepare: Prepare = () => undefined): Promise<unknown[]> {
  const seen: unknown[][] = [];
  for (const isNew of [false, true]) {
    const page = await openWizard(options);
    const diary: string[] = [], confirms: boolean[] = [];
    watch(page, diary, confirms);
    page.server.on(PUT, SAVED());
    page.server.on(PNG, () => json({ success: true, data: { ok: true } }));
    prepare(page, diary);
    if (isNew) { await nameNewFiles(); await runNew(); }
    const code = isNew ? await newCode() : await runOld(page);
    if (isNew) code.call('loadSavedDirHandle');
    await settle();
    watchMemory(diary);
    const hands: SaveHands = {
      page, diary, confirms, on: page.server.on, get: code.get, set: code.set, call: code.call,
      get state() { return code.get<WizardState>('state'); },
    };
    seen.push((await act(hands)).map(exact));
  }
  expect(firstDifference(seen[0]!, seen[1]!)).toBeNull();
  return seen[0]!;
}

const isOff = (id: string): boolean | undefined => (document.getElementById(id) as HTMLButtonElement | null)?.disabled;

/** 지금 화면과 그때까지 바깥으로 나간 일. 적은 것은 비운다. */
export function look(hands: SaveHands): string {
  const marks = ['hydrated', 'loadFailed', 'canSave', 'saveInFlight', 'saveFailed', 'lastSavedAt', 'lastSaveAuto', 'baseUpdatedAt', 'autosaveSuspended', 'autosaveStopped', 'zoom', 'annoMode'];
  return exact([
    hands.diary.splice(0), everything(hands), marks.map((name) => hands.get(name)),
    ['dws-btn-save', 'dws-btn-save-all', 'dws-btn-room-push'].map(isOff),
    ['dws-btn-save', 'dws-save-status', 'dws-autosave-banner', 'dws-restore-banner', 'dws-customer', 'dws-tabbar', 'dws-product-list', 'dws-pending', 'dws-toast-host', 'dws-version-dialog', 'dws-note-dialog', 'dws-export-dir', 'dws-logo-popup'].map(shown),
    document.querySelector('.dws-review-card')?.outerHTML ?? '', Object.entries(localStorage), document.getElementById('dws-root')!.className,
  ]);
}

/** 밀린 답과 짧게 미룬 일을 끝까지 돌린다. 되풀이되는 자동 저장(45초)은 건드리지 않는다. */
export async function settle(): Promise<void> {
  for (let turn = 0; turn < 4; turn += 1) {
    await answered();
    vi.advanceTimersByTime(80);
  }
  await answered();
}

/** 부른 일이 끝나면 돌려준 값과 화면을 함께 본다. */
export async function done(hands: SaveHands, name: string, ...args: unknown[]): Promise<unknown[]> {
  let result: unknown = '(아직)';
  void Promise.resolve(hands.call<Promise<unknown>>(name, ...args)).then((value) => { result = value; }, (error: unknown) => { result = ['실패', String(error)]; });
  await settle();
  return [name, result, look(hands)];
}

export const text = (id: string, more: object = {}): object => ({ id, type: 'text', x: 100, y: 200, w: 80, text: '메모', size: 20, color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true, ...more });
export const image = (id: string, more: object = {}): object => ({ id, type: 'image', x: 200, y: 300, w: 200, h: 150, key: `pics/${id}.png`, natural_w: 400, natural_h: 300, rotation: 0, ...more });

export interface SheetSeed { id?: string; name?: string; form?: object; objects?: object[]; product_index?: number | null }

/** 시트 여럿이 저장돼 있던 도면. */
export function sheets(...seeds: SheetSeed[]): Options {
  return { loaded: { state: {
    v: 1, updated_at: '2026-03-10T09:00:00',
    sheets: seeds.map((seed, index) => ({ id: `s${index + 1}`, name: `시트 ${index + 1}`, presets_seeded: true, ...seed, form: { bom_row: '1', ...seed.form }, objects: (seed.objects ?? [image(`i${index + 1}`)]) as SheetObject[] })),
  } } };
}
