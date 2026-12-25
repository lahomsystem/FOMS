/** 승인 대기 화면 — 질문 카드와 연결 카드를 새 입구로 켜서 누르고 보낸 값을 본다. */
import { afterEach, describe, expect, it } from 'vitest';
import { card, close, ids, linkCard, open, q, qa, shown, text, type Data, type Screen } from './inbox-main-screen';

afterEach(close);

const REASONS = ['둘은 서로 관계가 없습니다', '지금 회사 규칙과 맞지 않습니다', '내용이 틀렸습니다'];
const CHAIN_B = { key: 'lahom/w', label: '합성 여닫이장', question: '그러면 「합성 여닫이장」과는 맞습니까?' };
const CHAIN_C = { key: 'lahom/d', label: '합성 슬라이딩 도어', question: '그러면 「합성 슬라이딩 도어」와는 맞습니까?' };
const WIDE = [{ key: 'lahom/w', label: '합성 여닫이장', type: 'product_line' }];
const APPLY = { act: 'apply', pick: null, label: '예' };

const asking = (extra: Data = {}): Data => ({ question: '합성 높이 추가비는 합성 슬라이딩장에 붙습니까?',
  yes: { act: 'pick', pick: 'this', label: '예' }, no: { act: 'reject', pick: null, reasons: REASONS }, unsure: true, chain: [],
  edit: null, ...extra });
const textCard = (n: number, ask: Data, main: Data = {}) =>
  card(n, 'content', { ask }, { fields: [{ field: 'text', before: '옛 글', after: '새 글' }], ...main });
const link = (n: number, ask: Data, main: Data = {}, bin = 'rules') => ({ ...linkCard(n, {}, main), ask, bin });

const at = (bin: string) => '?tab=inbox&bin=' + bin;
const inCard = (id: string, sel: string): HTMLElement => q(`[data-card-id="${id}"] ${sel}`);
const buttons = (id: string): HTMLElement[] => qa(`[data-card-id="${id}"] [data-ds-ask-row] button`);
const row = (id: string): string[] => buttons(id).map((b) => text(b));
const question = (id: string): string => text(inCard(id, '[data-ds-ask-q]'));
const press = (screen: Screen, id: string, label: string) => screen.click(buttons(id).find((b) => text(b) === label)!);
const PROPOSALS = '/api/brain/proposals/';

