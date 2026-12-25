/** 승인 대기의 물음 · 고르기 · 묶음 줄 — 새 코드가 옛 코드와 같은 화면과 같은 보내기를 내는지 견준다. */
import { beforeAll, describe, expect, it, vi } from 'vitest';
import * as ask from '../../../frontend/knowledge/inbox/ask';
import * as reject from '../../../frontend/knowledge/inbox/ask-reject';
import { block as bundleBlock } from '../../../frontend/knowledge/inbox/bundle';
import * as linkpick from '../../../frontend/knowledge/inbox/linkpick';
import type { InboxCard, InboxChange, InboxCtx } from '../../../frontend/knowledge/inbox/types';
import { oldFunctions, Picker } from './old-screen';

type Old = Record<string, any>;

const TIMES = 300;
let old: { ask: Old; linkpick: Old; bundle: Old };

const ACTIONS = [
  { name: 'apply', label: '승인', params: [] },
  { name: 'edit_apply', label: '수정 후 승인', params: [] },
  { name: 'reject', label: '거절', params: [{ name: 'code', choices: [{ value: 'wrong', label: '틀림' },
    { value: 'knowledge_right', label: '지식이 맞음' }, { value: 'other', label: '기타' }] }] },
];
const ctx = { actions: ACTIONS, display: {} } as unknown as InboxCtx;

beforeAll(() => {
  oldFunctions('FOMS_BRAIN_VIEW', 'brain-view.js', 'brain-dom.js', 'brain-review-view.js', 'ds/ds-inbox-view.js',
    'ds/ds-inbox-plain.js', 'ds/ds-inbox-kit.js');
  old = {
    ask: oldFunctions('FOMS_DS_INBOX_ASK', 'ds/ds-inbox-ask.js'),
    linkpick: oldFunctions('FOMS_DS_INBOX_LINKPICK', 'ds/ds-inbox-linkpick.js'),
    bundle: oldFunctions('FOMS_DS_INBOX_BUNDLE', 'ds/ds-inbox-bundle.js'),
  };
  (window as unknown as { FOMS_DS_INBOX_CARD: unknown }).FOMS_DS_INBOX_CARD = { rejectBox: old.ask.rejectBox };
});

function repeat(check: (pick: Picker) => void, times = TIMES): void {
  for (let seed = 1; seed <= times; seed += 1) check(new Picker(seed * 7919));
}

const LABELS = ['합성 규칙', '월~토', "6'", '김치 (', '8', '', 'abc'];
const choice = (pick: Picker, key: string): { key: string; label: string; question: string } =>
  ({ key, label: pick.one(LABELS), question: '「' + key + '」와는 맞습니까?' });

function change(pick: Picker): InboxChange {
  return {
    id: pick.number(50), op: pick.one(['create', 'update', 'link_add', 'link_remove']), grade: pick.one(['A', 'B', undefined]),
    ai: pick.one([true, false]), action: pick.one([undefined, 'link_recheck']),
    base_version: pick.one([undefined, null, 0, 4]),
    link: pick.one([undefined, null, { kind: 'x', from: 'a', to: 'b', from_label: pick.one(LABELS), to_label: pick.one(LABELS),
      question: pick.one([undefined, '', '이 규칙이 걸립니까?']) }]),
    choices: pick.one([undefined, [], [choice(pick, 'c1')], [choice(pick, 'c1'), choice(pick, 'c2'), choice(pick, 'c3')]]),
    fields: pick.one([[], [{ field: 'text', label: '내용', after: pick.one(['새 글', null, undefined, 3]) }]]),
    gates: pick.one([[], [{ key: 'k', label: '검사', ok: false, status: 'fail', text: '실패' }]]),
    phone_ok: pick.one([true, false]), bulk_ok: true, confirm: null,
    meaning: '',
  } as unknown as InboxChange;
}

function question(pick: Picker): InboxCard['ask'] {
  return pick.one([
    undefined,
    { question: null, yes: null, no: null, unsure: true, chain: [], edit: null },
    {
      question: '맞습니까?',
      yes: pick.one([null, { act: 'apply', pick: null }, { act: 'pick', pick: 'this' }, { act: 'pick', pick: null, label: '맞아요' }]),
      no: pick.one([null, { act: 'reject', pick: null, reasons: ['틀립니다', '아직 모릅니다', '셋', '넷'] }, { act: 'reject', pick: null }]),
      unsure: pick.one([true, false]),
      chain: pick.one([[], [choice(pick, 'k1')], [choice(pick, 'k1'), choice(pick, 'k2')]]),
      edit: pick.one([null, { where: 'text', href: null }, { where: 'item', href: '/brain/item/a' },
        { where: 'item', href: 'https://x.test' }]),
    },
  ]) as InboxCard['ask'];
}

