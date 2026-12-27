/** 같은 일을 옛 마법사와 새 마법사에 시키고, 본 것이 글자까지 같은지 본다. */
import { expect } from 'vitest';
import type { SheetObject, WizardState } from '../../../frontend/drawing_wizard/core/types';
import { exact } from './mixed-values';
import { runNew } from './new-wizard';
import { openWizard, runOld, stageJson, type Options, type Page } from './old-wizard';

/** 옛것과 새것을 같은 이름으로 다룬다. */
export interface Hands {
  page: Page;
  readonly state: WizardState;
  call<T = unknown>(name: string, ...args: unknown[]): T;
  get<T = unknown>(name: string): T;
  /** 마법사의 여러 파일이 함께 고치는 상태(`wiz`)만 바꾼다. */
  set(name: string, value: unknown): void;
}

/** 돌려준 목록을 견준다. 나중에 또 바뀌는 것은 그 자리에서 `exact` 로 적어 둔다. */
export type Act = (hands: Hands) => unknown[] | Promise<unknown[]>;
type Names = Record<string, unknown>;

const newFiles = (): Promise<Names[]> => Promise.all([
  import('../../../frontend/drawing_wizard/core/form'), import('../../../frontend/drawing_wizard/core/logo'),
  import('../../../frontend/drawing_wizard/core/form-layout'), import('../../../frontend/drawing_wizard/core/divider-move'),
  import('../../../frontend/drawing_wizard/core/new-sheet'), import('../../../frontend/drawing_wizard/core/nodes'),
  import('../../../frontend/drawing_wizard/core/stage'), import('../../../frontend/drawing_wizard/core/node-size'),
  import('../../../frontend/drawing_wizard/core/history'), import('../../../frontend/drawing_wizard/core/selection'),
  import('../../../frontend/drawing_wizard/core/tool-mode'), import('../../../frontend/drawing_wizard/core/els'),
  import('../../../frontend/drawing_wizard/core/core-events'), import('../../../frontend/drawing_wizard/core/object-actions'),
  import('../../../frontend/drawing_wizard/core/align'), import('../../../frontend/drawing_wizard/core/mini-toolbar'),
  import('../../../frontend/drawing_wizard/core/clipboard'), import('../../../frontend/drawing_wizard/core/menus'),
  import('../../../frontend/drawing_wizard/core/text-edit'), import('../../../frontend/drawing_wizard/core/part-pick'),
  import('../../../frontend/drawing_wizard/core/pointer'), import('../../../frontend/drawing_wizard/core/shape-draw'),
  import('../../../frontend/drawing_wizard/core/pen-draw'), import('../../../frontend/drawing_wizard/core/edit-toolbar'),
  import('../../../frontend/drawing_wizard/core/preset-menu'), import('../../../frontend/drawing_wizard/core/image-add'),
  import('../../../frontend/drawing_wizard/core/image-trim'), import('../../../frontend/drawing_wizard/core/part-label'),
  import('../../../frontend/drawing_wizard/core/part-memory'), import('../../../frontend/drawing_wizard/core/part-arrange'),
  import('../../../frontend/drawing_wizard/core/part-split'), import('../../../frontend/drawing_wizard/core/calc-panel'),
  import('../../../frontend/drawing_wizard/core/side-lists'), import('../../../frontend/drawing_wizard/core/tabs'),
  import('../../../frontend/drawing_wizard/core/load'), import('../../../frontend/drawing_wizard/core/save'),
]);

async function newHands(page: Page): Promise<Hands> {
  const files = await newFiles();
  const wiz = (await import('../../../frontend/drawing_wizard/core/state')).wiz as unknown as Names;
  const get = <T>(name: string): T => {
    const file = [wiz, ...files].find((one) => name in one);
    if (!file) throw new Error(`새 코드에 ${name} 이 없습니다.`);
    return file[name] as T;
  };
  return {
    page, get,
    get state() { return wiz.state as WizardState; },
    set: (name, value) => { wiz[name] = value; },
    call: <T>(name: string, ...args: unknown[]) => get<(...given: unknown[]) => T>(name)(...args),
  };
}

/** `act` 가 돌려준 것을 견주고, 시험이 더 볼 수 있게 옛것의 것을 돌려준다. `prepare` 는 스크립트가 돌기 전에 화면을 손본다. */
export async function sameInBoth(options: Options, act: Act, prepare: () => void | Promise<void> = () => undefined): Promise<unknown[]> {
  const page = await openWizard(options);
  await prepare();
  const old = await runOld(page, { rest: true });
  const before = (await act({ page, get state() { return old.get<WizardState>('state'); }, get: old.get, set: old.set, call: old.call })).map(exact);
  dropDrags();
  const again = await openWizard(options);
  await prepare();
  await runNew();
  const after = (await act(await newHands(again))).map(exact);
  dropDrags();
  expect(after).toEqual(before);
  return before;
}

/** 끌다 만 것을 잊게 한다. 남겨 두면 화면을 치울 때 Konva 가 사라진 판에서 마저 끌려다 멈춘다. */
function dropDrags(): void { (Konva as unknown as { DD: { _dragElements: Map<number, unknown> } }).DD._dragElements.clear(); }

/** 도면에서 달라질 수 있는 것 모두: 시트 · 되돌리기 · 고른 것 · 그림 판 · 양식 · 알림. */
export function everything(hands: Hands): string {
  const { state, get } = hands;
  return exact({
    sheets: state.sheets, undo: get('undoStack'), redo: get('redoStack'),
    marks: ['current', 'dirty', 'userDirty', 'selected', 'selectedIds', 'dragActive'].map((name) => get(name)),
    stage: JSON.parse(stageJson()), form: shown('dws-form'), dividers: shown('dws-dividers'),
    toasts: [...document.querySelectorAll('.dws-toast')].map((one) => one.textContent),
  });
}

export const shown = (id: string): string => document.getElementById(id)?.outerHTML ?? '(없음)';

/** 미니 막대의 모습. 종류 고르기는 단추를 거는 조각이 채우므로 뺀다. */
export function miniBar(): string {
  const bar = document.getElementById('dws-minitoolbar')!.cloneNode(true) as HTMLElement;
  bar.querySelectorAll('#dws-mt-part, .dws-pbadge-hint, .dws-pbadge-ok').forEach((one) => { one.remove(); });
  return bar.outerHTML;
}

/** 시트 하나짜리 도면. 자리표를 새로 깔지 않게 이미 깔았다고 적는다. */
export function drawing(objects: object[], form: object = {}): Options {
  return { loaded: { state: { v: 1, sheets: [{ id: 's1', name: '첫째', presets_seeded: true, form: { bom_row: '1', ...form }, objects: objects as SheetObject[] }] } } };
}
