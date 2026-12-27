/** 글쇠마다, 함께 누른 것과 화면의 형편을 바꿔 가며 옛 화면과 같은 일이 일어나는지 본다. */
import { expect, test } from 'vitest';
import type { Hands } from './both-wizards';
import { answered, type Options } from './old-wizard';
import { photo, reset, sameWork, SHEETS, typeIn, watcher } from './wire-kit';

type Key = [key: string, code: string];
const HANGUL: Record<string, string> = { a: 'ㅁ', d: 'ㅇ', e: 'ㄷ', i: 'ㅑ', j: 'ㅓ', l: 'ㅣ', p: 'ㅔ', s: 'ㄴ', t: 'ㅅ', u: 'ㅕ', v: 'ㅍ', y: 'ㅛ', z: 'ㅋ', q: 'ㅂ' };
const LETTERS = Object.entries(HANGUL).flatMap(([one, hangul]): Key[] => [one, one.toUpperCase(), hangul].map((key) => [key, `Key${one.toUpperCase()}`]));
const DIGITS = Array.from({ length: 10 }, (_, at): Key[] => [[String(at), `Digit${at}`], [String(at), `Numpad${at}`]]).flat();
const REST: Key[] = [
  ['Escape', 'Escape'], ['?', 'Slash'], ['/', 'Slash'], ['=', 'Equal'], ['+', 'NumpadAdd'], ['-', 'Minus'], ['_', 'Minus'], ['-', 'NumpadSubtract'],
  [']', 'BracketRight'], ['}', 'BracketRight'], ['[', 'BracketLeft'], ['{', 'BracketLeft'], ['ㅔ', 'BracketLeft'],
  ['Delete', 'Delete'], ['Backspace', 'Backspace'], ['ArrowLeft', 'ArrowLeft'], ['ArrowRight', 'ArrowRight'], ['ArrowUp', 'ArrowUp'], ['ArrowDown', 'ArrowDown'],
  ['Enter', 'Enter'], [' ', 'Space'], ['Alt', 'AltLeft'], ['Tab', 'Tab'],
];
const EVERY = [...LETTERS, ...DIGITS, ...REST];
const FEW = EVERY.filter(([key, code]) => !/^[A-Z]$/.test(key) && !/^(Digit|Numpad)[2-8]$/.test(code));
const NONE = {}, CTRL = { ctrlKey: true }, SHIFT = { shiftKey: true }, ALT = { altKey: true }, META = { metaKey: true };
const ALL_WAYS = [NONE, CTRL, SHIFT, ALT, META, { ...CTRL, ...SHIFT }, { ...CTRL, ...ALT }];

const loaded = { state: { v: 1 as const, sheets: SHEETS() }, measure_photos: [photo('p1')] };
const V1: Options = { ui: 'v1', loaded }, V2: Options = { ui: 'v2', loaded };
const by = (id: string): HTMLElement => document.getElementById(id)!;

function press([key, code]: Key, more: object, at: EventTarget = document.activeElement ?? document.body): boolean {
  const evt = new KeyboardEvent('keydown', { key, code, bubbles: true, cancelable: true, ...more });
  at.dispatchEvent(evt);
  at.dispatchEvent(new KeyboardEvent('keyup', { key, code, bubbles: true, cancelable: true }));
  return evt.defaultPrevented;
}

/** 모든 글쇠를 한 번씩 누른다. 누를 때마다 처음 모습으로 되돌린다. */
async function pressAll(hands: Hands, keys: Key[], ways: object[], ids: string[], stage: () => void = () => undefined): Promise<unknown[]> {
  const look = watcher(hands), seen: unknown[] = [];
  for (const way of ways) {
    for (const key of keys) {
      reset(hands, ids);
      stage();
      const stopped = press(key, way);
      await answered();
      seen.push([key, way, stopped, look()]);
    }
  }
  return seen;
}

/** 뒤를 막는 창을 띄운다. happy-dom 은 `:modal` 을 몰라 늘 아니라고 한다. */
function openWindow(): void {
  const one = by('dws-autofill-dialog') as HTMLDialogElement;
  if (one.open) return;
  by('dws-btn-autofill').click();
  Object.defineProperty(one, 'matches', { value: (words: string) => (words === ':modal' ? one.open : HTMLElement.prototype.matches.call(one, words)) });
}