function card(pick: Picker, main: InboxChange): InboxCard {
  return { id: pick.number(9), main, ask: question(pick), unsure: pick.one([undefined, true, false]) } as unknown as InboxCard;
}

/** 화면 모양 — 태그에 안 나타나는 입력 값까지 함께 본다. */
function shot(node: Element | null): string | null {
  if (!node) return null;
  const values = Array.from(node.querySelectorAll<HTMLInputElement>('input, textarea')).map((one) => one.value);
  return node.outerHTML + JSON.stringify(values);
}

describe('묶음 줄 · 고르기 단추', () => {
  it('묶음 카드 줄이 같다', () => repeat((pick) => {
    const lines = (): string[] | undefined => pick.one([undefined, [], ['한 줄'], ['', '두 줄', '세 줄']]);
    const prop = pick.one([null, {}, { bundle: { said: pick.one([undefined, '', '말씀']), links: lines(), held: lines() } }]);
    expect(shot(bundleBlock(prop as InboxChange))).toBe(shot(old.bundle.block(prop)));
  }));

  it('조사 · 물음 · 고르기 단추 · 보낼 본문이 같다', () => repeat((pick) => {
    const prop = change(pick);
    const word = pick.one(LABELS) + pick.one(['', "'", ')', '1', '7', '0', 'z']);
    for (const kind of ['eul', 'i', 'wa', 'ro']) expect(linkpick.josa(word, kind)).toBe(old.linkpick.josa(word, kind));
    expect(shot(linkpick.question(prop))).toBe(shot(old.linkpick.question(prop)));
    expect(shot(linkpick.actions(prop, ctx))).toBe(shot(old.linkpick.actions(prop, ctx)));
    const opts = pick.one([undefined, {}, { to: 'c1', when: '밤', note: '까닭', viewMs: pick.one([0, 0.4, 3.6, 900]) }]);
    expect(linkpick.bodyOf(prop, 'this', opts)).toEqual(old.linkpick.bodyOf(prop, 'this', opts));
  }));
});

describe('질문 카드', () => {
  it('결정 줄 · 폰 카드 · 예전 단추 줄 · 거절 칸이 같다', () => repeat((pick) => {
    const prop = change(pick);
    const c = card(pick, prop);
    expect(ask.askOf(prop, c)).toBe(old.ask.askOf(prop, c));
    expect(shot(ask.actions(prop, ctx))).toBe(shot(old.ask.actions(prop, ctx)));
    const one = pick.one([prop, null]);
    expect(shot(reject.rejectBox(ctx, one))).toBe(shot(old.ask.rejectBox(ctx, one)));
    if (!ask.askOf(prop, c)) return;
    expect(shot(ask.block(prop, c, ctx))).toBe(shot(old.ask.block(prop, c, ctx)));
    expect(shot(ask.phone(prop, c, ctx))).toBe(shot(old.ask.phone(prop, c, ctx)));
    expect(shot(ask.question(prop, c.ask!))).toBe(shot(old.ask.question(prop, c.ask)));
  }));

  it('모르겠다고 한 카드 줄 세우기가 같다', () => repeat((pick) => {
    const cards = Array.from({ length: pick.number(5) }, () => {
      const main = { gates: pick.one([undefined, [], { decision: { pick: 'unsure' } }, { decision: { pick: 'yes' } }]) };
      return { id: pick.number(9), main, unsure: pick.one([undefined, true, false]) } as unknown as InboxCard;
    });
    const mine: Record<string, unknown> = {};
    const theirs: Record<string, unknown> = {};
    ask.syncUnsure(cards, mine);
    old.ask.syncUnsure(cards, theirs);
    expect(mine).toEqual(theirs);
    expect(ask.laterTitle(cards, mine)).toBe(old.ask.laterTitle(cards, theirs));
  }));

  it('거절 칸에 칩을 고르고 글을 쓰는 것이 같다', () => repeat((pick) => {
    const prop = change(pick);
    const mine = reject.rejectBox(ctx, prop);
    const theirs = old.ask.rejectBox(ctx, prop) as HTMLElement;
    const at = pick.number(3);
    const text = pick.one(['', 'a', '  b  ', '두 자']);
    for (const [box, fns] of [[mine, reject], [theirs, old.ask]] as const) {
      const chip = box.querySelectorAll('[data-reject-code]')[at];
      const input = box.querySelector<HTMLInputElement>('input')!;
      input.value = text;
      input.dispatchEvent(new Event('input'));
      if (chip) (fns as Old).pickChip(chip);
    }
    expect(reject.rejectReady(mine)).toBe(old.ask.rejectReady(theirs));
    expect(shot(mine)).toBe(shot(theirs));
  }));
});

