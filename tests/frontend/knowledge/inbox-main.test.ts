/** 승인 대기 화면 — 첫 화면 · 묶음 · 표 · 폰 · 주소 · 카드 단추를 새 입구로 켜서 본다. */
import { afterEach, describe, expect, it } from 'vitest';
import { closeAside, openAside } from '../../../frontend/knowledge/inbox/events';
import { INBOX as erpInbox } from './inbox-erp-screen';
import { BULK, card, close, ids, nameCard, open, q, qa, shown, text, type Data, type Screen } from './inbox-main-screen';

afterEach(close);

const many = (bins: Record<string, number>): Data[] => {
  let n = 0;
  return Object.entries(bins).flatMap(([bin, count]) => Array.from({ length: count }, () => card((n += 1), bin)));
};
const url = (): string => window.location.pathname + window.location.search;
const nav = (key: string): HTMLElement => q(`[data-ds-inbox-bin-nav="${key}"]`);
const stats = (keys: string[]): string[] => keys.map((key) => text(`[data-ds-inbox-stat="${key}"]`));
const columns = (within: Element): string[] => qa('[data-ds-side] thead th', within).map((th) => text(th));
const at = (bin: string) => '?tab=inbox&bin=' + bin;

describe('첫 화면', () => {
  it('묶음 줄 · 길잡이 수 · 숫자 띠 · 모두 승인 단추를 그린다', async () => {
    await open({ cards: [...many({ content: 2, decide: 1 }), nameCard(9)] });
    expect(qa('[data-ds-inbox-bins] [data-bin]').map((n) => n.getAttribute('data-bin'))).toEqual(['names', 'content', 'decide']);
    const rows = qa('[data-ds-inbox-bins] li').map((n) => text(n));
    expect(rows[1]).toBe('② 새 지식과 수정된 지식2새로 등록되거나 수정되는 지식입니다. 내용이 맞는지 확인해 주세요.배운 점: 지식 1예상 1분열기');
    expect(rows[rows.length - 1]).toBe('④ 같은 내용이 적힌 곳 연결, ⑤ 견적 계산기 제품과 옵션, ⑥ 지식 연결에는 지금 처리할 항목이 없습니다.');
    expect(['names', 'content', 'decide', 'mark', 'later'].map((key) => [text(`[data-ds-inbox-bin-count="${key}"]`),
      nav(key).classList.contains('fb-nav-item--muted')])).toEqual([['1', false], ['2', false], ['1', false], ['0', true], ['0', true]]);
    expect(nav('names').classList.contains('is-selected')).toBe(false);
    expect(q('[data-ds-nav="inbox"]').classList.contains('is-selected')).toBe(true);
    expect(shown('[data-ds-inbox-open]')).toBe(false);
    expect(stats(['today', 'minutes', 'knowledge'])).toEqual(['4', '3', '4']);
    expect(shown('[data-ds-inbox-stat="actions"]')).toBe(false);
    expect(shown('[data-ds-inbox-bulk]')).toBe(true);
    expect(text('[data-ds-inbox-bulk]')).toBe('간단한 제안 2건 모두 승인');
    expect(url()).toBe('/brain?tab=inbox');
  });

  it('할 것이 없으면 한 줄만 보이고 표와 단추는 없다', async () => {
    await open({ cards: [] });
    expect(qa('[data-ds-inbox-bins] li').map((n) => text(n))).toEqual(['승인할 지식 수정 제안이 없습니다.']);
    expect(qa('table')).toHaveLength(0);
    expect(shown('[data-ds-inbox-bulk]')).toBe(false);
    expect(text('[data-ds-inbox-stat="minutes"]')).toBe('0');
    expect(shown('[data-ds-inbox-ai]')).toBe(false);
  });

  it('할 일 수 · 옆 창 · 준비 신호', async () => {
    const data = { ...erpInbox, counts: { ...erpInbox.counts, total: 7 } };
    const screen = await open({ cards: many({ content: 4, decide: 1, rules: 2 }), erp: true,
      replies: { 'GET /api/erp-actions/inbox': { success: true, data } } });
    expect(screen.ready).toEqual([{ view: 'inbox' }]);
    expect(q('[data-ds-inbox]').getAttribute('data-ds-inbox-ready')).toBe('1');
    expect(stats(['today', 'minutes', 'actions', 'knowledge'])).toEqual(['14', '6', '7', '7']);
    expect(shown('[data-ds-inbox-stat="actions"]')).toBe(true);
    const note = document.createElement('p');
    const aside = openAside(note)!;
    expect((aside as HTMLElement).hidden).toBe(false);
    expect(aside.contains(note)).toBe(true);
    closeAside();
    expect((aside as HTMLElement).hidden).toBe(true);
    expect(aside.contains(note)).toBe(false);
  });
});

