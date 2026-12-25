/** 승인 대기 바탕 — 나누어 다시 쓴 함수가 옛 함수와 같은 값 · 같은 화면을 내는지 견준다. */
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import { make } from '../../../frontend/knowledge/inbox/clock';
import * as kit from '../../../frontend/knowledge/inbox/kit';
import { block } from '../../../frontend/knowledge/inbox/merge';
import { admin } from '../../../frontend/knowledge/inbox/plain';
import type { InboxCard, InboxChange, InboxCtx } from '../../../frontend/knowledge/inbox/types';
import { inBin, binOf, outsideDraft, peekText, textDiff } from '../../../frontend/knowledge/inbox/view';
import { icon } from '../../../frontend/knowledge/shell/icon';
import { oldFunctions, Picker } from './old-screen';

type Old = Record<string, (...given: unknown[]) => unknown>;

const TIMES = 200;
const ROOT = '<div data-ds-inbox data-is-admin="1" data-item-base="/brain/item/" data-proposals-url="/api/brain/proposals"'
  + ' data-wide-bins="names mark" data-display=\'{"types":{"lesson":{"label":"배운 점"}},"fields":{"name":"이름","text":"내용"},'
  + '"links":{"applies_to":{"out":"적용 대상"}},"choices":{}}\' data-actions="[]"></div>';

function repeat(check: (pick: Picker) => void): void {
  for (let seed = 1; seed <= TIMES; seed += 1) check(new Picker(seed * 7919));
}

const WORDS = ['합성', '선반', '받침은', '한 줄', '두 줄', '입니다.', ' ', '\n', '350mm', '「받침은 한 줄」', '↔', '어긋남 —', '승인된 규칙과 다름', '(D12)',
  '— ', 'price-discretion', '결정 번호', '.', '?'];
const sentence = (pick: Picker, most = 14): string => pick.some(WORDS, most).join(pick.one(['', ' ']));

function somebody(pick: Picker): InboxCard {
  const link = pick.one([null, { kind: pick.one(['applies_to', 'x']), from: 'a', to: 'b', from_label: pick.one([undefined, '', '가']), to_label: '나' }]);
  const n = pick.number(9);
  return {
    id: `c${n}`, type: pick.one(['lesson', 'none', '']), key: pick.one(['', 'k', 'price-discretion']), name: pick.one(['', '이름']),
    title: pick.one([undefined, '', '제목 배운 점', '제목', 'price-discretion']), exists: pick.one([true, false]),
    bin: pick.one([undefined, 'names', 'calc', 'zzz', 'rules']), brand: pick.one([undefined, 'HAUD', 'LAHOM', 'COMMON', 'z']),
    group: pick.one([undefined, undefined, { question: '물음' }]), copies: pick.one([0, 3]),
    similar: pick.one([null, { count: 0 }, { count: 2, approved: 1, rejected: 1 }]), backing: pick.one([undefined, { count: 2 }]),
    waiting: pick.one([undefined, { days: 3 }]), touches: pick.one([null, { total: 0, items: [] }, { total: 2, items: [{ name: '가' }] }]),
    main: {
      glance: pick.one([undefined, null, { from: '앞 글', to: '' }, { from: '', to: '뒤 글' }, { from: '', to: '' }]),
      proof: pick.one([undefined, null, { verdict: '맞음' }, { quote: '합성 근거', source: '합성 문서' }]),
      merge: pick.one([undefined, null, { keep: { name: '가', text: '남길 글' }, drop: { name: '나', text: '' },
        links: pick.some([{ kind: 'applies_to', name: '다', label: '적용 대상' }, { kind: 'x' }], 2) }]),
      id: n, op: pick.one(['create', 'update']), link, ai: pick.one([true, false]), action: pick.one([null, 'link_recheck']),
      rollback_of: pick.one([undefined, null, 3]), reason: pick.one([undefined, '', '자료 계획 — ' + sentence(pick), sentence(pick) + ' (결정 D3)']),
      photos: pick.some(['r2://a', 'https://x.test/a.jpg'], 2), evidence: pick.some(['item:a', 'https://x.test', '합성 근거', 'a@v3'], 3),
      proposer: pick.one(['', '합성 직원']), created_at: pick.one(['', '2026-11-08 10:00']), visible_to: pick.one(['', '모두']),
      gates: pick.some([{ key: 'k', label: '숫자 출처', ok: false, status: 'fail', text: '실패' }, { key: 'm', label: '겹침', ok: true, status: 'pass', text: '' }], 2),
      confirm: { field: pick.one(['evidence_ref', 'name', 'text', 'none']), value: pick.one(['월~토', '긴 값'.repeat(20), 3]) },
      fields: pick.some([{ field: 'name', label: '이름' }, { field: 'text' }], 2),
    },
  } as unknown as InboxCard;
}

