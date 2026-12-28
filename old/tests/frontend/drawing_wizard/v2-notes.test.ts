/** 특이 사항 · 강조 문구 카드가 옛 스크립트와 같은 것을 저장하고 그리는지 본다. */

import { expect, test } from 'vitest';
import type { Sheet, SheetForm } from '../../../frontend/drawing_wizard/core/types';
import type { Mode } from '../../../frontend/drawing_wizard/v2/types';
import { exact } from './mixed-values';
import { fakeApi, sameV2, SETTINGS, sheetWith, textOf, type Kit } from './v2-kit';

const KEY = 'foms.dws.v2.stamps';
const sheetOf = (form: Partial<SheetForm> = {}): Sheet => sheetWith([textOf('n-1', '좌벽 맞춤'), textOf('nc-2', '현장 확인할 것'), textOf('n-3', '굵은 글', { runs: [{ t: '굵은 글', c: '#d2232a', b: true }] }), textOf('t', '그냥 글')], form);

/** 카드를 그리고 만지는 도구. */
function open({ notes, plan }: Kit, sheet: Sheet, { mode = 'auto' as Mode, canSave = true } = {}) {
  const fake = fakeApi(sheet), seen: string[] = [];
  Object.assign(fake.now, { mode, canSave });
  const draw = (): void => {
    document.body.replaceChildren(notes.card({ sheet, plan: plan.build(sheet, { items: () => [], baseline: () => ({}), productText: '', settings: SETTINGS }) } as unknown as Parameters<typeof notes.card>[0], fake.api));
    seen.push(document.body.innerHTML, exact(sheet), exact(fake.log), String(window.localStorage.getItem(KEY)));
  };
  const all = <T extends HTMLElement>(what: string): T[] => Array.from(document.querySelectorAll<T>(what));
  const write = (what: string, text: string, how: 'change' | 'Enter'): void => {
    const input = document.querySelector<HTMLInputElement>(what)!;
    input.value = text;
    input.dispatchEvent(how === 'change' ? new Event('change') : new KeyboardEvent('keydown', { key: how }));
    draw();
  };
  draw();
  return { ...fake, seen, draw, all, write, press: (what: string, n = 0): void => { all(what)[n]!.click(); draw(); } };
}
const play = <T>(scene: (page: ReturnType<typeof open>, sheet: Sheet, kit: Kit) => T, form?: Partial<SheetForm>, how?: Parameters<typeof open>[2], stored?: string) => sameV2((kit) => {
  window.localStorage.clear();
  if (stored !== undefined) window.localStorage.setItem(KEY, stored);
  const sheet = sheetOf(form), page = open(kit, sheet, how);
  return { answer: scene(page, sheet, kit), seen: page.seen, log: page.log, undos: page.undos };
});
const texts = (sheet: Sheet): string[] => sheet.objects.map((o) => `${o.id.replace(/\d+$/, '')}${'text' in o ? o.text : ''}`);

test('특이 사항을 더하고 고치고 바꾸고 지운다', async () => {
  for (const [form, how] of [[{ v2_layout: 'band' }, {}], [{}, {}], [{ v2_layout: 'band' }, { mode: 'free' as Mode }]] as const) {
    const { answer, log } = await play(({ write, press, all }, sheet) => {
      write('.dws-v2-note-add input', '  새   메모 둘 ', 'Enter');
      write('.dws-v2-note-add input', '   ', 'Enter');
      write('.dws-v2-note-input', '고친 메모', 'change');
      write('.dws-v2-note-input', '고친  메모', 'change');
      write('.dws-v2-note-input', '길게'.repeat(60), 'change');
      const bold = all<HTMLInputElement>('.dws-v2-note-input')[2]!;
      bold.value = '바꾼 글';
      bold.dispatchEvent(new Event('change'));
      write('.dws-v2-note-input', '', 'change');
      press('.dws-v2-note-kind');
      press('.dws-v2-note-kind');
      press('.dws-v2-note-del');
      write('.dws-v2-note-add input', '단추로', 'change');
      all<HTMLInputElement>('.dws-v2-note-add input')[0]!.value = '단추로';
      press('.dws-v2-note-add button');
      return texts(sheet);
    }, form, how);
    expect(answer).toContain('n-새 메모 둘');
    expect(answer).toContain('n-굵은 글');
    expect(log.some((one) => (one as string[])[0] === '배치')).toBe('v2_layout' in form && !('mode' in how));
  }
});

test('강조 문구를 넣고 바꾸고 뺀다. 직접 쓴 것은 단추로 남는다', async () => {
  const { answer } = await play(({ write, press }, sheet) => {
    press('.dws-v2-stamp-quick', 1);
    press('.dws-v2-stamp-quick', 1);
    write('.dws-v2-stamp-input', ' 상판   별도 ', 'Enter');
    write('.dws-v2-stamp-input', '상판 별도', 'Enter');
    write('.dws-v2-stamp-input', '비규격', 'Enter');
    write('.dws-v2-stamp-input', ' ', 'Enter');
    const kept = window.localStorage.getItem(KEY), now = texts(sheet).slice(-1)[0];
    press('.dws-v2-stamp-mine .dws-v2-stamp-quick');
    press('.dws-v2-stamp-forget');
    press('.dws-v2-stamp-row > .dws-v2-stamp-quick', 3);
    return [kept, now, window.localStorage.getItem(KEY), texts(sheet).some((one) => one.startsWith('st-'))];
  });
  expect(answer).toEqual(['["상판 별도"]', 'st-비규격', '[]', false]);
});

test('남긴 문구는 여덟 개까지이고, 망가진 값은 없는 것으로 본다', async () => {
  for (const stored of ['[', '{"a":1}', 'null', '["가",null," 가 ","나",3]', JSON.stringify(Array.from({ length: 12 }, (_, n) => `문구 ${n}`))]) {
    const { answer } = await play((_, __, { notes }) => {
      const before = notes.mine();
      ['새 문구', '새 문구', '원도어', '', '길게'.repeat(20)].forEach(notes.remember);
      notes.forget('문구 0');
      return [before, notes.mine()];
    }, {}, {}, stored);
    expect(answer[1]!.length).toBeLessThanOrEqual(8);
    expect(answer[1]).toContain('새 문구');
  }
});

test('고칠 수 없으면 단추가 없고, 불러도 고치지 않는다', async () => {
  const { answer, log } = await play(({ api, all, now }, sheet, { notes }) => {
    notes.add(api, '메모', 'site');
    notes.setStamp(api, '비규격');
    const locked = [all('button').length, texts(sheet).length];
    now.canSave = true;
    notes.setStamp(api, '');
    notes.add(api, '현장 몫', 'site');
    now.sheet = null;
    notes.add(api, '메모', 'make');
    notes.setStamp(api, '비규격');
    return [locked, texts(sheet).slice(-1)];
  }, {}, { canSave: false });
  expect(answer).toEqual([[0, 4], ['nc-현장 몫']]);
  expect(log.filter((one) => (one as string[])[0] === '되돌리기 남김')).toHaveLength(1);
});
