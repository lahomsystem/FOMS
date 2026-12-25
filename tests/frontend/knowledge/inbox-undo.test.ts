/** 승인 대기 — 방금 처리한 항목을 되돌리는 줄. 새 입구로 화면을 켜서 누르고 보낸 값을 본다. */
import { afterEach, describe, expect, it } from 'vitest';
import { card, close, open, q, shown, text, type Screen } from './inbox-main-screen';

afterEach(close);

const ROW = '[data-ds-inbox-undo]';
const CARD = '[data-ds-inbox-cards] [data-card-id="c1"] ';
const REOPEN = '/api/brain/proposals/10/reopen';

/** 되돌리기를 누르고, 그 뒤에 보낸 것만 준다. */
async function undo(screen: Screen) {
  const before = screen.posts().length;
  await screen.click('[data-ds-inbox-undo-do]');
  return screen.posts().slice(before);
}

function type(sel: string, words: string): void {
  q<HTMLTextAreaElement>(sel).value = words;
}

describe('되돌리는 줄', () => {
  it('거절하면 한 줄이 나오고, 누르면 그 제안을 다시 연다', async () => {
    const screen = await open({ cards: [card(1, 'content')], search: '?tab=inbox&bin=content' });
    expect(shown(ROW)).toBe(false);
    await screen.click(CARD + '[data-ds-act="reject"]');
    await screen.click(CARD + '[data-reject-code]');
    type(CARD + '[data-ds-reject-note]', '합성 까닭 한 줄');
    await screen.fire(CARD + '[data-ds-reject-note]', 'input');
    await screen.click(CARD + '[data-ds-act="reject-send"]');
    expect(shown(ROW)).toBe(true);
    expect(text('[data-ds-inbox-undo-text]')).toBe("방금 처리한 항목 '지식 1'");

    expect(await undo(screen)).toEqual([{ url: REOPEN, body: {} }]);
    expect(shown(ROW)).toBe(false);
    expect(text('[data-ds-inbox-status]')).toBe('했어요.');
  });

  it('물음에 답하면서 고친 글이 있으면 그 고침까지 되돌린다', async () => {
    const answered = (edit: number | null) => ({ success: true, data: { saved: true, change_id: 10, edit } });
    const address = 'POST /api/brain/proposals/10/answer';
    const replies: Record<string, object> = { [address]: answered(777) };
    const asked = card(1, 'decide', {}, { about: [{ key: 'common/door', title: '여닫이 문짝', text: '옛 글', version: 3 }] });
    const screen = await open({ cards: [asked], search: '?tab=inbox&bin=decide', replies });

    await screen.click(CARD + '[data-ds-answer="outside"]');
    type(CARD + '[data-ds-answer-text="outside"]', '새 글');
    await screen.click(CARD + '[data-ds-answer="outside-save"]');
    expect(shown(ROW)).toBe(true);
    expect(text('[data-ds-inbox-undo-text]')).toBe("방금 처리한 항목 '지식 1'");
    expect(text('[data-ds-inbox-status]')).toBe('다른 곳의 내용이 맞는 것으로 결정했습니다.');
    expect(await undo(screen)).toEqual([{ url: REOPEN, body: { undo_edit: 777 } }]);

    replies[address] = answered(null);
    await screen.click(CARD + '[data-ds-answer="knowledge"]');
    expect(text('[data-ds-inbox-status]')).toBe('회사 지식이 맞는 것으로 결정했습니다.');
    expect(shown(ROW)).toBe(true);
    expect(await undo(screen)).toEqual([{ url: REOPEN, body: {} }]);
    expect(shown(ROW)).toBe(false);
  });
});