const html = (node: unknown): string | null => (node ? (node as Element).outerHTML : null);
let old: { view: Old; plain: Old; kit: Old; clock: Old; merge: Old };
let ctx: InboxCtx;

beforeAll(() => {
  document.body.innerHTML = ROOT;
  const view = oldFunctions('FOMS_DS_INBOX_VIEW', 'brain-view.js', 'brain-dom.js', 'brain-review-view.js', 'ds/ds-inbox-view.js');
  const plain = oldFunctions('FOMS_DS_INBOX_PLAIN', 'ds/ds-inbox-plain.js');
  const oldKit = oldFunctions('FOMS_DS_INBOX_KIT', 'ds/ds-inbox-kit.js');
  const merge = oldFunctions('FOMS_DS_INBOX_MERGE', 'ds/ds-inbox-merge.js');
  old = { view, plain, merge, kit: oldKit, clock: oldFunctions('FOMS_DS_INBOX_CLOCK', 'ds/ds-inbox-clock.js') };
  (window as unknown as { FOMS_DS_INBOX_LINKPICK: unknown }).FOMS_DS_INBOX_LINKPICK = { josa };
  ctx = kit.ctx()!;
});

const josa = (_word: string, kind: string): string => (kind === 'i' ? '이' : '로');

describe('셈과 글', () => {
  it('묶음 고르기 · 줄 세우기 · 미리 보기가 같다', () => repeat((pick) => {
    const cards = Array.from({ length: pick.number(6) }, () => somebody(pick));
    const card = pick.one([null, somebody(pick)]);
    expect(binOf(card)).toBe(old.view.binOf!(card));
    expect(inBin(cards, 'content')).toEqual(old.view.inBin!(cards, 'content'));
    expect(inBin(cards, 'calc')).toEqual(old.view.inBin!(cards, 'calc'));
    expect(peekText(card, ctx.display)).toBe(old.view.peekText!(card, ctx.display));
  }));

  it('바깥 글 칸 · 바뀌는 곳이 같다', () => repeat((pick) => {
    const before = sentence(pick, 30);
    const after = pick.one([sentence(pick, 30), before + sentence(pick), sentence(pick) + before]);
    expect(outsideDraft(after, before)).toEqual(old.view.outsideDraft!(after, before));
    expect(textDiff(before, after)).toEqual(old.view.textDiff!(before, after));
  }));

  it('본 시간이 같다', () => repeat((pick) => {
    let t = 0;
    const now = (): number => t;
    const next = make(now);
    const before = old.clock.make!(now) as unknown as typeof next;
    for (let step = 0; step < 20; step += 1) {
      const id = pick.one(['1', '2', '3']);
      const amount = pick.one([0, 100, 100, 300]);
      const act = pick.one(['see', 'point', 'wake', 'forget'] as const);
      const awake = pick.one([true, false]);
      t += pick.number(1000);
      for (const clock of [next, before]) {
        if (act === 'see') clock.see(id, amount);
        else if (act === 'point') clock.point(id);
        else if (act === 'wake') clock.wake(awake);
        else clock.forget(id);
      }
      expect(['1', '2', '3'].map((i) => next.ms(i))).toEqual(['1', '2', '3'].map((i) => before.ms(i)));
    }
  }));
});

describe('화면 조각', () => {
  it('화면 값이 같다', () => {
    const { root: _new, ...mine } = ctx;
    const { root: _old, ...theirs } = old.kit.ctx!() as InboxCtx;
    expect(mine).toEqual(theirs);
  });

  it('카드 머리 · 자세히 · 검사 · 확인 칸 · 관리용이 같다', () => repeat((pick) => {
    const card = somebody(pick);
    const prop: InboxChange = card.main;
    const primary = pick.one([true, false]);
    expect(html(kit.typeTag(ctx, card, '/a'))).toBe(html(old.kit.typeTag!(ctx, card, '/a')));
    expect(html(kit.headOf(card, ctx))).toBe(html(old.kit.headOf!(card, ctx)));
    expect(kit.reasonText(prop)).toBe(old.kit.reasonText!(prop));
    expect(html(kit.detailBits(prop, card, ctx, primary))).toBe(html(old.kit.detailBits!(prop, card, ctx, primary)));
    expect(html(kit.gates(prop, ctx))).toBe(html(old.kit.gates!(prop, ctx)));
    expect(html(kit.confirmBox(prop, ctx, josa))).toBe(html(old.kit.confirmBox!(prop, ctx)));
    expect(html(kit.adminDrawer(prop, card))).toBe(html(old.kit.adminDrawer!(prop, card)));
    expect(html(kit.button('글', null, 'b', 'check'))).toBe(html(old.kit.button!('글', null, 'b', 'check')));
    expect(html(icon('check', 'fb-x'))).toBe(html(old.kit.icon!('check', 'fb-x')));
    expect(html(kit.statusLine(card.key))).toBe(html(old.kit.statusLine!(card.key)));
    expect(html(kit.diffTable(prop, ctx))).toBe(html(old.kit.diffTable!(prop, ctx)));
    expect(html(kit.reasonLine(prop))).toBe(html(old.kit.reasonLine!(prop)));
    expect(kit.linkLines(prop, primary).map(html)).toEqual((old.kit.linkLines!(prop, primary) as Element[]).map(html));
    expect(html(kit.proofLine(prop))).toBe(html(old.kit.proofLine!(prop)));
    expect(html(block(prop))).toBe(html(old.merge.block!(prop)));
    const rows = pick.some(['', null, '가', '나'], 3);
    expect(html(admin(rows))).toBe(html(old.plain.admin!(rows)));
  }));
});

