/** 승인 대기의 묶음 카드와 합치기 줄 — 옛 브라우저 시험이 보던 동작. */
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { build } from '../../../frontend/knowledge/inbox/card';
import * as group from '../../../frontend/knowledge/inbox/group';
import type { Group, InboxCard, InboxCtx, InboxData } from '../../../frontend/knowledge/inbox/types';
import { startUndo } from '../../../frontend/knowledge/inbox/undo';

const QUESTION = '아래 3가지가 모두 「합성 슬라이딩장」에 적용하는 규칙이 맞습니까?';
const GROUP: Group = { id: 'g-test', kind: 'applies_to', by: 'end', key: 'brand/s', label: '합성 슬라이딩장', question: QUESTION,
  count: 3, ids: [10, 20, 30], rows: [1, 2, 3].map((i) => ({ n: i, id: i * 10, name: '규칙 ' + i, front: '글 앞머리 ' + i })) };
const URL = '/api/brain/proposals/group';

const reload = vi.fn(async () => undefined);
let posts: [string, unknown][] = [];
let reply: unknown = {};
let clock = 0;

beforeAll(() => {
  document.body.innerHTML = '<div data-ds-inbox data-proposals-url="/api/brain/proposals">'
    + '<p data-ds-inbox-status></p><div data-ds-inbox-undo hidden><span data-ds-inbox-undo-text></span>'
    + '<button data-ds-inbox-undo-do>되돌리기</button></div><ul></ul></div>';
  vi.spyOn(window.performance, 'now').mockImplementation(() => clock);
  vi.stubGlobal('fetch', async (url: string, init: { body: string }) => {
    posts.push([url, JSON.parse(init.body)]);
    return new Response(JSON.stringify({ success: true, data: reply }), { headers: { 'Content-Type': 'application/json' } });
  });
  startUndo(reload);
  group.startGroup(reload);
});

beforeEach(() => {
  posts = [];
  reply = { message: '3건을 저장했습니다.' };
  reload.mockClear();
  window.sessionStorage.clear();
});

const settle = async (): Promise<void> => {
  for (let i = 0; i < 20; i += 1) await new Promise((done) => setTimeout(done, 0));
};

const find = <T extends Element = HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;
const all = (selector: string): HTMLElement[] => Array.from(document.querySelectorAll<HTMLElement>(selector));
const shownButtons = (): string[] => all('li button').filter((b) => !b.hidden && b.hasAttribute('data-ds-group-act'))
  .map((b) => b.textContent!);
const status = (): string => find('[data-ds-group-status]').textContent!;

async function press(selector: string): Promise<void> {
  find(selector).click();
  await settle();
}

let seq = 0;

/** 새 묶음 카드 하나만 목록에 놓는다(묶음 번호는 시험마다 같게 둘 수 있다). */
function draw(data: Partial<Group> = {}, phone = false): InboxCard {
  seq += 1;
  const made: InboxData = { cards: [], groups: [{ ...GROUP, id: 'g-test-' + seq, ...data }] };
  group.merge(made);
  clock = 1000;
  const one = made.cards[0]!;
  find('ul').textContent = '';
  find('ul').appendChild(phone ? group.stub(one) : build(one, {} as InboxCtx));
  clock = 1500;
  return one;
}