/** 카드 상자 하나 — 결정 줄과 상태 줄을 담는다. */
function holder(part: Element): HTMLElement {
  const box = document.createElement('div');
  box.setAttribute('data-card-id', '7');
  const inner = document.createElement('div');
  inner.appendChild(part);
  box.appendChild(inner);
  return box;
}

/** 단추를 골라 누르며 보낸 것 · 화면을 적는다. */
async function run(fns: Old, prop: InboxChange, c: InboxCard, seed: number, ok: boolean): Promise<unknown[]> {
  const log: unknown[] = [];
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    log.push(['보냄', url, init.method, init.body]);
    return { status: ok ? 200 : 409, json: async () => (ok ? { success: true, data: {} } : { success: false, error: '안 됩니다' }) };
  });
  const box = holder(fns.block(prop, c, ctx) as Element).firstElementChild as HTMLElement;
  const top = box.parentElement!;
  const deps = { urls: { proposals: '/p' }, defer: (id: unknown) => log.push(['미룸', id]), reload: async () => log.push(['다시']) };
  const api = {
    sendReject: (_box: unknown, _prop: unknown, pressed: Element) => log.push(['거절', pressed.getAttribute('data-reason')]),
    propStatus: (_box: unknown, text: string, kind: string) => log.push(['상태', text, kind]),
  };
  const handler = fns.create(deps, api);
  const pick = new Picker(seed);
  for (let step = 0; step < 6; step += 1) {
    const buttons = Array.from(box.querySelectorAll<HTMLElement>('button'));
    if (!buttons.length) break;
    const pressed = pick.one(buttons);
    const act = pick.one([pressed.getAttribute('data-ds-act')!, pressed.getAttribute('data-ds-act')!, 'ask-pc']);
    log.push([act, handler.onAct(act, pressed, box, prop)]);
    await new Promise((done) => setTimeout(done, 0));
    log.push(shot(top));
  }
  vi.unstubAllGlobals();
  return log;
}

describe('누르기', () => {
  it('되묻기 · 까닭 문장 · 모르겠음 · 고치기를 누른 뒤가 같다', async () => {
    let pressed = 0;
    for (let seed = 1; seed <= TIMES; seed += 1) {
      const pick = new Picker(seed * 104729);
      const prop = change(pick);
      const c = card(pick, prop);
      if (!ask.askOf(prop, c)) continue;
      const ok = pick.one([true, false]);
      const mine = await run(ask as unknown as Old, prop, c, seed, ok);
      expect(mine).toEqual(await run(old.ask, prop, c, seed, ok));
      pressed += mine.length;
    }
    expect(pressed).toBeGreaterThan(200);
  });
});

/** 고치기 칸이 나오는 카드로 [고치기] 를 여닫는다. */
function editing(fns: Old): (string | null)[] {
  const prop = { id: 1, op: 'update', fields: [{ field: 'text', label: '내용', after: '새 글' }], gates: [] } as unknown as InboxChange;
  const c = { id: 1, main: prop, ask: { question: '맞습니까?', yes: { act: 'apply', pick: null }, no: null, unsure: true, chain: [],
    edit: { where: 'text', href: null } } } as unknown as InboxCard;
  const box = holder(fns.block(prop, c, ctx) as Element);
  const handler = fns.create({ urls: { proposals: '/p' } }, {});
  return [1, 2, 3].map(() => {
    box.querySelector<HTMLTextAreaElement>('textarea')!.value = '고친 글';
    handler.onAct('ask-edit', box.querySelector<HTMLElement>('[data-ds-act="ask-edit"]')!, box, prop);
    return shot(box);
  });
}

describe('글 고치기', () => {
  it('[고치기] 를 여닫은 모양이 같다', () => {
    const mine = editing(ask as unknown as Old);
    expect(mine[0]).toContain('고친 글로 저장');
    expect(mine).toEqual(editing(old.ask));
  });
});
