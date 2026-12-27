/** 새 화면(v2)의 셈과 배치를 옛 스크립트와 새 모듈로 한 벌씩 꺼내, 같은 자료를 넣어 견주는 도구. */

import { vi } from 'vitest';
import type * as check from '../../../frontend/drawing_wizard/v2/check';
import type * as chrome from '../../../frontend/drawing_wizard/v2/chrome';
import type * as fill from '../../../frontend/drawing_wizard/v2/fill';
import type * as hero from '../../../frontend/drawing_wizard/v2/hero';
import type * as layout from '../../../frontend/drawing_wizard/v2/layout';
import type * as base from '../../../frontend/drawing_wizard/v2/layout-base';
import type * as left from '../../../frontend/drawing_wizard/v2/left';
import type * as memory from '../../../frontend/drawing_wizard/part/memory';
import type * as notes from '../../../frontend/drawing_wizard/v2/notes';
import type * as pack from '../../../frontend/drawing_wizard/v2/pack';
import type * as paper from '../../../frontend/drawing_wizard/v2/paper';
import type * as plan from '../../../frontend/drawing_wizard/v2/plan';
import type * as right from '../../../frontend/drawing_wizard/v2/right';
import type * as shell from '../../../frontend/drawing_wizard/v2/shell';
import type * as size from '../../../frontend/drawing_wizard/v2/size';
import type * as slots from '../../../frontend/drawing_wizard/v2/slots';
import type * as text from '../../../frontend/drawing_wizard/v2/text';
import type { ImageObject, Sheet, SheetForm, SheetObject, TextObject } from '../../../frontend/drawing_wizard/core/types';
import type { V2Core } from '../../../frontend/drawing_wizard/v2/core-types';
import type { ArrangeOptions, Mode, Plan, PlanContext, V2Api, V2Settings } from '../../../frontend/drawing_wizard/v2/types';
import { hung, runOldFile, same, type Side } from '../drawing_detail/document';
import { anyPart, picture, type Dice } from './part-kit';
import { fakeCore } from './v2-fake-core';

export interface Kit {
  check: typeof check;
  chrome: typeof chrome;
  fill: typeof fill;
  hero: typeof hero;
  layout: typeof layout & Pick<typeof base, 'AREA' | 'COLGAP' | 'CROWD_PCT' | 'HEAD_MIN_W' | 'MIN_TEXT' | 'NOTE_PAD_X' | 'NOTE_PAD_Y' | 'STAMP_PAD'>;
  left: typeof left;
  memory: typeof memory;
  notes: typeof notes;
  pack: typeof pack;
  paper: typeof paper;
  plan: typeof plan;
  right: typeof right;
  /** 옛 스크립트는 읽자마자 돌므로, 부를 때 읽는다. */
  shell: Pick<typeof shell, 'init'>;
  size: typeof size;
  slots: typeof slots;
  text: typeof text;
}

const OLD_FILES = ['part-pack', 'part-layout', 'part-status', 'v2-slots', 'v2-pack', 'v2-hero', 'v2-fill', 'v2-layout', 'v2-plan', 'v2-text', 'v2-check',
  'v2-left', 'v2-size', 'v2-paper', 'v2-notes', 'v2-right', 'v2-chrome', 'part-memory'];
const NAMES = ['FomsPartPack', 'FomsPartLayout', 'FomsPartStatus', 'FomsV2Slots', 'FomsV2Pack', 'FomsV2Hero', 'FomsV2Fill', 'FomsV2Layout', 'FomsV2Plan',
  'FomsV2Text', 'FomsV2Check', 'FomsV2Left', 'FomsV2Size', 'FomsV2Paper', 'FomsV2Notes', 'FomsV2Right', 'FomsV2Chrome', 'FomsV2', 'FomsWizardCore',
  'FomsPartMemory'];

function oldKit(): Kit {
  OLD_FILES.forEach((name) => runOldFile(`drawing/${name}`));
  const shellOf = { init: (core: V2Core): void => { hung.FomsWizardCore = core; runOldFile('drawing/v2-shell'); } };
  return { check: hung.FomsV2Check, chrome: hung.FomsV2Chrome, fill: hung.FomsV2Fill, hero: hung.FomsV2Hero, layout: hung.FomsV2Layout, left: hung.FomsV2Left,
    memory: hung.FomsPartMemory, notes: hung.FomsV2Notes, pack: hung.FomsV2Pack, paper: hung.FomsV2Paper, plan: hung.FomsV2Plan, right: hung.FomsV2Right,
    shell: shellOf, size: hung.FomsV2Size, slots: hung.FomsV2Slots, text: hung.FomsV2Text } as Kit;
}