describe('예 · 아니요 · 모르겠음', () => {
  it('예는 승인이나 고르기로 나간다', async () => {
    const cards = [textCard(1, asking({ question: '이 글을 지식으로 저장할까요?', yes: APPLY })), link(2, asking(), {}, 'content')];
    const screen = await open({ cards, search: at('content') });
    expect([question('c1'), row('c1'), row('c2')])
      .toEqual(['이 글을 지식으로 저장할까요?', ['예', '아니요', '모르겠음'], ['예', '아니요', '모르겠음']]);
    await press(screen, 'c1', '예');
    await press(screen, 'c2', '예');
    expect(screen.posts()[0]).toEqual({ url: PROPOSALS + '10/apply', body: { base_version: 1 } });
    expect(screen.posts()[1]!.url).toBe(PROPOSALS + '20/pick');
    expect(screen.posts()[1]!.body.pick).toBe('this');
  });

  it('아니요는 까닭 문장을 보이고 한 번 누르면 거절한다', async () => {
    const screen = await open({ cards: [textCard(1, asking({ yes: APPLY }))], search: at('content') });
    const box = inCard('c1', '[data-ds-reject-box]');
    expect(shown(box)).toBe(false);
    await press(screen, 'c1', '아니요');
    expect(shown(box)).toBe(true);
    expect(qa('[data-ds-act="ask-reason"]', box).map((n) => text(n))).toEqual(REASONS);
    expect(box.querySelector('[data-ds-reject-note]')).toBeTruthy();
    expect(screen.posts()).toEqual([]);
    await screen.click(qa('[data-ds-act="ask-reason"]', box)[1]!);
    expect(screen.posts()).toEqual([{ url: PROPOSALS + '10/reject', body: { code: 'other', note: REASONS[1] } }]);
  });

  it('직접 쓴 한 줄로 거절하고, 다시 보기 카드의 아니요는 빼기다', async () => {
    const recheck = link(2, asking({ yes: { act: 'pick', pick: 'keep', label: '예' } }),
      { action: 'link_recheck', op: 'link_remove', ai: false }, 'content');
    const screen = await open({ cards: [textCard(1, asking({ yes: APPLY })), recheck], search: at('content') });
    await press(screen, 'c1', '아니요');
    const note = inCard('c1', '[data-ds-reject-note]') as HTMLInputElement;
    const send = inCard('c1', '[data-ds-act="reject-send"]') as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    note.value = '손님이 따로 물은 적이 없어요';
    await screen.fire(note, 'input');
    expect(send.disabled).toBe(false);
    await screen.click(send);
    await press(screen, 'c2', '아니요');
    await screen.click(inCard('c2', '[data-ds-act="ask-reason"]'));
    expect(screen.posts()[0]).toEqual({ url: PROPOSALS + '10/reject', body: { code: 'other', note: '손님이 따로 물은 적이 없어요' } });
    expect(screen.posts()[1]!.url).toBe(PROPOSALS + '20/pick');
    expect([screen.posts()[1]!.body.pick, screen.posts()[1]!.body.note]).toEqual(['drop', REASONS[0]]);
  });

  it('모르겠음은 보낸 뒤 접고, 서버가 모르겠다고 준 카드는 처음부터 접혀 있다', async () => {
    const cards = [link(1, asking()), link(2, asking()), { ...link(3, asking()), unsure: true }];
    const screen = await open({ cards, search: at('rules') });
    expect([ids('[data-ds-inbox-cards]'), ids('[data-ds-inbox-later]')]).toEqual([['c1', 'c2'], ['c3']]);
    await press(screen, 'c1', '모르겠음');
    expect(screen.posts()).toEqual([{ url: PROPOSALS + '10/unsure', body: {} }]);
    expect(ids('[data-ds-inbox-cards]')).toEqual(['c2']);
    expect(ids('[data-ds-inbox-later]').sort()).toEqual(['c1', 'c3']);
    expect(text('[data-ds-inbox-later-title]')).toBe('모르겠다고 한 것 2건');
  });

  it('모르겠음이 실패하면 카드를 두고 글로 알린다', async () => {
    const replies = { [`POST ${PROPOSALS}10/unsure`]: { success: false, error: '지금은 안 돼요' } };
    const screen = await open({ cards: [link(1, asking())], search: at('rules'), replies });
    await press(screen, 'c1', '모르겠음');
    expect([ids('[data-ds-inbox-cards]'), ids('[data-ds-inbox-later]')]).toEqual([['c1'], []]);
    expect(text('[data-card-id="c1"]')).toContain('지금은 안 돼요');
  });
});

describe('되묻기', () => {
  it('고를 곳이 하나면 둘 다를 물은 뒤 한 번만 보낸다', async () => {
    const cards = [1, 2].map((n) => link(n, asking({ chain: [CHAIN_B] }), { choices: WIDE }));
    const screen = await open({ cards, search: at('rules') });
    await press(screen, 'c1', '예');
    expect([question('c1'), row('c1'), screen.posts()])
      .toEqual(['「합성 여닫이장」에도 해당합니까?', ['예', '아니요', '모르겠음'], []]);
    await press(screen, 'c1', '예');
    await press(screen, 'c2', '예');
    await press(screen, 'c2', '아니요');
    expect(screen.posts().map((p) => [p.url, p.body.pick, p.body.to]))
      .toEqual([[PROPOSALS + '10/pick', 'both', 'lahom/w'], [PROPOSALS + '20/pick', 'this', undefined]]);
  });

  it('아니요면 다음 곳을 묻고 예면 그 곳으로 보낸다', async () => {
    const screen = await open({ cards: [link(1, asking({ chain: [CHAIN_B, CHAIN_C] }))], search: at('rules') });
    await press(screen, 'c1', '아니요');
    expect([question('c1'), screen.posts()]).toEqual([CHAIN_B.question, []]);
    await press(screen, 'c1', '아니요');
    expect([question('c1'), screen.posts()]).toEqual([CHAIN_C.question, []]);
    await press(screen, 'c1', '예');
    expect(screen.posts()).toHaveLength(1);
    expect(screen.posts()[0]!.url).toBe(PROPOSALS + '10/pick');
    expect([screen.posts()[0]!.body.pick, screen.posts()[0]!.body.to]).toEqual(['other', 'lahom/d']);
  });

  it('끝까지 아니요면 거절 칸만 열리고 문장을 눌러야 보낸다', async () => {
    const screen = await open({ cards: [link(1, asking({ chain: [CHAIN_B] }))], search: at('rules') });
    const box = inCard('c1', '[data-ds-reject-box]');
    await press(screen, 'c1', '아니요');
    await press(screen, 'c1', '아니요');
    expect([shown(box), screen.posts()]).toEqual([true, []]);
    await screen.click(q('[data-ds-act="ask-reason"]', box));
    expect(screen.posts()).toEqual([{ url: PROPOSALS + '10/reject', body: { code: 'other', note: REASONS[0] } }]);
  });
});

