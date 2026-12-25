/** 승인 대기의 카드 · 묶음 카드 · 표 — 새 코드가 옛 코드와 같은 화면과 같은 보내기를 내는지 견준다. */
import { beforeAll, describe, expect, it, vi } from 'vitest';
import * as card from '../../../frontend/knowledge/inbox/card';
import * as group from '../../../frontend/knowledge/inbox/group';
import * as table from '../../../frontend/knowledge/inbox/table';
import type { Group, InboxCard, InboxChange, InboxCtx, InboxData } from '../../../frontend/knowledge/inbox/types';
import { oldFunctions, Picker } from './old-screen';

type Old = Record<string, any>;
type Handler = (event: unknown) => void;

const DISPLAY = { brands: { LAHOM: '라홈', HAUD: '하우드', COMMON: '공통' } };
const ACTIONS = [
  { name: 'apply', label: '승인', params: [] },
  { name: 'edit_apply', label: '수정 후 승인', params: [] },
  { name: 'reject', label: '거절', params: [{ name: 'code', choices: [{ value: 'wrong', label: '틀림' }] }] },
];
const ctx = { actions: ACTIONS, display: DISPLAY, isAdmin: false, urls: { itemBase: '/brain/item/' } } as unknown as InboxCtx;

let old: { card: Old; group: Old; table: Old };
let handlers: { old: Handler; made: Handler };
let posts: [string, unknown][] = [];
let answers: { status: number; body: unknown }[] = [];
let clockNow = 1000;

beforeAll(() => {
  document.body.innerHTML = '<div data-ds-inbox data-proposals-url="/api/brain/proposals" data-item-base="/brain/item/">'
    + '<p data-ds-inbox-status></p></div>';
  const root = document.querySelector('[data-ds-inbox]')!;
  root.setAttribute('data-display', JSON.stringify(DISPLAY));
  root.setAttribute('data-actions', JSON.stringify(ACTIONS));
  vi.spyOn(window.performance, 'now').mockImplementation(() => clockNow);
  vi.stubGlobal('fetch', async (url: string, init: { body: string }) => {
    posts.push([url, JSON.parse(init.body)]);
    const next = answers.shift() || { status: 200, body: { success: true, data: {} } };
    return new Response(JSON.stringify(next.body), { status: next.status, headers: { 'Content-Type': 'application/json' } });
  });
  const listen = vi.spyOn(document.body, 'addEventListener').mockImplementation(() => undefined);
  oldFunctions('FOMS_BRAIN_VIEW', 'brain-view.js', 'brain-dom.js', 'brain-review-view.js', 'ds/ds-inbox-view.js',
    'ds/ds-inbox-plain.js', 'ds/ds-inbox-kit.js', 'ds/ds-inbox-merge.js', 'ds/ds-inbox-bundle.js',
    'ds/ds-inbox-linkpick.js', 'ds/ds-inbox-ask.js');
  old = {
    group: oldFunctions('FOMS_DS_INBOX_GROUP', 'ds/ds-inbox-group.js'),
    card: oldFunctions('FOMS_DS_INBOX_CARD', 'ds/ds-inbox-card.js'),
    table: oldFunctions('FOMS_DS_INBOX_TABLE', 'ds/ds-inbox-table.js'),
  };
  const oldClick = listen.mock.calls[listen.mock.calls.length - 1]![1] as unknown as Handler;
  group.startGroup(async () => { posts.push(['reload', null]); });
  handlers = { old: oldClick, made: listen.mock.calls[listen.mock.calls.length - 1]![1] as unknown as Handler };
  listen.mockRestore();
  (window as unknown as { FOMS_DS_INBOX: unknown }).FOMS_DS_INBOX = { reload: async () => { posts.push(['reload', null]); } };
});

function repeat(check: (pick: Picker) => void, times = 250): void {
  for (let seed = 1; seed <= times; seed += 1) check(new Picker(seed * 7919));
}

const WORDS = ['합성 규칙', '월~토', "6'", '', 'abc', '김치 ('];