/** 문서를 새로 연 것처럼 모듈을 처음부터 다시 읽는다. */
async function newKit(): Promise<Kit> {
  vi.resetModules();
  return {
    check: await import('../../../frontend/drawing_wizard/v2/check'),
    chrome: await import('../../../frontend/drawing_wizard/v2/chrome'),
    fill: await import('../../../frontend/drawing_wizard/v2/fill'),
    hero: await import('../../../frontend/drawing_wizard/v2/hero'),
    layout: { ...await import('../../../frontend/drawing_wizard/v2/layout'), ...await import('../../../frontend/drawing_wizard/v2/layout-base') },
    left: await import('../../../frontend/drawing_wizard/v2/left'),
    memory: await import('../../../frontend/drawing_wizard/part/memory'),
    notes: await import('../../../frontend/drawing_wizard/v2/notes'),
    pack: await import('../../../frontend/drawing_wizard/v2/pack'),
    paper: await import('../../../frontend/drawing_wizard/v2/paper'),
    plan: await import('../../../frontend/drawing_wizard/v2/plan'),
    right: await import('../../../frontend/drawing_wizard/v2/right'),
    shell: await import('../../../frontend/drawing_wizard/v2/shell'),
    size: await import('../../../frontend/drawing_wizard/v2/size'),
    slots: await import('../../../frontend/drawing_wizard/v2/slots'),
    text: await import('../../../frontend/drawing_wizard/v2/text'),
  };
}

/** 한 장면을 옛것과 새것으로 돌려 답이 같은지 본다. `before` 는 스크립트를 읽기 전에 할 일이다. */
export function sameV2<T>(scene: (kit: Kit) => T | Promise<T>, before: () => void = () => undefined): Promise<T> {
  return same(NAMES, async (side: Side) => {
    before();
    return scene(side === '옛' ? oldKit() : await newKit());
  });
}

export const SETTINGS: V2Settings = { lowToUnsorted: true, photoFirst: true, sameScale: true, lockMoved: true };

export function textOf(id: string, text: string, more: Partial<TextObject> = {}): TextObject {
  return { id, type: 'text', x: 0, y: 0, w: 60, rotation: 0, text, size: 20, color: '#111111', bold: false, align: 'left', ...more };
}

export function sheetWith(objects: SheetObject[], form: Partial<SheetForm> = {}): Sheet {
  return { id: 's1', name: '1', form: { checks: {}, layout: { cols: [], addr: 0, rows: [], top: 0 }, cell_font: 12, ...form }, objects };
}

/** 그림 하나. 배치가 놓은 자리에 그대로 있는 것 · 조금 밀린 것 · 멀리 옮긴 것 · 잠근 것 · 돌린 것이 섞인다. */
export function anyImage(roll: Dice, id: string): ImageObject {
  const w = 60 + roll.upTo(500), h = 60 + roll.upTo(400), part = anyPart(roll);
  const o = picture(id, { x: roll.upTo(1200), y: roll.upTo(800), w, h, natural_w: 100 + roll.upTo(1700), natural_h: 100 + roll.upTo(1200) });
  const off = roll.pick([0, 0, 0, 5, 6, 7, 90]);
  if (part) {
    if (roll.next() < 0.6) part.arr = [o.x + off, o.y, o.w, o.h - roll.pick([0, 0, 0, 6, 7])];
    o.part = part;
  }
  if (roll.next() < 0.06) o.locked = true;
  if (roll.next() < 0.06) o.rotation = roll.pick([90, 15.5, -30, 360, 0.3]);
  return o;
}

const HEADS = ['[SR]\n60*2440=2', '[EP]', ' [DOOR]\n500*2100=4\n450*2100=2', '[옷봉]\n900'];
const NOTES = ['좌벽 스라 맞춤', '뒷벽 띄움\n걸레받이 확인', 'ㄱ자 상판'];

function anyText(roll: Dice, n: number): TextObject {
  const [front, words] = roll.pick([['t', ['메모', '폭 1200', '[너무 길어서 머리글이 아닌 글]']], ['b', HEADS], ['b', HEADS], ['n', NOTES], ['nc', NOTES], ['st', ['비규격', '급함']]] as const);
  const o = textOf(`${front}-${n}`, roll.pick(words), { x: roll.upTo(1300), y: roll.upTo(900), w: roll.pick([0, 1, 40, 120, 260]), size: roll.pick([0, 14, 20, 28]) });
  if (roll.next() < 0.08) o.locked = true;
  return o;
}

