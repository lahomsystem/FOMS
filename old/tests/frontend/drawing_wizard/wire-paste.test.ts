/** 붙여넣기 · 복사 · 잘라내기를 형편마다 해 보고 옛 화면과 같은 일이 일어나는지 본다. */
import { expect, test } from 'vitest';
import { json } from '../support/server';
import type { Hands } from './both-wizards';
import { answered, API, type Options } from './old-wizard';
import { reset, sameWork, SHEETS, typeIn, watcher } from './wire-kit';

const loaded = { state: { v: 1 as const, sheets: SHEETS() } };
const V1: Options = { ui: 'v1', loaded };
const form = (): HTMLElement => document.querySelector<HTMLElement>('#dws-form [data-dws-form-key="color"]')!;
const image = (name = '붙인.png', type = 'image/png'): File => new File(['점'], name, { type });

interface Clip { kept: Record<string, string>; items?: object[] | null; files?: File[] | null }
function clip(text = '', more: Partial<Clip> = {}): Clip & object {
  const kept: Record<string, string> = text ? { 'text/plain': text } : {};
  return { kept, items: [], files: [], setData: (type: string, value: string) => { kept[type] = value; }, getData: (type: string) => kept[type] ?? '', ...more } as Clip;
}

/** 클립보드 일을 알린다. 브라우저가 하던 대로 두었으면 거짓이다. */
function send(type: 'paste' | 'copy' | 'cut', data: object | null): boolean {
  const evt = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(evt, 'clipboardData', { value: data });
  (document.activeElement ?? document.body).dispatchEvent(evt);
  return evt.defaultPrevented;
}

/** happy-dom 에 없는 `execCommand`. 커서 자리에 글이나 요소를 넣는다. */
function insert(name: string, _ui: boolean, value: string): boolean {
  const picked = window.getSelection(), range = picked?.rangeCount ? picked.getRangeAt(0) : document.createRange();
  if (!picked?.rangeCount) { range.selectNodeContents(document.activeElement!); range.collapse(false); }
  range.deleteContents();
  const piece = document.createElement('template');
  if (name === 'insertHTML') piece.innerHTML = value; else piece.content.append(value);
  range.insertNode(piece.content);
  return true;
}

async function run(hands: Hands, steps: (() => unknown)[]): Promise<unknown[]> {
  hands.page.server.on(`POST ${API}/asset`, () => json({ success: true, data: { key: '새.png', url: '/새.png', width: 80, height: 60 } }));
  Reflect.set(document, 'execCommand', insert);
  const look = watcher(hands), seen: unknown[] = [];
  for (const step of steps) { const answer = step(); await answered(); seen.push([answer, look()]); (document.activeElement as HTMLElement | null)?.blur(); window.getSelection()?.removeAllRanges(); await answered(); }
  return seen;
}

const item = (kind: string, type: string, file: File | null = image()): object => ({ kind, type, getAsFile: () => file });
const pasted = (): (object | null)[] => [
  null, clip(), clip('  '), clip('밖에서 온 글'), clip('두 줄\n글'), clip('', { items: [item('file', 'image/png')] }), clip('글', { items: [item('file', 'image/png')], files: [image('다른.png')] }),
  clip('글', { items: [item('string', 'text/plain'), item('file', 'application/pdf'), item('file', 'image/png', null)] }), clip('', { items: null, files: [image(), image('글.txt', 'text/plain')] }), clip('', { items: null, files: null }),
  clip('', { items: [item('file', 'image/png'), item('file', 'image/jpeg', image('둘.jpg', 'image/jpeg'))] }),
];

test.each([true, false])('도면 · 양식 칸 · 입력 칸 어디에 무엇을 붙여도 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  const seen = await sameWork({ ui: 'v1', loaded: { ...loaded, can_save: can } }, (hands) => run(hands, pasted().flatMap((data) => [
    () => { reset(hands, []); return send('paste', data); },
    () => { reset(hands, ['o-1']); if (can) typeIn(form()); return send('paste', data); },
    () => { reset(hands, []); typeIn(document.getElementById('dws-zoom-range')!); return send('paste', data); },
  ])));
  expect(seen.length).toBe(34);
});

/** 고치는 칸에서 앞의 글자 몇을 고른다. */
function pickLetters(home: Element, count: number): void {
  const walker = document.createTreeWalker(home, NodeFilter.SHOW_TEXT), range = document.createRange();
  let node = walker.nextNode()!;
  while (!node.textContent!.trim()) node = walker.nextNode()!;
  range.setStart(node, 0); range.setEnd(node, count);
  window.getSelection()!.removeAllRanges(); window.getSelection()!.addRange(range);
}

test.each([true, false])('복사하고 잘라 낸 것과 그것을 다시 붙인 결과가 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  await sameWork({ ui: 'v1', loaded: { ...loaded, can_save: can } }, (hands) => run(hands, ([[], ['o-1'], ['o-2'], ['o-1', 'o-3', 'o-4']]).flatMap((ids) => (['copy', 'cut'] as const).flatMap((type) => {
    const data = clip();
    return [
      () => { reset(hands, ids); return [send(type, data), { ...data.kept }]; },
      () => [send('paste', data), send('paste', data)],
      () => send('paste', { ...data, items: [item('file', 'image/png')], files: [image()] }),   // 우리가 복사한 것이 그림보다 먼저다
      () => { reset(hands, ids); if (can) typeIn(form()); return send(type, clip()); },
      () => { reset(hands, ids); typeIn(document.getElementById('dws-zoom-range')!); return send(type, clip()); },
      () => { reset(hands, ids); pickLetters(document.getElementById('dws-form')!, 1); return send(type, clip()); },
      () => { reset(hands, ids); return send(type, null); },
    ];
  }))));
});

test('고치던 글에서 복사해 다시 붙이면 옛것처럼 색과 굵기가 따라오고, 밖에서 온 글은 글자만 들어온다', async () => {
  const seen = await sameWork(V1, (hands) => {
    const edit = (): HTMLElement => {
      reset(hands, ['o-1']);
      Object.assign(hands.state.sheets[0]!.objects[0]!, { text: '굵은 글 하나', runs: [{ t: '굵은', b: true, c: '#e11d1d' }, { t: ' 글 하나' }] });
      hands.call('rebuildAnno');
      hands.call('startEditText', hands.get<Record<string, unknown>>('nodeById')['o-1']);
      const area = hands.get<HTMLElement>('editingTextarea');
      typeIn(area);
      return area;
    };
    return run(hands, ['굵', '밖에서 온 글'].map((words) => () => {
      const area = edit();
      pickLetters(area, 1);
      const copied = send('copy', clip());
      pickLetters(area, 2);
      return [copied, send('paste', clip(words)), area.innerHTML, send('cut', clip())];
    }));
  });
  expect(seen[0]).toContain('[false,true,');
});
