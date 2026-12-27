/** 그림 종류 · 자동 배치 · 시트 나누기 · 왼쪽 목록 · 계산 칸 시험이 함께 쓰는 것. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import type { ImageObject, PartLabel, SheetObject } from '../../../frontend/drawing_wizard/core/types';
import type { PartGuess } from '../../../frontend/drawing_wizard/part/ai';
import type { Lookalike, MemorySetup, Verdict } from '../../../frontend/drawing_wizard/part/memory';
import { everything, type Hands } from './both-wizards';
import { look } from './draw-kit';
import { exact } from './mixed-values';
import { answered } from './old-wizard';

const EVENTS = ['render', 'change', 'added', 'removed', 'batch', 'labels', 'arrange', 'undo', 'split'];

/** 화면 전체. 자주 쓰는 글 차림 · 저장 상태 · 빈 도면 안내는 다른 조각이 채우므로 뺀다. */
function screen(): HTMLElement {
  const body = document.body.cloneNode(true) as HTMLElement;
  body.querySelectorAll('#dws-preset-menu, #dws-save-status, .dws-empty-title, .dws-empty-sub').forEach((one) => { one.remove(); });
  return body;
}

/** 한 걸음마다 도면과 화면 전체, 바깥에 알린 일, `log` 에 적힌 것을 남긴다. */
export async function watchAll(hands: Hands, steps: (() => unknown)[], log: unknown[] = []): Promise<unknown[]> {
  EVENTS.forEach((name) => { hands.get<Record<string, unknown[]>>('coreHandlers')[name] = [(data: unknown) => { log.push(exact([name, data])); }]; });
  const seen: unknown[] = [];
  for (const step of steps) {
    const answer = await step();
    await answered();
    vi.advanceTimersByTime(40);   // 딱지는 다음 그림 틀에 그린다
    seen.push([answer, everything(hands), look(screen()), log.splice(0)]);
  }
  return seen;
}

/** 새 코드인가. 옛것은 화면을 열 때 종류 칸을 이미 채워 두었다. */
const isNew = (): boolean => !(document.getElementById('dws-mt-part') as HTMLSelectElement).options.length;

type Fakes = Record<string, (...given: never[]) => unknown>;
interface Waiting<T> { done(value: T): void; fail(): void }

export interface Minds {
  /** AI 에 물은 차례대로 쌓인다. 부르면 그 그림의 답이 온다. */
  asked: ((guess: PartGuess | null) => void)[];
  /** 모델을 다 받았다고 알리거나, 받지 못했다고 알린다. */
  warmed: Waiting<void>[];
  cached: Waiting<boolean>[];
  verdict: (o: ImageObject) => Verdict | null | 'fail' | 'throw';
  alike: (o: ImageObject, label: PartLabel) => Lookalike[];
  /** 기억을 켜며 건넨 것. */
  setup: MemorySetup | null;
  log: unknown[];
}

let minds: Minds;
let fakes: { FomsPartAI: Fakes; FomsPartMemory: Fakes };

/** `sameInBoth` 의 `prepare` 로 준다. 옛 스크립트가 `window` 에 거는 AI 와 기억을 그 자리에서 가짜로 바꾼다. */
export function beforeMinds(): void {
  minds = { asked: [], warmed: [], cached: [], verdict: () => null, alike: () => [], setup: null, log: [] };
  const mine = minds;
  const wait = <T>(list: Waiting<T>[]) => (): Promise<T> => new Promise((done, fail) => { list.push({ done, fail: () => { fail(new Error('실패')); } }); });
  fakes = {
    FomsPartAI: { classify: () => new Promise((done) => { mine.asked.push(done); }), warm: wait(mine.warmed), cached: wait(mine.cached) },
    FomsPartMemory: {
      init: (setup: MemorySetup) => { mine.setup = setup; },
      follow: (o: ImageObject, guess: PartGuess) => {
        const answer = mine.verdict(o);
        mine.log.push(exact(['기억에 묻는다', o, guess]));
        if (answer === 'throw') throw new Error('기억이 깨짐');
        return answer === 'fail' ? Promise.reject(new Error('기억 실패')) : Promise.resolve(answer);
      },
      spread: (_sheet: unknown, o: ImageObject, label: PartLabel) => { mine.log.push(exact(['닮은 것을 찾는다', o.id, label])); return Promise.resolve(mine.alike(o, label)); },
      labelsChanged: () => { mine.log.push('이름표가 바뀌었다'); },
      remember: (o: ImageObject, guess: PartGuess) => { mine.log.push(exact(['기억한다', o, guess])); },
    },
  };
  Object.entries(fakes).forEach(([name, given]) => {
    let real: object | undefined;
    Object.defineProperty(window, name, { configurable: true, enumerable: true, get: () => real, set: (made: object) => { real = Object.assign(made, given); } });
  });
}