/** 도형 · 펜 · 선. */
function anyMark(roll: Dice, n: number): SheetObject {
  const at = { x: roll.upTo(1300), y: roll.upTo(900), w: 10 + roll.upTo(200), h: 10 + roll.upTo(120) }, stroke = { stroke: '#ff0000', strokeWidth: 2 };
  const base = { id: `m-${n}`, rotation: roll.pick([0, 0, 30]), ...stroke, ...(roll.next() < 0.1 ? { locked: true as const } : {}) };
  if (roll.next() < 0.5) return { ...base, ...at, type: roll.pick(['rect', 'ellipse']) };
  const points = Array.from({ length: roll.pick([4, 4, 7, 12]) }, (_, k) => (k % 2 ? at.y : at.x) + roll.upTo(150));
  return { ...base, type: roll.pick(['pen', 'arrow', 'line']), points };
}

/** 그림 · 자재표 · 특이 사항 · 도형이 섞인 시트. */
export function anySheet(roll: Dice, most = 9): Sheet {
  const objects: SheetObject[] = Array.from({ length: roll.upTo(most + 1) }, (_, n) => anyImage(roll, `o-${n}`));
  Array.from({ length: roll.upTo(8) }, (_, n) => objects.push(anyText(roll, n)));
  Array.from({ length: roll.upTo(4) }, (_, n) => objects.push(anyMark(roll, n)));
  const ids = objects.map(({ id }) => id), some = (): string[] => ids.filter(() => roll.next() < 0.15);
  const form: Partial<SheetForm> = {
    v2_ai: roll.next() < 0.5 ? objects.filter(({ type }) => type === 'image').map(({ id }) => `${id}=${roll.pick(['f', 'i', 'd', 'x'])}${roll.upTo(130)}`).join(' ') : '',
    v2_pin: some().join(' '), v2_kind: roll.pick(['', '', 'kitchen', 'fridge']), v2_layout: roll.pick(['', 'band', 'column', 'x']),
    v2_pick: roll.pick(['', '', 'band', 'column', 'x']), v2_style: roll.pick(['', '', 'even', 'hero']),
    v2_hero_size: roll.pick(['', '', '130', '999', 'abc']), order_list_on: roll.pick(['', '', '1']),
  };
  return sheetWith(objects, form);
}

export function anySettings(roll: Dice): V2Settings {
  return { lowToUnsorted: roll.next() < 0.7, photoFirst: roll.next() < 0.7, sameScale: roll.next() < 0.7, lockMoved: roll.next() < 0.8 };
}

/** 계획을 세울 때 마법사가 주는 것. 어떤 그림은 원본 크기나 견줄 크기를 모른다. */
export function anyContext(roll: Dice): PlanContext {
  const readable = roll.pick([0, 14, 30]), known = roll.pick([0, 0.9, 1, 1]);
  return {
    items: (imgs) => imgs.filter((_, n) => n % 9 !== 8).map((o, n) => ({ id: o.id, nw: o.natural_w, nh: o.natural_h, tx: n % 4 ? readable : 0, order: n % 5 ? n : undefined })),
    baseline: (imgs) => Object.fromEntries(imgs.filter((_, n) => (n * 7 % 10) / 10 < known).map((o, n) => [o.id, { w: 200, h: 90 + (n * 37) % 200 }])),
    productText: roll.pick(['', '몰딩 여닫이', '하부장 주방', '양문형 냉장고장']), settings: anySettings(roll),
  };
}

/** 화면 조각들이 받는 창구를 흉내 낸다. 부른 것을 차례대로 적고, 켜고 끄는 값은 `now` 로 바꾼다. */
export function fakeApi(sheet: Sheet | null) {
  const made = fakeCore(sheet), { log } = made;
  const now = Object.assign(made.now, { mode: 'auto' as Mode, settings: { ...SETTINGS }, plan: null as Plan | null });
  const note = (name: string) => (...args: unknown[]): void => { log.push([name, ...args]); };
  const api: V2Api = {
    core: made.core, arrange: (reason: string, options: ArrangeOptions) => { log.push(['배치', reason, options]); }, settings: () => now.settings, setSetting: note('설정'),
    mode: () => now.mode, setMode: note('방식'), refresh: note('새로 그림'), plan: () => now.plan, relabel: note('종류'), selectIds: note('고름'),
    split: note('나누기'), pickTemplate: note('틀'), unpinAll: note('고정 풀기'),
  };
  return { ...made, api, now };
}