function shot(node: Element | null): string | null {
  if (!node) return null;
  const values = Array.from(node.querySelectorAll<HTMLInputElement>('input, textarea, select'))
    .map((one) => [one.value, one.checked, one.disabled, one.indeterminate]);
  return node.outerHTML + JSON.stringify(values);
}

function makeGroup(pick: Picker): Group {
  const rows = Array.from({ length: pick.number(4) }, (_, i) => ({
    n: i + 1, id: (i + 1) * 10, name: pick.one(WORDS), front: pick.one([undefined, ...WORDS]),
    ...pick.one([{}, {}, { front_from: pick.one(WORDS), front_to: pick.one(WORDS) }, { front_to: '끝 머리' }]),
  }));
  return { id: 'g' + pick.number(1000000), kind: pick.one(['applies_to', 'copy_in']), label: pick.one([undefined, ...WORDS]),
    question: pick.one(WORDS), count: rows.length, ids: rows.map((r) => r.id), rows };
}

function field(pick: Picker): Record<string, unknown> {
  return {
    field: pick.one(['text', 'name', 'payload.pref_label', 'payload.aliases', 'payload.kind', 'price']),
    label: pick.one([undefined, '내용', '이름']),
    before: pick.one([undefined, null, '', '옛 글', '긴 옛 글 '.repeat(9), 3, ['가', '나']]),
    after: pick.one(['새 글', '긴 새 글 '.repeat(9), '', null, 5, ['다', '라', '마', '바']]),
    proposed: pick.one([undefined, '처음 글']),
    editable: pick.one([undefined, true, false]),
    datatype: pick.one([undefined, 'text', 'string', 'number', 'enum', 'list', 'bool', 'money']),
    choices: pick.one([undefined, ['가', '나']]),
  };
}

function change(pick: Picker): InboxChange {
  const many = (): unknown[] => Array.from({ length: pick.number(3) }, () => field(pick));
  return {
    id: pick.number(500), op: pick.one(['create', 'update', 'link_add', 'link_remove', 'retire']),
    grade: pick.one(['A', 'B', undefined]), ai: pick.one([true, false]), action: pick.one([undefined, 'link_recheck']),
    proposer: pick.one([undefined, '홍길동']), reason: pick.one([undefined, '', '그렇게 들었습니다']),
    evidence: pick.one([[], ['상담 메모']]), photos: [],
    base_version: pick.one([undefined, null, 4]), base: pick.one([undefined, { changed: true, current: 6 }, { changed: false }]),
    fields: many(), edit_extra: many(), meaning: pick.one([undefined, '', '승인하면 바뀝니다']),
    sentence: pick.one([undefined, '', '토요일도 시공합니다']),
    prices: pick.one([undefined, [], [{ label: '합성 옵션', value: pick.one(['1만', null, '']), hidden: pick.one([true, false]),
      exists: pick.one([true, false]) }]]),
    merge: pick.one([undefined, undefined, { keep_text: '남길 글', retire: [{ title: '옛 지식', text: '글' }], moves: ['옮김'] }]),
    bundle: pick.one([undefined, undefined, { said: '말씀', links: ['연결'], held: [] }]),
    link: pick.one([undefined, null, { kind: 'x', from: 'a', to: 'b', from_label: pick.one(WORDS), to_label: pick.one(WORDS) }]),
    choices: pick.one([undefined, [], [{ key: 'c1', label: '합성 제품', question: '맞습니까?' }]]),
    gates: pick.one([[], [{ key: 'k', label: '검사', ok: false, status: 'fail', text: '실패' }]]),
    confirm: pick.one([null, null, { field: 'text', value: '새 글' }]),
    phone_ok: true, bulk_ok: pick.one([true, false]), visible_to: pick.one([undefined, 'all']),
  } as unknown as InboxChange;
}