describe('고치기 · 질문 없는 카드', () => {
  it('글 카드는 고친 글로 저장하고, 연결 카드는 이 글 고치기 링크가 있다', async () => {
    const cards = [textCard(1, asking({ yes: APPLY, edit: { where: 'text', href: null } })),
      link(2, asking({ edit: { where: 'item', href: '/brain/items/lahom/s' } }), {}, 'content')];
    const screen = await open({ cards, search: at('content') });
    const input = inCard('c1', '[data-ds-edit="text"]') as HTMLTextAreaElement;
    const yes = () => inCard('c1', '[data-ds-ask-yes]');
    expect([shown(input), text(yes())]).toEqual([false, '예']);
    await screen.click(inCard('c1', '[data-ds-act="ask-edit"]'));
    expect([shown(input), text(yes())]).toEqual([true, '고친 글로 저장']);
    input.value = '손본 글입니다';
    await screen.click(yes());
    expect(screen.posts()).toEqual([{ url: PROPOSALS + '10/apply', body: { base_version: 1, edits: { text: '손본 글입니다' } } }]);
    const anchor = inCard('c2', 'a[data-ds-ask-edit-link]');
    expect([text(anchor), anchor.getAttribute('href')]).toEqual(['이 글 고치기', '/brain/items/lahom/s']);
  });

  it('질문이 없는 카드는 예전 단추 줄 그대로다', async () => {
    await open({ cards: [card(1, 'content')], search: at('content') });
    const labels = qa('[data-card-id="c1"] [data-ds-act]').map((n) => text(n));
    expect(qa('[data-ds-ask]')).toHaveLength(0);
    expect(labels).toEqual(expect.arrayContaining(['승인', '보류']));
  });
});

const confirmAsk = (n: number, confirm: Data = { field: 'text', value: '새 글' }) =>
  textCard(n, asking({ question: '이렇게 고칠까요?', yes: APPLY }), { confirm });
const CONFIRMED = [{ url: PROPOSALS + '10/apply', body: { base_version: 1, confirm: { field: 'text', value: '새 글' } } }];