/** 종류를 알아보는 AI 와 기억을 흉내 낸다. 셈은 따로 견주었으므로 여기서는 언제 무엇을 묻는지만 본다. 새것이면 단추도 잇는다. */
export async function openMinds(hands: Hands): Promise<Minds> {
  hands.set('autosaveSuspended', true);   // 자동 저장은 화면을 여는 조각이 켜서 새것에는 아직 없다
  if (!isNew()) return minds;
  const files = { FomsPartAI: await import('../../../frontend/drawing_wizard/part/ai'), FomsPartMemory: await import('../../../frontend/drawing_wizard/part/memory') };
  Object.entries(fakes).forEach(([name, given]) => {
    const file = files[name as keyof typeof files] as unknown as Record<string, () => unknown>;
    Object.entries(given).forEach(([key, fake]) => { vi.spyOn(file, key).mockImplementation(fake as () => unknown); });
  });
  wire(hands);
  hands.call('refreshPartBadges');   // 옛것은 도면을 그리며 이미 불렀다
  return minds;
}

/** 단추에 거는 일을 옛 `init` 의 차례대로 한다. 새것에서만 부른다. */
function wire(hands: Hands): void {
  const on = (id: string, act: () => unknown): void => { document.getElementById(id)?.addEventListener('click', () => { act(); }); };
  giveBom();
  hands.call('initBomPanel');
  on('dws-products-toggle', () => hands.call('toggleProducts'));
  on('dws-btn-panel', () => hands.call('toggleDrawer'));
  on('dws-products-backdrop', () => hands.call('closeDrawer'));
  on('dws-photos-toggle', () => hands.call('togglePhotos'));
  hands.call('initPartSelect');
}

/** 계산 칸 조각(bom/panel.ts)이 아직 `window` 에서 찾는 것을 걸어 둔다. import 로 바뀌면 지운다. */
function giveBom(): void {
  ['calc', 'rules', 'rules-dialog', 'results', 'form'].forEach((name) => { (new Function(readFileSync(`static/js/drawing/bom-${name}.js`, 'utf8')) as () => void)(); });
}

export const click = (id: string): void => { document.getElementById(id)!.click(); };

export function picture(id: string, label?: PartLabel, more: object = {}): object {
  return { id, type: 'image', key: `${id}.png`, x: 100, y: 200, w: 300, h: 200, natural_w: 1200, natural_h: 800, rotation: 0, ...(label && { part: { label, src: 'ai', ai: label, conf: 0.9, head: 'h1' } }), ...more };
}

export const text = (id: string, words: string, more: object = {}): object => ({ id, type: 'text', x: 1100, y: 100, w: 200, rotation: 0, text: words, size: 20, color: '#000000', bold: false, align: 'left', ...more });

export const objectsOf = (hands: Hands): SheetObject[] => hands.state.sheets[hands.get<number>('current')]!.objects;

/** 시트에 있는 것을 바꾸고 다시 그린다. */
export function lay(hands: Hands, objects: object[]): void {
  hands.state.sheets[hands.get<number>('current')]!.objects = structuredClone(objects) as SheetObject[];
  hands.call('rebuildAnno');
}

/** 화면은 늘 싣지만 `runOld` 는 wizard.js 까지만 싣는 v2 칸 셈을 옛것에 마저 싣는다. */
export function giveSlots(): void { (new Function(readFileSync('static/js/drawing/v2-slots.js', 'utf8')) as () => void)(); }

/** 자동 배치가 묻는 창에서 글이 `words` 로 시작하는 단추를 누른다. 창이나 단추가 없으면 거짓이다. */
export function choose(words: string): boolean {
  const found = [...document.querySelectorAll<HTMLElement>('dialog button')].find((one) => one.textContent!.startsWith(words));
  found?.click();
  return !!found;
}

export const guess = (label: PartLabel, more: Partial<PartGuess> = {}): PartGuess => ({
  label, ai: label, conf: 0.8, head: 'h1', fam: 'front', famConf: 0.7, feat: new Float32Array(2), fv: 'f1', ...more,
});
