/** 이름과 글에 태그가 들어 있어도 화면은 글자로만 보인다 — 승인 대기의 카드 · 되돌리기 줄 · 합치기 카드 · 다시 확인 줄. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { startRecheck } from '../../../frontend/knowledge/inbox/recheck';
import { card, close, open, q, text } from './inbox-main-screen';
import { draw, serve } from './inbox-views-page';

afterEach(close);

const BOLD = '<b>굵게</b>';
const CARD = '[data-ds-inbox-cards] [data-card-id="c1"]';

/** 태그가 살아난 자리가 없고, 그 자리에 태그가 글자 그대로 보인다. */
function expectText(sel: string, times: number): void {
  expect(document.querySelector('b')).toBeNull();
  expect(text(sel).split(BOLD).length - 1).toBe(times);
}

describe('태그가 든 이름', () => {
  it('카드의 제목 · 바뀐 글과 거절 뒤 되돌리는 줄', async () => {
    const tagged = card(1, 'content', { title: BOLD }, { fields: [{ field: 'text', before: '옛 ' + BOLD, after: '새 ' + BOLD }] });
    const screen = await open({ cards: [tagged], search: '?tab=inbox&bin=content' });
    expect(text(CARD)).toContain('옛 ' + BOLD);
    expect(text(CARD)).toContain('새 ' + BOLD);
    expectText(CARD, 3);

    await screen.click(CARD + ' [data-ds-act="reject"]');
    await screen.click(CARD + ' [data-reject-code]');
    q<HTMLTextAreaElement>(CARD + ' [data-ds-reject-note]').value = '합성 까닭 한 줄';
    await screen.fire(CARD + ' [data-ds-reject-note]', 'input');
    await screen.click(CARD + ' [data-ds-act="reject-send"]');
    expect(text('[data-ds-inbox-undo-text]')).toBe(`방금 처리한 항목 '${BOLD}'`);
    expectText('[data-ds-inbox-undo-text]', 1);
  });

  it('합치기 카드의 남길 글 · 사용 중지할 지식 · 연결', async () => {
    const merge = { keep_text: '남길 ' + BOLD, retire: [{ title: '그만 쓸 ' + BOLD, text: '글 ' + BOLD }], moves: ['옮길 ' + BOLD],
      drops: ['해제할 ' + BOLD], stays: ['그대로 ' + BOLD], overflow: 0 };
    await open({ cards: [card(1, 'content', {}, { merge })], search: '?tab=inbox&bin=content' });
    expectText(CARD + ' [data-ds-merge]', 6);
  });

  it('다시 확인할 연결의 이름과 글', async () => {
    const link = { kind: 'applies_to', from: 'common/test-rule', to: 'common/test-door', version: 1, reason: 'from_text',
      from_name: '규칙 ' + BOLD, to_name: '문 ' + BOLD, kind_label: '적용', line: '줄 ' + BOLD, then: '옛 ' + BOLD, now: '새 ' + BOLD,
      close_only: false, open: false };
    const counts = { overdue: 0, soon: 0, total: 0, line: '', links: { total: 1, today: 1, decided: 0, cap: 10 } };
    serve({ 'GET /api/brain/recheck': [{ data: { items: [], links: [link], counts } }] });
    vi.spyOn(window.performance, 'now').mockReturnValue(100);
    startRecheck(draw('recheck'));
    await vi.waitFor(() => expect(document.querySelector('[data-recheck-link]')).not.toBeNull());
    for (const words of [link.from_name, link.to_name, link.line, link.then, link.now]) expect(text('[data-recheck-link]')).toContain(words);
    expectText('[data-recheck-link]', 5);
  });
});
