/** 까닭 창 열기. 창 스크립트와 창의 틀을 진짜로 싣고 본다. */

import '../../../../static/js/foms/foms-reason-sheet.js';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import sheetHtml from '../../../../templates/partials/shared/foms_reason_sheet.html?raw';
import { askReason } from '../../../../frontend/shell/bridges/reason-sheet';
import { need, press } from '../../support/screen';

const SHEET = '[data-foms-reason-sheet]';
const OPTIONS = {
  title: '시공 불가',
  actionLabel: '알리기',
  reasons: [{ code: 'absent', label: '부재중' }, { code: 'broken', label: '파손' }],
};

beforeEach(() => { document.body.innerHTML = sheetHtml.replace(/\{#[\s\S]*?#\}/g, ''); });
afterEach(() => {
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
});

it('창을 열고, 확인하면 고른 까닭과 적은 글을 넘긴다', () => {
  const onSubmit = vi.fn();

  expect(askReason({ ...OPTIONS, onSubmit })).toBe(true);
  expect(need(document, SHEET).hidden).toBe(false);
  expect(need(document, SHEET).textContent).toContain('시공 불가');

  need<HTMLTextAreaElement>(document, `${SHEET} textarea`).value = '문 앞에서 돌아왔습니다';
  press(document, `${SHEET} [data-foms-reason-submit]`);

  expect(onSubmit.mock.calls).toEqual([['absent', '문 앞에서 돌아왔습니다']]);
});

it('창의 틀이 없는 화면이면 false 를 돌려준다', () => {
  document.body.innerHTML = '';

  expect(askReason({ ...OPTIONS, onSubmit: vi.fn() })).toBe(false);
});

it('창 스크립트가 아직 없으면 false 를 돌려주고 창은 닫힌 채로 둔다', () => {
  vi.stubGlobal('FomsReasonSheet', undefined);

  expect(askReason({ ...OPTIONS, onSubmit: vi.fn() })).toBe(false);
  expect(need(document, SHEET).hidden).toBe(true);
});