const CASES: [name: string, options: Options, keys: Key[], ways: object[], ids: string[], stage?: () => void][] = [
  ['그림 하나를 골랐을 때', V1, EVERY, ALL_WAYS, ['o-2']],
  ['새 화면에서 그림 하나를 골랐을 때', V2, FEW, [NONE, CTRL, SHIFT], ['o-2']],
  ['고른 것이 없을 때', V1, FEW, [NONE, CTRL], []],
  ['글을 골랐을 때', V1, FEW, [NONE, { ...CTRL, ...SHIFT }], ['o-1']],
  ['여럿을 골랐을 때', V1, FEW, [NONE, CTRL, SHIFT], ['o-1', 'o-2', 'o-3', 'o-4']],
  ['볼 수만 있을 때', { ui: 'v1', loaded: { ...loaded, can_save: false } }, FEW, [NONE, CTRL, SHIFT], ['o-2']],
  ['글을 적는 칸에 있을 때', V1, FEW, [NONE, CTRL], ['o-2'], () => { typeIn(by('dws-form').querySelector<HTMLElement>('[contenteditable]')!); }],
  ['숫자를 적는 칸에 있을 때', V1, FEW, [NONE], ['o-2'], () => { typeIn(by('dws-zoom-range')); }],
  ['사진을 크게 보고 있을 때', V1, FEW, [NONE, CTRL], ['o-2'], () => { by('dws-lightbox').hidden = false; }],
  ['도움말이 떠 있을 때', V1, FEW, [NONE, CTRL], ['o-2'], () => { by('dws-btn-help').click(); }],
  ['창이 떠 있을 때', V1, FEW, [NONE, CTRL], ['o-2'], openWindow],
  ['글 넣기를 켜 두었을 때', V1, FEW, [NONE], [], () => { by('dws-btn-add-text').click(); }],
];

test.each(CASES)('%s 어느 글쇠를 눌러도 옛것과 같다', async (_name, options, keys, ways, ids, stage) => {
  const seen = await sameWork(options, (hands) => pressAll(hands, keys, ways, ids, stage));
  expect(seen.length).toBe(keys.length * ways.length + 1);
}, 300000);

test('잇달아 누르기 · 꾹 누르기 · 한글을 짜 맞추는 Enter · 단추에 초점이 있는 Enter 가 옛것과 같다', async () => {
  await sameWork(V1, async (hands) => {
    const look = watcher(hands), seen: unknown[] = [];
    const ENTER: Key = ['Enter', 'Enter'], RIGHT: Key = ['ArrowRight', 'ArrowRight'], ONE: Key = ['1', 'Digit1'];
    const step = async (run: () => unknown): Promise<void> => { const answer = run(); await answered(); seen.push([answer, look()]); };
    const guessed = (): void => { reset(hands, ['o-2']); Object.assign(hands.state.sheets[0]!.objects[1]!, { part: { label: '정면·도어', src: 'ai', ai: '정면·도어', conf: 0.7 } }); };
    for (const more of [{}, { repeat: true }, { isComposing: true }, { keyCode: 229 }, SHIFT]) await step(() => { guessed(); return press(ENTER, more); });
    for (const id of ['dws-btn-undo', 'dws-mt-size']) await step(() => { guessed(); by(id).focus(); const stopped = press(ENTER, {}); by(id).blur(); return stopped; });
    await step(() => { reset(hands, ['o-1', 'o-2']); return [press(RIGHT, {}), press(RIGHT, {}), press(RIGHT, { repeat: true }), hands.get<unknown[]>('undoStack').length]; });
    await step(() => { hands.state.sheets[0]!.objects[1]!.locked = true; return press(RIGHT, SHIFT); });
    await step(() => { reset(hands, ['o-2']); return [press(ONE, {}), press(['2', 'Digit2'], {}), press(['3', 'Digit3'], { repeat: true })]; });
    for (const more of [{ repeat: true }, {}]) await step(() => { reset(hands, ['o-2', 'o-4']); return press(ONE, more); });
    await step(() => { reset(hands, []); return [press(['a', 'KeyA'], CTRL), press(ONE, {}), press(ONE, { repeat: true })]; });
    await step(() => { reset(hands, ['o-2']); return [press(['i', 'KeyI'], {}), press(['g', 'KeyG'], {}), press(ONE, {})]; });
    await step(() => { reset(hands, ['o-1']); hands.call('armEyedrop'); return press(['Escape', 'Escape'], {}); });
    return seen;
  });
});
