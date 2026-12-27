/** 단추와 글쇠를 이어 붙인 화면을 통째로 켜고 견주는 시험이 함께 쓰는 것. */
import { vi } from 'vitest';
import type { MeasurePhoto } from '../../../frontend/drawing_wizard/core/types';
import type { RawSheet } from '../../../frontend/drawing_wizard/core/raw-types';
import { json } from '../support/server';
import { everything, sameInBoth, type Act, type Hands } from './both-wizards';
import { exact } from './mixed-values';
import { PRESETS_API, type Options } from './old-wizard';
import { PNG, PUT, SAVED, watch } from './save-kit';

export const photo = (key: string): MeasurePhoto => ({ key, filename: `${key}.jpg` }) as MeasurePhoto;

export const SHEETS = (): RawSheet[] => [
  {
    id: 's1', name: '거실장', form: { customer_name: 'CLAUDE-TEST-손님', color: '흰색' }, presets_seeded: true,
    objects: [
      { id: 'o-1', type: 'text', x: 300, y: 200, w: 200, text: '글 하나', size: 20, color: '#000000' },
      { id: 'o-2', type: 'image', x: 200, y: 300, w: 400, h: 300, key: 'k1', natural_w: 800, natural_h: 600 },
      { id: 'o-3', type: 'rect', x: 700, y: 300, w: 120, h: 80, stroke: '#e11d1d', strokeWidth: 2 },
      { id: 'o-4', type: 'image', x: 900, y: 300, w: 200, h: 150, key: 'k2', natural_w: 800, natural_h: 600 },
    ],
  },
  { id: 's2', name: '주방', form: {}, presets_seeded: true, objects: [] },
] as RawSheet[];

/** 요소마다 한 줄. 속성을 적은 차례는 화면에 드러나지 않아 가나다순으로 맞춘다. */
function linesOf(root: Element): string[] {
  const lines: string[] = [];
  const walk = (one: Node, at: string): void => {
    if (!(one instanceof Element)) { if (one.textContent) lines.push(`${at} ${one.textContent}`); return; }
    const here = `${at}/${one.id || one.tagName}`;
    lines.push(`${here} ${[...one.attributes].map((each) => `${each.name}=${each.value}`).sort().join(' ')}`);
    [...one.childNodes].forEach((each, index) => { walk(each, `${here}:${index}`); });
  };
  walk(root, '');
  return lines;
}

const TYPED = ['dws-zoom-range', 'dws-mt-size', 'dws-mt-stroke', 'dws-mt-part'];
const MARKS = ['zoom', 'annoMode', 'eyedropArmed', 'penMode', 'hydrated', 'saveInFlight'];

/** 화면 전체와 도면, 서버로 보낸 것에서 바로 앞과 달라진 줄만 돌려주는 눈. 걸음이 많아도 어긋난 자리가 바로 보인다. */
export function watcher(hands: Hands): () => string[] {
  let before = new Set<string>(), sent = 0;
  return () => {
    const canvas = document.getElementById('dws-canvas')!;
    const typed = TYPED.map((id) => `${id} ${(document.getElementById(id) as HTMLInputElement | null)?.value}`);
    const now = [
      ...linesOf(document.body), ...typed, everything(hands), `화면 자리 ${canvas.scrollLeft} ${canvas.scrollTop}`,
      `초점 ${document.activeElement?.id || document.activeElement?.className}`, `고른 글 ${String(window.getSelection() ?? '')}`,
      ...MARKS.map((name) => `${name} ${exact(hands.get(name))}`),
    ];
    const changed = now.filter((line) => !before.has(line)), gone = [...before].filter((line) => !now.includes(line)).length;
    before = new Set(now);
    const requests = hands.page.server.requests.slice(sent).map((one) => exact(['보냄', one]));
    sent += requests.length;
    return [...changed, `사라진 줄 ${gone}`, ...requests];
  };
}

/** 다 켜진 두 화면에 같은 일을 시킨다. 저장은 늘 되고, 묻는 창에는 그러자고 답한다. */
export function sameWork(options: Options, act: Act, prepare: () => void | Promise<void> = () => undefined): Promise<unknown[]> {
  return sameInBoth(options, async (hands) => {
    window.getSelection()?.removeAllRanges();   // 앞서 띄운 화면에서 고른 글이 남아 있을 수 있다
    const diary: string[] = [];
    watch(hands.page, diary, []);
    vi.stubGlobal('prompt', (words: string, given: string) => { diary.push(exact(['묻는 창', words, given])); return '새 이름'; });
    hands.page.server.on(PUT, SAVED());
    hands.page.server.on(PNG, () => json({ success: true, data: { ok: true } }));
    hands.page.server.on(`POST ${PRESETS_API}`, () => json({ success: true, data: { presets: [], version: 1 } }));
    const seen = await act(hands);
    return [...seen, diary];
  }, prepare);
}

/** 도면을 처음 모습으로 되돌리고 `ids` 를 고른다. 되돌리기와 다시 하기가 하나씩 쌓여 있다. */
export function reset(hands: Hands, ids: string[]): void {
  if (hands.get('eyedropArmed')) hands.call('cancelEyedrop');
  hands.call('setAnnoMode', 'select');
  if (hands.state.sheets[0]) hands.state.sheets[0].objects = SHEETS()[0]!.objects as never;
  hands.get<unknown[]>('undoStack').length = 0;
  hands.get<unknown[]>('redoStack').length = 0;
  if (hands.state.sheets[0]) { hands.call('recordUndo'); hands.call('recordUndo'); hands.call('undo'); }
  hands.set('selectedIds', ids.slice());
  if (ids.length) hands.call('applySelection'); else hands.call('deselect');
  hands.call('setZoom', 0.7);
  vi.advanceTimersByTime(1000);   // 잇달아 누른 것으로 치지 않게
}

/** 그 칸에 커서를 둔다. happy-dom 은 `plaintext-only` 를 글 적는 칸으로 알지 못하고 초점도 주지 않는다. */
export function typeIn(cell: HTMLElement): void {
  if (cell.hasAttribute('contenteditable')) {
    Object.defineProperty(cell, 'isContentEditable', { configurable: true, value: true });
    cell.tabIndex = -1;
  }
  cell.focus();
  if (document.activeElement !== cell) throw new Error('칸에 커서를 두지 못했습니다.');
}