describe('폰 · 확인 칸', () => {
  it('폰 연결 카드에는 예가 없고 PC에서 보기는 보내지 않는다', async () => {
    const cards = [link(1, asking({ chain: [CHAIN_B] })), link(2, asking(), { action: 'link_recheck', op: 'link_remove' })];
    const screen = await open({ cards, phone: true });
    await screen.click('[data-ds-phone-pc-toggle]');
    const labels = (id: string) => qa(`[data-ds-phone-pc-list] [data-card-id="${id}"] [data-ds-ask-row] button`).map((n) => text(n));
    expect(labels('c1')).toEqual(['아니요', '모르겠음', 'PC에서 보기']);
    expect(labels('c2')).toEqual(['모르겠음', 'PC에서 보기']);
    expect(qa('[data-ds-ask-yes]')).toHaveLength(0);
    await screen.click('[data-ds-phone-pc-list] [data-card-id="c1"] [data-ds-act="ask-pc"]');
    expect(screen.posts()).toEqual([]);
  });

  it('폰 질문 카드는 확인란 없이 예 한 번에 확인 값을 싣는다', async () => {
    const screen = await open({ cards: [confirmAsk(1)], phone: true, search: at('content') });
    const one = q('[data-ds-phone-list] [data-card-id="c1"]');
    expect(qa('[data-ds-confirm]', one)).toHaveLength(0);
    expect(text(q('.fb-ask-q', one))).toBe('이렇게 고칠까요?');
    await screen.click(q('[data-ds-act="apply"]', one));
    expect(screen.posts()).toEqual(CONFIRMED);
  });

  it('PC 질문 카드도 같고, 질문 없는 카드에는 확인란이 남는다', async () => {
    const plain = card(2, 'content', {}, { fields: [{ field: 'text', before: '옛 글', after: '새 글' }],
      confirm: { field: 'text', value: '새 글' } });
    const screen = await open({ cards: [confirmAsk(1), plain], search: at('content') });
    expect(qa('[data-ds-inbox-cards] [data-card-id="c1"] [data-ds-confirm]')).toHaveLength(0);
    expect(qa('[data-ds-inbox-cards] [data-card-id="c2"] [data-ds-confirm]')).toHaveLength(1);
    await screen.click(inCard('c1', '[data-ds-ask-yes]'));
    expect(screen.posts()).toEqual(CONFIRMED);
  });

  it('폰 질문 카드는 무엇이 바뀌는지 글 한 줄로 남긴다', async () => {
    const one = confirmAsk(1, { field: 'title', value: 'D8' });
    (one.main.fields as Data[]).push({ field: 'title', before: 'D7', after: 'D8' });
    await open({ cards: [one], phone: true, search: at('content') });
    const line = text('[data-ds-phone-list] [data-card-id="c1"] .fb-ask-change');
    expect(qa('[data-ds-phone-list] [data-ds-confirm]')).toHaveLength(0);
    expect(line.endsWith('바뀝니다.')).toBe(true);
    expect(line).toContain('D8');
    expect(line).not.toContain('확인했습니다');
  });
});

const SAYS = { kind: 'answers', from: 'lahom/t', to: 'lahom/s', from_label: '도면 요청', to_label: '맞춤 견적 문의',
  sentence: '손님이 「맞춤 견적 문의」를 물으면 AI가 「도면 요청」 문구를 참고해 답합니다.',
  question: '손님이 「맞춤 견적 문의」를 물으면 「도면 요청」 문구를 참고해 답하는 게 맞습니까?' };

describe('연결 카드', () => {
  it('무엇을 잇는지 한 문장 · 두 글 · 확인 칸 글로 말한다', async () => {
    const glance = { from: '도면과 현장 사진을 보내 주세요', to: '' };
    const plain = { ...linkCard(1, {}, { link: SAYS, glance, reason: '같은 주제의 가격 · 규격 규칙을 자세히 풂',
      confirm: { field: 'evidence_ref', value: 'x' }, base: { changed: false } }), bin: 'content', type: 'template',
    title: '도면 요청 상용구', name: '도면 요청 상용구' };
    const picked = { ...linkCard(2, {}, { link: SAYS, glance, choices: WIDE }), bin: 'content' };
    await open({ cards: [plain, picked], search: at('content') });
    const texts = (sel: string) => qa(sel).map((n) => text(n));
    const first = texts('[data-card-id="c1"] .fb-prop p');
    expect(first[0]).toBe(SAYS.sentence);
    expect(first.join('')).not.toContain('자세히 풂');
    expect(texts('[data-card-id="c1"] .fb-glance p'))
      .toEqual(['「도면 요청」 글: 도면과 현장 사진을 보내 주세요', '「맞춤 견적 문의」 글: (보일 글이 없습니다)']);
    expect(texts('[data-card-id="c1"] .fb-confirm')).toEqual(['두 지식이 이어지는 게 맞는지 확인했습니다']);
    const second = texts('[data-card-id="c2"] .fb-prop p').slice(0, 4);
    expect(second).toContain(SAYS.question);
    expect(second).not.toContain(SAYS.sentence);
  });

  it('고를 곳을 누른 뒤 되돌리면 덧붙인 연결까지 되돌린다', async () => {
    const screen = await open({ cards: [linkCard(1, {}, { choices: WIDE })], search: at('rules') });
    await screen.click(inCard('c1', '[data-pick="other"]'));
    expect(screen.posts()).toEqual([{ url: PROPOSALS + '10/pick', body: { pick: 'other', base_version: null, to: 'lahom/w' } }]);
    await screen.click('[data-ds-inbox-undo-do]');
    expect(screen.posts().pop()).toEqual({ url: PROPOSALS + '10/reopen', body: { undo_link: 99 } });
  });
});