describe('① 표', () => {
  it('줄은 꺼진 채로 시작하고 확인 창에서 확인해야 승인한다', async () => {
    const screen = await open({ cards: [nameCard(1), nameCard(2), nameCard(3, false)], search: at('names') });
    const boxes = () => qa('[data-ds-row-check]') as HTMLInputElement[];
    expect(boxes().map((b) => b.checked)).toEqual([false, false, false]);
    expect(boxes().map((b) => b.disabled)).toEqual([false, false, true]);
    expect(text('[data-ds-table-apply]')).toBe('체크한 항목 승인');
    expect(shown('[data-ds-inbox-bulk]')).toBe(false);
    await screen.click('[data-ds-table-apply]');
    expect(text('[data-ds-table-status]')).toBe('체크한 항목이 없습니다.');
    expect(screen.confirms).toHaveLength(0);
    boxes()[0]!.checked = true;
    await screen.click('[data-ds-table-apply]');
    expect(screen.confirms).toEqual(['체크한 1건을 승인할까요? 승인하면 바로 반영되고, 이전 내용은 변경 이력에 남습니다.']);
    expect(screen.posts()).toEqual([]);
    boxes()[0]!.checked = true;
    boxes()[1]!.checked = true;
    q<HTMLInputElement>('[data-ds-row-name="20"]').value = '고친 한글 이름';
    screen.answers.push(true);
    await screen.click('[data-ds-table-apply]');
    expect(screen.posts()).toHaveLength(2);
    expect(screen.posts()[0]).toEqual({ url: BULK, body: { ids: [10] } });
    expect(screen.posts()[1]!.url).toBe('/api/brain/proposals/20/apply');
    expect(screen.posts()[1]!.body.edits).toEqual({ 'payload.pref_label': '고친 한글 이름' });
  });
});

describe('폰', () => {
  it('한 칸 카드만 폰에서 승인하고 나머지는 PC 칸에 접는다', async () => {
    const cards = [card(1, 'content'), card(2, 'content', {}, { phone_ok: false }),
      card(3, 'content', {}, { base: { changed: true, current: 2 } }), card(4, 'decide', {}, { phone_ok: false })];
    const screen = await open({ cards, phone: true });
    const first = q('[data-ds-phone-list] [data-card-id="c1"]');
    const more = q('[data-ds-phone-more-box]', first);
    expect(shown(more)).toBe(false);
    await screen.click(q('[data-ds-phone-toggle]', first));
    expect(shown(more)).toBe(true);
    expect(qa('[data-reject-code]', first).length).toBeGreaterThan(0);
    expect(text(more)).toContain('이유: 까닭');
    expect(shown('[data-ds-phone-pc-list]')).toBe(false);
    await screen.click('[data-ds-phone-pc-toggle]');
    expect(ids('[data-ds-phone-list]')).toEqual(['c1', 'c4']);
    expect(text('[data-ds-phone-count]')).toBe('2');
    expect(ids('[data-ds-phone-pc-list]')).toEqual(['c2', 'c3']);
    expect(text('[data-ds-phone-pc-title]')).toBe('PC에서 처리할 항목 2');
    expect(shown('[data-ds-phone-pc-list]')).toBe(true);
    expect(qa('[data-ds-phone-pc-list] [data-ds-act="apply"]')).toHaveLength(0);
    await screen.click(q('[data-ds-act="apply"]', first));
    expect(screen.posts()).toEqual([{ url: '/api/brain/proposals/10/apply', body: { base_version: 1 } }]);
  });

  it('세 장을 먼저 보이고 더 보기로 나머지를 연다', async () => {
    const screen = await open({ cards: many({ content: 5 }), phone: true });
    const count = () => qa('[data-ds-phone-list] [data-card-id]').filter((n) => shown(n)).length;
    expect(count()).toBe(3);
    expect(text('[data-ds-phone-more]')).toBe('2건 더 보기');
    await screen.click('[data-ds-phone-more]');
    expect(count()).toBe(5);
    expect(shown('[data-ds-phone-more]')).toBe(false);
  });
});

const title = (): string => text('[data-ds-inbox-title]');

describe('주소의 묶음', () => {
  const cards = [card(1, 'content'), card(2, 'names')];

  it('주소로 열고 · 돌아가고 · 열기 단추와 길잡이로 바꾼다', async () => {
    const screen = await open({ cards, search: at('content') });
    expect([title(), shown('[data-ds-inbox-bins]'), shown('[data-ds-inbox-back]'), shown('[data-ds-inbox-erp]'),
      ids('[data-ds-inbox-cards]'), url()]).toEqual(['② 새 지식과 수정된 지식', false, true, false, ['c1'], '/brain' + at('content')]);
    await screen.click('[data-ds-inbox-back]');
    expect([title(), shown('[data-ds-inbox-bins]'), shown('[data-ds-inbox-erp]'), url()])
      .toEqual(['지식 수정', true, true, '/brain?tab=inbox']);
    await screen.click('[data-ds-bin-open="content"]');
    expect(url()).toBe('/brain' + at('content'));
    await screen.click(nav('names'));
    expect([url(), nav('names').getAttribute('aria-current'), title(), ids('[data-ds-inbox-cards]')])
      .toEqual(['/brain' + at('names'), 'page', '① 다른 이름 등록', []]);
    await screen.click('[data-ds-nav="inbox"]');
    expect([url(), shown('[data-ds-inbox-bins]')]).toEqual(['/brain?tab=inbox', true]);
  });

  it.each(['zzz', 'mark', 'later'])('없거나 빈 묶음(%s)이면 목록을 보인다', async (bin) => {
    await open({ cards, search: at(bin) });
    expect([title(), url()]).toEqual(['지식 수정', '/brain?tab=inbox']);
  });
});

