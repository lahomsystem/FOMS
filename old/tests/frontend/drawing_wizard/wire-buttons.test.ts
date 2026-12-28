/** 화면에 있는 단추 · 고르는 칸을 하나씩 모두 눌러, 옛 화면과 같은 일이 일어나는지 본다. */
import { expect, test, vi } from 'vitest';
import type { Hands } from './both-wizards';
import { answered, type Options } from './old-wizard';
import { photo, reset, sameWork, SHEETS, watcher } from './wire-kit';

const loaded = { state: { v: 1 as const, sheets: SHEETS() }, measure_photos: [photo('p1')], defaults: { color: '검정', phone: '010-0000-0000' } };
const V1: Options = { ui: 'v1', loaded }, V2: Options = { ui: 'v2', loaded };
const by = (id: string): HTMLElement => document.getElementById(id)!;

/** 누를 수 있는 것마다 다시 찾아갈 길. 화면이 다시 그려져도 같은 자리의 것을 누른다. */
function pathTo(one: Element): string {
  if (one.id) return `#${one.id}`;
  const home = one.parentElement!;
  return `${pathTo(home)} > :nth-child(${[...home.children].indexOf(one) + 1})`;
}
const pathsIn = (home: Element): string[] => [...home.querySelectorAll('button, a, select, input, summary, [data-logo], .dws-swatch')].map(pathTo);

/** 단추는 누르고, 고르는 칸은 값을 바꾸었다고 알린다. 초점을 빼앗기지 않게 누름을 막았으면 참이다. */
function use(one: HTMLElement): boolean {
  if (one instanceof HTMLSelectElement) one.selectedIndex = one.options.length - 1;
  if (one instanceof HTMLInputElement && one.type === 'range') one.value = '120';
  if (one instanceof HTMLSelectElement || one instanceof HTMLInputElement) ['input', 'change'].forEach((type) => { one.dispatchEvent(new Event(type, { bubbles: true })); });
  const down = new MouseEvent('mousedown', { bubbles: true, cancelable: true });
  one.dispatchEvent(down);
  one.click();
  return down.defaultPrevented;
}

/** 누르면 화면을 떠나거나 파일 창이 뜨는 것 말고 `home` 에 있는 것을 모두 두 번씩 누른다. */
async function useAll(hands: Hands, home: string, ids: string[], stage: () => void): Promise<unknown[]> {
  const look = watcher(hands), seen: unknown[] = [];
  for (const path of pathsIn(document.querySelector(home)!)) {
    if (path === '#dws-btn-exit') continue;
    reset(hands, ids);
    stage();
    for (const turn of [1, 2]) {
      const one = document.querySelector<HTMLElement>(path);
      const kept = one && use(one);
      await answered();
      seen.push([path, turn, kept, look()]);
    }
  }
  return seen;
}

const nothing = (): void => undefined;
const CASES: [name: string, options: Options, home: string, ids: string[], atLeast: number][] = [
  ['예전 화면 전체', V1, '#dws-root', ['o-1'], 200],
  ['새 화면 전체', V2, '#dws-root', ['o-2'], 200],
  ['볼 수만 있는 화면 전체', { ui: 'v1', loaded: { ...loaded, can_save: false } }, '#dws-root', ['o-2'], 100],
  ['빈 도면 전체', { ui: 'v1' }, '#dws-root', [], 200],
  ['그림을 고른 막대', V1, '#dws-minitoolbar', ['o-2'], 20],
  ['도형을 고른 막대', V1, '#dws-minitoolbar', ['o-3'], 20],
  ['여럿을 고른 화면', V1, '#dws-root', ['o-1', 'o-2', 'o-3', 'o-4'], 200],
];

test.each(CASES)('%s: 무엇을 눌러도 옛것과 같다', async (_name, options, home, ids, atLeast) => {
  const seen = await sameWork(options, (hands) => useAll(hands, home, ids, nothing));
  expect(seen.length).toBeGreaterThan(atLeast);
}, 300000);

test('글을 고치는 중에 막대를 눌러도 옛것처럼 고친 글에 먹는다', async () => {
  const seen = await sameWork(V1, (hands) => useAll(hands, '#dws-minitoolbar', ['o-1'], () => {
    hands.call('startEditText', hands.get<Record<string, unknown>>('nodeById')['o-1']);
  }));
  expect(seen.length).toBeGreaterThan(20);
}, 300000);

test('고치던 자재 자리표에서 지우기를 누르면 옛것처럼 글을 비우고 마친다', async () => {
  const seen = await sameWork(V1, async (hands) => {
    const look = watcher(hands);
    reset(hands, ['o-1']);
    Object.assign(hands.state.sheets[0]!.objects[0]!, { text: '[SR]\n' });
    hands.call('rebuildAnno');
    hands.call('startEditText', hands.get<Record<string, unknown>>('nodeById')['o-1']);
    const { placeholder } = hands.get<{ placeholder: boolean }>('editCtx');
    by('dws-mt-del-text').click();
    await answered();
    return [placeholder, hands.state.sheets[0]!.objects.length, hands.get<unknown[]>('undoStack').length, look()];
  });
  expect(seen.slice(0, 2)).toEqual(['true', '3']);
});

test('메뉴와 로고 창은 바깥을 눌러야 닫히고, 도움말과 크게 보기는 어두운 데를 눌러야 닫힌다', async () => {
  await sameWork(V1, async (hands) => {
    const look = watcher(hands), seen: unknown[] = [];
    const steps: (() => void)[] = [
      ...['preset', 'shape', 'export', 'tools'].flatMap((name) => [() => { document.getElementById(`dws-btn-${name}`)?.click(); }, () => { by('dws-canvas').click(); }]),
      () => { by('dws-btn-preset').click(); }, () => { by('dws-btn-shape').click(); },
      () => { by('dws-logo-cell').click(); }, () => { by('dws-canvas').click(); },
      () => { document.elementFromPoint = () => by('dws-logo-cell'); hands.call('passthroughToForm', new MouseEvent('click')); by('dws-canvas').click(); }, () => { vi.advanceTimersByTime(460); by('dws-canvas').click(); },   // 창을 연 그 누름
      () => { by('dws-btn-help').click(); }, () => { by('dws-help').firstElementChild!.dispatchEvent(new MouseEvent('click', { bubbles: true })); }, () => { by('dws-help').click(); },
      () => { by('dws-lightbox').hidden = false; by('dws-lightbox').firstElementChild!.dispatchEvent(new MouseEvent('click', { bubbles: true })); },
      () => { by('dws-lightbox').hidden = false; by('dws-lightbox').click(); },
    ];
    for (const step of steps) { step(); await answered(); seen.push(look()); }
    return seen;
  });
});

test('저장하지 않은 것이 있을 때만 떠나기 전에 묻는다', async () => {
  const seen = await sameWork(V1, (hands) => [false, true].map((dirty) => {
    hands.set('dirty', dirty);
    const evt = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(evt);
    return evt.defaultPrevented;
  }));
  expect(seen.slice(0, 2)).toEqual(['false', 'true']);
});
