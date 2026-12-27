/**
 * 마법사 창구에 붙어 도는 조각(머리 줄 · AS · 공장 · [저장] 창 · 자르기)을 옛 스크립트와 새 파일로 한 번씩 돌려 견준다.
 * 창구는 가짜다. 조각이 창구에 시킨 일과 바깥으로 나간 것을 `diary` 에 차례대로 적는다.
 */
import { expect, vi } from 'vitest';
import type { Sheet } from '../../../frontend/drawing_wizard/core/types';
import { runOldFile } from '../drawing_detail/document';
import { exact } from './mixed-values';
import { answered, openWizard, type Options, type Page } from './old-wizard';

export interface Scene {
  page: Page;
  /** 창구가 알리는 일(`sheet` · `loaded` · `render`)을 낸다. */
  emit(name: string): void;
  note(...what: unknown[]): void;
  /** 가짜 창구의 상태. 조각이 바꾸기도 한다. */
  desk: Desk;
  /** 창구 그대로. 조각이 함수를 갈아 끼웠는지 볼 때 쓴다. */
  core: FakeCore;
}

export interface Desk { sheets: Sheet[]; at: number; canSave: boolean; hydrated: boolean; isDirty: boolean; save: () => Promise<boolean> }

const makeSheet = (id: string, name: string): Sheet => ({ id, name, objects: [] } as unknown as Sheet);
export const sheet = (id: string, name: string, objects: unknown[] = [{ id: `${id}-그림`, type: 'image' }]): Sheet => ({ id, name, form: {}, objects } as unknown as Sheet);

function fakeCore(desk: Desk, note: Scene['note'], listeners: Record<string, (() => void)[]>) {
  const add = (made: Sheet): void => { if (desk.sheets.length < 10) { desk.sheets.push(made); desk.at = desk.sheets.length - 1; } };
  return {
    orderId: 1, stageW: 1478, stageH: 1040,
    on: (name: string, listener: () => void): void => { note('듣기', name); (listeners[name] ??= []).push(listener); },
    state: () => ({ sheets: desk.sheets }),
    sheet: () => desk.sheets[desk.at] ?? null,
    tabbar: () => document.getElementById('dws-tabbar'),
    canSave: () => desk.canSave, hydrated: () => desk.hydrated, isDirty: () => desk.isDirty,
    addSheet: (): void => { note('빈 시트'); add(makeSheet(`새${desk.sheets.length}`, '도면 9')); },
    duplicateSheet: (index: number): void => { note('복제', index); add(makeSheet(`새${desk.sheets.length}`, `${desk.sheets[index]!.name} 복사`)); },
    markDirty: (): void => { note('고침'); }, renderTabs: (): void => { note('탭 그림'); },
    toast: (text: string, options?: { retry?: unknown }): void => { note('알림', text, options); },
    save: (options?: object): Promise<boolean> => { note('저장', options); return desk.save(); },
    saveAll: (): Promise<unknown> => Promise.resolve(null), queueSheets: (): Promise<unknown> => Promise.resolve(null),
    pushRoom: (options?: object): Promise<unknown> => { note('도면방', options); return Promise.resolve(true); },
    refreshPending: (): void => { note('대기함 새로'); },
  };
}
export type FakeCore = ReturnType<typeof fakeCore>;

export interface Parts {
  /** 옛 스크립트(`static/js/drawing/` 아래). 적은 차례대로 돌린다. */
  old: string[];
  /** 새 파일을 켠다. */
  start(core: FakeCore): Promise<void>;
  options?: Options;
  /** 스크립트가 돌기 전에 화면과 창구를 손본다. */
  prepare?(scene: Scene): void;
}

/** `act` 가 돌려준 것과 `diary` 를 견주고 새것의 것을 돌려준다. */
export async function sameFrame({ old, start, options, prepare }: Parts, act: (scene: Scene) => Promise<unknown[]> | unknown[]): Promise<string[]> {
  const seen: string[][] = [];
  for (const isNew of [false, true]) {
    const page = await openWizard(options);
    const diary: string[] = [], listeners: Record<string, (() => void)[]> = {};
    const note = (...what: unknown[]): void => { diary.push(exact(what)); };
    const desk: Desk = { sheets: [sheet('s1', '첫째'), sheet('s2', '둘째')], at: 0, canSave: true, hydrated: true, isDirty: false, save: () => Promise.resolve(true) };
    const core = fakeCore(desk, note, listeners);
    const scene: Scene = { page, note, desk, core, emit: (name) => { (listeners[name] ?? []).forEach((listener) => { listener(); }); } };
    vi.spyOn(console, 'warn').mockImplementation((...given: unknown[]) => { note('경고', ...given.map(String)); });
    prepare?.(scene);
    if (isNew) await start(core);
    else { Reflect.set(window, 'FomsWizardCore', core); old.forEach((name) => { runOldFile(`drawing/${name}`); }); }
    await answered();
    const result = (await act(scene)).map(exact);
    await answered();
    seen.push([...result, ...diary]);
    Reflect.deleteProperty(window, 'FomsWizardCore');
  }
  expect(seen[1]).toEqual(seen[0]);
  return seen[1]!;
}

/** 서로 다른 자리와 크기를 준다. happy-dom 은 자리를 모두 0 으로 준다. */
export function place(el: Element, left: number, top: number, width: number, height: number): void {
  vi.spyOn(el, 'getBoundingClientRect').mockImplementation(() => new DOMRect(left, top, width, height));
}

export const html = (selector: string): string => document.querySelector(selector)?.outerHTML ?? '(없음)';
export const press = (selector: string): void => { document.querySelector<HTMLElement>(selector)!.click(); };