/** 되돌리기 화면을 옛것이나 새것으로 켜고, 누른 차례마다 화면 · 보낸 값 · 기억을 적는다. */
async function play(which: 'old' | 'new', answer: { status: number; code?: string }, remembered: string | null): Promise<unknown[]> {
  vi.resetModules();
  const seen: unknown[] = [];
  window.sessionStorage.clear();
  if (remembered) window.sessionStorage.setItem('foms-ds-inbox-undo:7', remembered);
  document.body.innerHTML = '<div data-ds-shell data-ds-uid="7"><div data-ds-inbox data-proposals-url="/p"><p data-ds-inbox-status></p>'
    + '<div data-ds-inbox-undo><span data-ds-inbox-undo-text></span><button data-ds-inbox-undo-do>되돌리기</button></div></div></div>';
  vi.stubGlobal('fetch', async (url: string, init: { body: string }) => {
    seen.push([url, init.body]);
    const ok = answer.status === 200;
    return { ok, status: answer.status,
             json: async () => ({ success: ok, data: ok ? { message: '' } : { code: answer.code }, error: ok ? null : '거절' }) };
  });
  const reload = async (): Promise<void> => { seen.push('reload'); };
  let undo: { offer(info: unknown): void; clear(): void };
  if (which === 'old') {
    const w = window as unknown as Record<string, unknown>;
    delete w.__FOMS_DS_INBOX_UNDO_BOUND;
    w.FOMS_DS_INBOX = { reload };
    oldFunctions('FOMS_DS_INBOX_KIT', 'ds/ds-inbox-kit.js');  // 화면 값을 새로 읽게 다시 싣는다
    undo = oldFunctions('FOMS_DS_INBOX_UNDO', 'ds/ds-inbox-undo.js') as unknown as typeof undo;
  } else {
    const fresh = await import('../../../frontend/knowledge/inbox/undo');
    fresh.startUndo(reload);
    undo = fresh;
  }
  const look = (): void => {
    const line = document.querySelector<HTMLElement>('[data-ds-inbox-undo]')!;
    const button = line.querySelector('button')!;
    const raw = window.sessionStorage.getItem('foms-ds-inbox-undo:7');
    const stored = raw && raw.startsWith('{"') ? (JSON.parse(raw) as { at?: number }) : raw;
    if (stored && typeof stored === 'object') delete stored.at;
    seen.push([line.hidden, line.querySelector('span')!.textContent, button.textContent, button.disabled, stored,
      document.querySelector('[data-ds-inbox-status]')!.textContent]);
  };
  const press = async (): Promise<void> => {
    document.querySelector<HTMLButtonElement>('[data-ds-inbox-undo-do]')!.click();
    await new Promise((r) => setTimeout(r, 0));
    look();
  };
  look();
  await press();
  for (const info of [null, { id: 0 }, { id: '4', title: '가' }, { id: 4, edit: 9 }, { id: 4, link: 8, title: '나'.repeat(70) },
    { id: 5, merge: true }, { id: 6, bundle: true }, { id: 7, group: 'g' }]) {
    undo.offer(info);
    look();
    await press();
  }
  undo.offer({ id: 3 });
  undo.clear();
  look();
  return seen;
}

describe('되돌리기 줄', () => {
  afterAll(() => { vi.unstubAllGlobals(); });

  it('누른 차례마다 화면 · 보낸 값 · 기억이 같다', async () => {
    const kept = JSON.stringify({ id: 2, title: '남은 것', at: Date.now() });
    const stale = JSON.stringify({ id: 2, at: 1 });
    for (const answer of [{ status: 200 }, { status: 404 }, { status: 409, code: 'BRAIN_TARGET' }, { status: 500 }]) {
      for (const remembered of [null, kept, stale, '{깨짐']) {
        const theirs = await play('old', answer, remembered);
        expect(await play('new', answer, remembered)).toEqual(theirs);
      }
    }
  });
});