describe('묶음 카드', () => {
  it('예를 누르면 묶음 전체를 본 시간과 함께 저장한다', async () => {
    draw();
    expect(find('.fb-group-row').textContent).toBe('1규칙 1글 앞머리 1틀림');
    expect(shownButtons()).toEqual(['예, 모두 맞습니다', '아니요, 틀린 것이 있습니다', '모르겠음']);
    expect(all('[data-ds-group-wrong]').every((b) => b.hidden)).toBe(true);
    await press('[data-ds-group-act="yes"]');
    expect(posts).toEqual([[URL, { ids: [10, 20, 30], wrong: [], seen_ms: 500 }]]);
    expect(reload).toHaveBeenCalledTimes(1);
    expect(find('[data-ds-inbox-status]').textContent).toBe('3건을 저장했습니다.');
  });

  it('아니요는 틀린 줄을 표시한 뒤에 저장한다', async () => {
    draw();
    await press('[data-ds-group-act="no"]');
    expect(shownButtons()).toEqual(['표시한 것만 빼고 저장', '돌아가기']);
    expect(all('[data-ds-group-wrong]').filter((b) => !b.hidden)).toHaveLength(3);
    expect(posts).toEqual([]);
    await press('[data-ds-group-act="back"]');
    expect(shownButtons()).toEqual(['예, 모두 맞습니다', '아니요, 틀린 것이 있습니다', '모르겠음']);
    await press('[data-ds-group-act="no"]');
    await press('[data-ds-group-wrong="20"]');
    await press('[data-ds-group-act="save"]');
    expect(posts).toEqual([[URL, { ids: [10, 20, 30], wrong: [20], seen_ms: 500 }]]);
  });

  it('표시한 줄이 없으면 저장하지 않는다', async () => {
    draw();
    await press('[data-ds-group-act="no"]');
    await press('[data-ds-group-act="save"]');
    expect(posts).toEqual([]);
    expect(status()).toBe('틀린 줄을 하나 이상 눌러 주세요.');
  });

  it('모르겠음은 카드마다 서버에 남기고 한 번 다시 읽는다', async () => {
    draw();
    await press('[data-ds-group-act="unsure"]');
    expect(posts).toEqual([10, 20, 30].map((id) => ['/api/brain/proposals/' + id + '/unsure', {}]));
    expect(reload).toHaveBeenCalledTimes(1);
    expect(window.sessionStorage.length).toBe(0);
  });

  it('저장하지 못한 줄 수를 알린다', async () => {
    draw();
    reply = { message: '3건을 저장했습니다.', failed: [1, 2] };
    await press('[data-ds-group-act="yes"]');
    expect(find('[data-ds-inbox-status]').textContent).toBe('3건을 저장했습니다. 저장하지 못한 것이 2건 있습니다.');
  });

  it('폰에서는 묶음을 승인하지 않고 안내한다', async () => {
    draw({}, true);
    expect(shownButtons()).toEqual(['PC에서 보기', '모르겠음']);
    await press('[data-ds-group-act="pc"]');
    expect(status()).toBe('이 묶음은 PC 화면의 승인 대기에서 확인해 주세요.');
    expect(posts).toEqual([]);
  });

  it('이름이 없는 줄은 시작 글과 끝 글을 함께 보인다', () => {
    draw({ rows: [{ n: 1, id: 10, name: '규칙 1 → 끝 1', front: '시작 앞머리', front_from: '시작 앞머리', front_to: '끝 앞머리' },
      { n: 2, id: 20, name: '규칙 2 → 끝 2', front: '그냥 앞머리' },
      { n: 3, id: 30, name: '규칙 3 → 끝 3', front: '', front_from: '', front_to: '끝 3 머리' }] });
    const pairs = all('.fb-group-pair').map((node) => node.textContent);
    expect(pairs).toHaveLength(2);
    for (const word of ['시작 글', '시작 앞머리', '끝 글', '끝 앞머리']) expect(pairs[0]).toContain(word);
    expect(pairs[1]).toContain('(글 없음)');
    expect(pairs[1]).toContain('끝 3 머리');
    expect(all('.fb-group-row')[1]!.textContent).toBe('2규칙 2 → 끝 2그냥 앞머리틀림');
  });
});

describe('묶음 저장 뒤 되돌리기', () => {
  it('승인한 줄이 있으면 묶음 번호로 되돌린다', async () => {
    const one = draw();
    reply = { message: '3건을 저장했습니다.', group: one.group!.id, applied: [1, 2, 3].map(() => ({ id: 10, version: 2, release: 7 })) };
    await press('[data-ds-group-act="yes"]');
    expect(find('[data-ds-inbox-undo]').hidden).toBe(false);
    expect(find('[data-ds-inbox-undo-do]').textContent).toBe('묶음 되돌리기');
    expect(find('[data-ds-inbox-undo-text]').textContent).toBe("방금 처리한 항목 '합성 슬라이딩장'");
    posts = [];
    reply = { message: '3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요.' };
    await press('[data-ds-inbox-undo-do]');
    expect(posts).toEqual([['/api/brain/proposals/group/undo', { group: one.group!.id }]]);
    expect(find('[data-ds-inbox-undo]').hidden).toBe(true);
    expect(find('[data-ds-inbox-status]').textContent).toBe('3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요.');
  });

  it('거절만 있으면 되돌리기 없음', async () => {
    const one = draw();
    reply = { message: '3건을 저장했습니다.', group: one.group!.id, applied: [] };
    await press('[data-ds-group-act="yes"]');
    expect(find('[data-ds-inbox-undo]').hidden).toBe(true);
    expect(posts.map(([url]) => url)).toEqual([URL]);
  });
});

describe('합치기 카드', () => {
  const card = (merge: unknown): InboxCard => ({ id: 1, key: 'k', name: '합성 규칙', type: 'rule', bin: 'content', main: {
    id: 1, op: 'update', fields: [], photos: [], evidence: [], gates: [], merge, sentence: '합성 문장' }, attached: [] }) as unknown as InboxCard;
  const ctx = { actions: [], display: {}, urls: { itemBase: '' } } as unknown as InboxCtx;

  it('합치기 줄은 카드 안에 그리고 빈 부분은 건너뛴다', () => {
    const made = build(card({ keep_text: '남길 글', moves: [] }), ctx);
    expect(made.querySelector('[data-ds-merge]')!.textContent).toContain('남길 글');
    expect(made.textContent).not.toContain('합성 문장');
  });

  it('합치기가 없는 카드는 문장을 그대로 보인다', () => {
    const made = build(card(undefined), ctx);
    expect(made.querySelector('[data-ds-merge]')).toBeNull();
    expect(made.textContent).toContain('합성 문장');
  });
});