function inboxCard(pick: Picker): InboxCard {
  return {
    id: pick.number(900), key: 'k', name: pick.one(WORDS), title: pick.one([undefined, ...WORDS]),
    type: pick.one(['rule', 'product_line', 'option', '']), bin: pick.one(['content', 'rules', 'names', 'mark', 'calc', undefined]),
    brand: pick.one([undefined, 'LAHOM', 'HAUD', 'COMMON', 'X']), usage_count: pick.one([undefined, 0, 3]),
    version: pick.one([undefined, null, 2]), exists: pick.one([true, false]), main: change(pick),
    attached: Array.from({ length: pick.number(3) }, () => change(pick)), unsure: pick.one([undefined, true]),
    ask: pick.one([undefined, undefined, { question: '맞습니까?', yes: { act: 'apply', pick: null },
      no: { act: 'reject', pick: null }, unsure: true, chain: [], edit: null }]),
  } as unknown as InboxCard;
}

/** 입력 칸에 같은 값을 넣고 알린다. */
function type(node: Element, pick: Picker): void {
  node.querySelectorAll<HTMLInputElement>('[data-ds-edit]').forEach((input) => {
    if (pick.number(2)) return;
    input.value = pick.one(['고친 글', '', '7']);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  node.querySelectorAll<HTMLInputElement>('[data-ds-confirm]').forEach((input) => {
    input.value = pick.one(['새 글', '아님', '']);
    input.checked = pick.one([true, false]);
    input.dispatchEvent(new Event('change', { bubbles: true }));
  });
}

describe('지식 고침 카드', () => {
  it('카드 화면과 고친 뒤 모습이 같다', () => repeat((pick) => {
    const data = inboxCard(pick);
    const seed = pick.number(100000) + 1;
    const made = card.build(data, ctx);
    const was = old.card.build(data, ctx) as Element;
    expect(shot(made)).toBe(shot(was));
    type(made, new Picker(seed));
    type(was, new Picker(seed));
    expect(shot(made)).toBe(shot(was));
  }, 400), 60000);

  it('고친 값 · 승인 단추 · 확인 칸 잠금이 같다', () => repeat((pick) => {
    const prop = change(pick);
    const box = document.createElement('div');
    box.innerHTML = pick.one(['', '<input data-ds-edit="text" value="새 글">', '<input data-ds-edit="name" value="고침">'])
      + pick.one(['', '<button data-ds-act="apply">승인</button>', '<button data-ds-act="apply" data-ds-ask-yes="1">예</button>'])
      + pick.one(['', '<input data-ds-confirm="새 글" value="새 글">', '<input data-ds-confirm="새 글" value="">']);
    const copy = box.cloneNode(true) as HTMLElement;
    expect(card.editsOf(box, prop)).toEqual(old.card.editsOf(copy, prop));
    card.syncApply(box, prop);
    old.card.syncApply(copy, prop);
    card.syncGate(box);
    old.card.syncGate(copy);
    expect(shot(box)).toBe(shot(copy));
  }));
});

describe('묶음 카드', () => {
  it('자리표 · 카드 · 폰 안내 · 표 위 놓기가 같다', () => repeat((pick) => {
    const groups = pick.one([undefined, [], [makeGroup(pick)], [makeGroup(pick), makeGroup(pick)]]);
    const plain = { id: 5, name: '낱장' };
    const made = { cards: [plain], groups } as unknown as InboxData;
    const was = structuredClone(made);
    group.merge(made);
    old.group.merge(was);
    expect(made).toEqual(was);
    const stubs = (made.cards as InboxCard[]).filter((one) => one.group);
    stubs.forEach((one) => {
      expect(shot(group.build(one))).toBe(shot(old.group.build(one)));
      expect(shot(group.stub(one))).toBe(shot(old.group.stub(one)));
    });
    const deferred = pick.one([undefined, {}, stubs[0] ? { [stubs[0].id]: true } : {}]);
    const lists = [0, 1, 2, 3].map(() => document.createElement('ul'));
    const later = pick.one([true, false]);
    const rest = group.place(lists[0]!, later ? lists[1]! : null, made.cards, deferred);
    expect(rest).toEqual(old.group.place(lists[2]!, later ? lists[3]! : null, was.cards, deferred));
    expect(shot(lists[0]!)).toBe(shot(lists[2]!));
    expect(shot(lists[1]!)).toBe(shot(lists[3]!));
  }));
});

const settle = async (): Promise<void> => {
  for (let i = 0; i < 20; i += 1) await new Promise((done) => setTimeout(done, 0));
};

/** 한쪽 화면에서 단추를 차례로 누르고, 누를 때마다의 모습과 보낸 것을 모은다. */
async function play(side: 'old' | 'made', data: Group, seed: number): Promise<unknown[]> {
  const pick = new Picker(seed);
  const kit = side === 'old' ? (old.group as typeof group) : group;
  const made: InboxData = { cards: [], groups: [data] };
  kit.merge(made);
  clockNow = 1000;
  const holder = kit.build(made.cards[0]!);
  const node = pick.number(4) ? holder : kit.stub(made.cards[0]!);
  document.querySelector('[data-ds-inbox]')!.appendChild(node);
  const failing = pick.number(4) === 0;
  posts = [];
  answers = failing ? [{ status: 409, body: { success: false, error: '막혔습니다' } }] : [{ status: 200, body: { success: true,
    data: { message: pick.one([undefined, '', '저장 완료']), failed: pick.one([undefined, [], [1, 2]]),
      applied: pick.one([undefined, [], [{ id: 10 }]]), group: data.id } } }];
  clockNow = pick.one([1000, 1500]);
  const seen: unknown[] = [];
  for (let step = 0; step < 6; step += 1) {
    const all = Array.from(node.querySelectorAll<HTMLButtonElement>('button')).filter((b) => !b.hidden && !b.disabled);
    if (!all.length) break;
    handlers[side]({ target: pick.one(all) });
    await settle();
    seen.push(shot(node), document.querySelector('[data-ds-inbox-status]')!.outerHTML);
  }
  node.remove();
  document.querySelector('[data-ds-inbox-status]')!.outerHTML = '<p data-ds-inbox-status></p>';
  return [...seen, posts];
}

describe('묶음 카드 누르기', () => {
  it('누를 때의 화면과 보낸 것이 같다', async () => {
    let sent = 0;
    for (let seed = 1; seed <= 200; seed += 1) {
      const data = makeGroup(new Picker(seed * 31));
      const made = await play('made', data, seed * 7919);
      expect(made).toEqual(await play('old', data, seed * 7919));
      sent += (made[made.length - 1] as unknown[]).length;
    }
    expect(sent).toBeGreaterThan(50);
  }, 60000);
});

describe('표 한 장', () => {
  it('화면 · 모두 고르기 · 고른 줄 모으기가 같다', () => repeat((pick) => {
    const cards = Array.from({ length: pick.number(4) }, (_, i) => {
      const one = inboxCard(pick);
      one.id = i + 1;
      one.main.id = i + 100;
      return one;
    });
    if (pick.number(3) === 0) {
      const data: InboxData = { cards: [], groups: [makeGroup(pick)] };
      group.merge(data);
      cards.unshift(data.cards[0]!);
    }
    const bin = pick.one(['names', 'calc', 'rules', 'mark', 'other']);
    const made = document.createElement('ul');
    const was = document.createElement('ul');
    table.render(made, cards, bin);
    old.table.render(was, cards, bin);
    expect(shot(made)).toBe(shot(was));
    const seed = pick.number(100000) + 1;
    for (const list of [made, was]) {
      const hand = new Picker(seed);
      list.querySelectorAll<HTMLInputElement>('input').forEach((input) => {
        if (input.type === 'text') input.value = hand.one([input.value, '고친 이름', '  ']);
        else if (!input.disabled && hand.number(2)) input.click();
      });
    }
    expect(shot(made)).toBe(shot(was));
    expect(table.collect(made)).toEqual(old.table.collect(was));
    expect(table.prefField).toBe(old.table.prefField);
  }));
});