const pick = (id: string, act: string): string => `[data-card-id="${id}"] [data-ds-act="${act}"]`;

async function content(second: Data, later: string[] = []): Promise<Screen> {
  return open({ cards: [card(1, 'content'), second], search: at('content'), later });
}

describe('카드 단추', () => {
  it('수정 칸을 열고 닫기만 하면 아무것도 보내지 않는다', async () => {
    const screen = await content(card(2, 'content'));
    const one = q('[data-ds-inbox-cards] [data-card-id="c1"]');
    const edit = q('[data-ds-act="edit"]', one);
    const look = () => [qa('[data-ds-edit]', one).length > 0 && qa('[data-ds-edit]', one).every((i) => shown(i)), columns(one),
      text(q('[data-ds-act="apply"]', one)), text(edit), edit.getAttribute('aria-expanded')];
    const cols = ['항목', '지금 글', '바뀔 글'];
    expect(look()).toEqual([false, cols, '승인', '수정 후 승인', null]);
    await screen.click(edit);
    expect(look()).toEqual([true, cols, '승인', '수정 닫기', 'true']);
    await screen.click(edit);
    expect(look()).toEqual([false, cols, '승인', '수정 후 승인', 'false']);
    await screen.click(pick('c1', 'reject'));
    const chips = qa('[data-reject-code]', one).map((b) => b.getAttribute('data-reject-code'));
    expect(chips.length).toBeGreaterThan(0);
    for (const code of ['knowledge_right', 'outside_right', 'both_right']) expect(chips).not.toContain(code);
    expect(screen.posts()).toEqual([]);
  });

  it('확인 칸이 있는 카드는 체크해야 승인한다', async () => {
    const screen = await content(card(2, 'content', {}, { confirm: { field: 'name', value: '새 이름' } }));
    const apply = () => q<HTMLButtonElement>(pick('c2', 'apply'));
    await screen.click(apply());
    expect(screen.posts()).toEqual([]);
    expect(apply().disabled).toBe(true);
    q<HTMLInputElement>('[data-card-id="c2"] [data-ds-confirm]').checked = true;
    await screen.fire('[data-card-id="c2"] [data-ds-confirm]', 'change');
    expect(apply().disabled).toBe(false);
    await screen.click(apply());
    expect(screen.posts()).toEqual([{ url: '/api/brain/proposals/20/apply',
      body: { base_version: 1, confirm: { field: 'name', value: '새 이름' } } }]);
  });

  it('나중에를 누르면 보류 칸에 접고 길잡이에서 다시 연다', async () => {
    const screen = await content(card(2, 'content'));
    await screen.click(pick('c1', 'later'));
    expect([ids('[data-ds-inbox-cards]'), ids('[data-ds-inbox-later]'), text('[data-ds-inbox-later-title]'),
      text('[data-ds-inbox-bin-count="later"]')]).toEqual([['c2'], ['c1'], '보류한 항목 1건', '1']);
    await screen.click(nav('later'));
    expect([title(), ids('[data-ds-inbox-cards]'), url()]).toEqual(['보류한 항목', ['c1'], '/brain' + at('later')]);
  });

  it('보류한 것은 창을 닫기 전까지 기억한다', async () => {
    const screen = await content(card(2, 'content'));
    await screen.click(pick('c1', 'later'));
    expect(window.sessionStorage.getItem('foms-ds-inbox-later:7')).toBe('["c1"]');
    await content(card(2, 'content'), ['c2']);
    expect([ids('[data-ds-inbox-cards]'), ids('[data-ds-inbox-later]')]).toEqual([['c1'], ['c2']]);
  });

  it('바뀔 글을 그 자리에서 고치면 고친 값으로 승인하고, 새 지식은 한 칸만 보인다', async () => {
    const screen = await content(card(2, 'content', {}, { fields: [{ field: 'name', before: null, after: '새 지식 이름' }] }));
    const apply = q(pick('c1', 'apply'));
    await screen.click(pick('c1', 'edit'));
    const input = q<HTMLInputElement>('[data-card-id="c1"] [data-ds-edit="name"]');
    expect(text(apply)).toBe('승인');
    input.value = '고친 이름';
    await screen.fire(input, 'input');
    expect(text(apply)).toBe('고친 값으로 승인');
    await screen.click(apply);
    expect(screen.posts().pop()!.body.edits).toEqual({ name: '고친 이름' });
    expect(columns(q('[data-card-id="c2"]'))).toEqual(['항목', '새로 생김']);
  });
});
