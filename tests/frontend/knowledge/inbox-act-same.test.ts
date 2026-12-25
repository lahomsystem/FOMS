/** 승인 대기의 질문 카드 · 폰 화면 · 결정 보내기 — 새 코드가 옛 코드와 같은 화면과 같은 보내기를 내는지 견준다. */
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import * as act from '../../../frontend/knowledge/inbox/act';
import * as card from '../../../frontend/knowledge/inbox/card';
import * as phone from '../../../frontend/knowledge/inbox/phone';
import * as question from '../../../frontend/knowledge/inbox/question';
import * as table from '../../../frontend/knowledge/inbox/table';
import type { InboxCard, InboxChange, InboxCtx } from '../../../frontend/knowledge/inbox/types';
import { oldFunctions, Picker } from './old-screen';

type Old = Record<string, any>;

const DISPLAY = { brands: { LAHOM: '라홈', COMMON: '공통' }, gates: { dup: '겹침' }, types: { rule: { label: '업무 규칙' } } };
const ACTIONS = [
  { name: 'apply', label: '승인', params: [] },
  { name: 'edit_apply', label: '수정 후 승인', params: [] },
  { name: 'reject', label: '거절', params: [{ name: 'code', choices: [{ value: 'wrong', label: '틀림' },
    { value: 'other', label: '기타' }] }] },
];
const ctx = { actions: ACTIONS, display: DISPLAY, isAdmin: false, urls: { itemBase: '/brain/item/' } } as unknown as InboxCtx;

let old: { question: Old; phone: Old; act: Old; table: Old };
let log: unknown[] = [];
let replies: Picker = new Picker(1);
let agree = true;

beforeAll(() => {
  vi.spyOn(window.performance, 'now').mockImplementation(() => 5000);
  vi.stubGlobal('confirm', (text: string) => { log.push(['확인 창', text]); return agree; });
  vi.stubGlobal('fetch', async (url: string, init: { method: string; body: string }) => {
    log.push(['보냄', url, init.method, init.body]);
    const data = replies.one([{}, { message: '저장했습니다' }, { saved: false, message: '금액이 들어 있습니다' }, { edit: 3, added: 8 }]);
    const body = replies.number(4)
      ? { success: true, data: { applied: [1], failed: replies.one([[], [2]]), ...data } }
      : { success: false, error: '안 됩니다' };
    return new Response(JSON.stringify(body), { status: body.success ? 200 : 409, headers: { 'Content-Type': 'application/json' } });
  });
  oldFunctions('FOMS_BRAIN_VIEW', 'brain-view.js', 'brain-dom.js', 'brain-review-view.js', 'ds/ds-inbox-view.js',
    'ds/ds-inbox-plain.js', 'ds/ds-inbox-kit.js', 'ds/ds-inbox-merge.js', 'ds/ds-inbox-bundle.js',
    'ds/ds-inbox-linkpick.js', 'ds/ds-inbox-ask.js', 'ds/ds-inbox-group.js', 'ds/ds-inbox-card.js');
  const tableKit = oldFunctions('FOMS_DS_INBOX_TABLE', 'ds/ds-inbox-table.js');
  old = {
    table: tableKit,
    question: oldFunctions('FOMS_DS_INBOX_QUESTION', 'ds/ds-inbox-question.js'),
    phone: oldFunctions('FOMS_DS_INBOX_PHONE', 'ds/ds-inbox-phone.js'),
    act: oldFunctions('FOMS_DS_INBOX_ACT', 'ds/ds-inbox-act.js'),
  };
});

afterAll(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

const WORDS = ['합성 규칙', '월~토', '', 'abc', '김치 (', '토요일도 시공합니다', 'DEC-12 기준으로 안내합니다'];
const tick = (): Promise<void> => new Promise((done) => setTimeout(done, 0));
const settle = async (): Promise<void> => { for (let i = 0; i < 6; i += 1) await tick(); };

function field(pick: Picker): Record<string, unknown> {
  return { field: pick.one(['text', 'name', 'payload.pref_label']), label: pick.one([undefined, '내용']),
    before: pick.one([null, '', '옛 글', 3]), after: pick.one(['새 글', '긴 새 글 '.repeat(9), '', null]),
    editable: pick.one([undefined, true]) };
}

function about(pick: Picker): unknown {
  return pick.one([undefined, [], [{ key: 'k1', title: pick.one(WORDS), text: pick.one(WORDS), version: pick.one([1, null]),
    changed_since: pick.one([true, false, undefined]) }]]);
}

function change(pick: Picker): InboxChange {
  return {
    id: 1 + pick.number(500), op: pick.one(['create', 'update', 'update', 'link_add', 'link_remove', 'retire']),
    grade: pick.one(['A', 'B', undefined]), ai: pick.one([true, false]), action: pick.one([undefined, undefined, 'link_recheck']),
    proposer: pick.one([undefined, '홍길동']), reason: pick.one([undefined, '', '그렇게 들었습니다']),
    created_at: pick.one([undefined, '2030-01-02 09:00', new Date().toISOString().slice(0, 10) + ' 09:00']),
    evidence: pick.one([[], ['상담 메모']]), photos: [], about: about(pick),
    proof: pick.one([undefined, { from: 'x', text: '근거 글' }]),
    base_version: pick.one([undefined, null, 4]), base: pick.one([undefined, undefined, { changed: true, current: 6 }]),
    fields: Array.from({ length: pick.number(3) }, () => field(pick)), edit_extra: [],
    meaning: pick.one([undefined, '', '승인하면 바뀝니다']), sentence: pick.one([undefined, ...WORDS]),
    merge: pick.one([undefined, undefined, undefined, { keep_text: '남길 글', retire: [], moves: [] }]),
    bundle: pick.one([undefined, undefined, undefined, { said: '말씀', links: [], held: [] }]),
    link: pick.one([undefined, undefined, null, { kind: 'x', from: 'a', to: 'b', from_label: pick.one(WORDS), to_label: pick.one(WORDS) }]),
    choices: pick.one([undefined, [], [{ key: 'c1', label: '합성 제품', question: '맞습니까?' }]]),
    gates: pick.one([[], [{ name: 'dup', value: 'fail', text: '겹칩니다' }]]),
    confirm: pick.one([null, null, { field: 'text', value: '새 글' }, { field: 'evidence', value: '' }]),
    phone_ok: pick.one([true, false]), bulk_ok: true,
  } as unknown as InboxChange;
}

function inboxCard(pick: Picker): InboxCard {
  return {
    id: 1 + pick.number(900), key: 'k', name: pick.one(WORDS), title: pick.one([undefined, ...WORDS]),
    type: pick.one(['rule', 'conflict', 'option']), bin: pick.one(['content', 'rules', 'names', 'decide', 'decide', undefined]),
    brand: 'LAHOM', version: 2, exists: true, main: change(pick), attached: [],
    similar: pick.one([undefined, { count: 0 }, { count: 2 }]),
    group: pick.one([undefined, undefined, undefined, undefined, { id: 'g1', kind: 'applies_to', question: '맞습니까?', count: 1, ids: [1],
      rows: [{ n: 1, id: 1, name: '합성' }] }]),
    ask: pick.one([undefined, undefined, { question: '맞습니까?', yes: { act: 'apply', pick: null },
      no: { act: 'reject', pick: null }, unsure: pick.one([true, false]), chain: [], edit: null }]),
  } as unknown as InboxCard;
}

function shot(node: Element | null): string {
  if (!node) return '';
  const values = Array.from(node.querySelectorAll<HTMLInputElement>('input, textarea'))
    .map((one) => [one.value, one.checked, one.disabled]);
  return node.outerHTML + JSON.stringify(values);
}

/** 입력 칸 하나를 채우거나 체크한다. */
function fiddle(box: Element, pick: Picker): void {
  const inputs = Array.from(box.querySelectorAll<HTMLInputElement>('input, textarea'));
  if (!inputs.length) return;
  const input = pick.one(inputs);
  if (input.type === 'checkbox') input.checked = pick.one([true, false]);
  else input.value = pick.one(['', '  ', '고친 글', '합성 규칙', '새로 적은 한 줄']);
  input.dispatchEvent(new Event(input.type === 'checkbox' ? 'change' : 'input', { bubbles: true }));
}

describe('질문 카드', () => {
  async function run(kit: Old, seed: number): Promise<unknown[]> {
    const pick = new Picker(seed);
    const data = inboxCard(pick);
    replies = new Picker(seed * 3);
    log = [];
    document.body.textContent = '';
    const li = kit.build(data) as HTMLElement;
    document.body.appendChild(li);
    log.push(shot(li));
    const deps = {
      urls: { proposals: '/p' },
      findView: (id: unknown) => (String(data.main.id) === String(id) ? data.main : null),
      reload: async () => { log.push(['다시']); },
      done: (text: string) => { log.push(['알림', text]); },
    };
    for (let step = 0; step < 10; step += 1) {
      fiddle(li, pick);
      const buttons = Array.from(li.querySelectorAll<HTMLElement>('[data-ds-answer]'));
      const pressed = pick.one(buttons);
      await kit.answer(pressed, deps);
      if (pick.number(2)) await kit.answer(pressed, deps);  // 같은 글로 한 번 더 — 금액 알림 뒤 저장
      log.push(shot(li));
    }
    return log;
  }

  it('카드 · 답 누르기 · 보내는 본문이 같다', async () => {
    let sent = 0;
    let money = 0;
    for (let seed = 1; seed <= 300; seed += 1) {
      const mine = await run(question as unknown as Old, seed * 7919);
      expect(mine).toEqual(await run(old.question, seed * 7919));
      sent += mine.filter((one) => Array.isArray(one) && one[0] === '보냄').length;
      money += mine.filter((one) => Array.isArray(one) && String(one[3]).includes('money_ok')).length;
    }
    expect(sent).toBeGreaterThan(300);
    expect(money).toBeGreaterThan(5);
  }, 120000);

  it('적는 동안 멈추면 바뀌는 곳을 같게 다시 그린다', () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    for (let seed = 1; seed <= 200; seed += 1) {
      const data = inboxCard(new Picker(seed * 7919));
      const [mine, theirs] = [question.build(data), old.question.build(data) as HTMLElement];
      const shots = [mine, theirs].map((li) => {
        const pick = new Picker(seed);
        const seen: string[] = [];
        for (let step = 0; step < 4; step += 1) {
          fiddle(li, pick);
          vi.advanceTimersByTime(pick.one([10, 149, 150, 400]));
          seen.push(shot(li));
        }
        return seen;
      });
      expect(shots[0]).toEqual(shots[1]);
    }
    vi.useRealTimers();
  });
});

const PHONE_PAGE = '<section data-ds-inbox-phone><span data-ds-phone-count></span><ul data-ds-phone-list></ul>'
  + '<button data-ds-phone-more></button><button data-ds-phone-pc-toggle><span data-ds-phone-pc-title></span>'
  + '<span data-ds-phone-pc-sub></span></button><ul data-ds-phone-pc-list hidden></ul></section>';

describe('폰 화면', () => {
  async function run(kit: Old, seed: number): Promise<unknown[]> {
    const pick = new Picker(seed);
    const split = { phone: Array.from({ length: pick.number(6) }, () => inboxCard(pick)),
                    pc: Array.from({ length: pick.number(4) }, () => inboxCard(pick)) };
    const seen: unknown[] = [];
    document.body.innerHTML = PHONE_PAGE;
    const section = document.body.firstElementChild!;
    kit.watch();
    kit.render(split, ctx);
    await tick();
    seen.push(shot(section));
    for (let step = 0; step < 12; step += 1) {
      const move = pick.number(6);
      if (move === 0) {  // AI 업무 제안이 제 카드를 넣는다
        const item = document.createElement('li');
        item.setAttribute('data-ds-inbox-erp-card', '1');
        section.querySelector(pick.one(['[data-ds-phone-list]', '[data-ds-phone-pc-list]']))!.appendChild(item);
        await tick();
      } else if (move === 1) {
        kit.render(split, ctx);
        await tick();
      } else {
        const nodes = Array.from(section.querySelectorAll('button, p, div, li, input, .f-strong'));
        const spots = Array.from(section.querySelectorAll('[data-ds-phone-toggle], [data-ds-phone-more], [data-ds-phone-pc-toggle]'));
        seen.push(kit.onClick(pick.one(pick.number(2) && spots.length ? spots : nodes)));
      }
      seen.push(shot(section));
    }
    return seen;
  }

  it('그리기 · 더 보기 · 펼치기 · 남이 넣은 카드 세기가 같다', async () => {
    // 접기 상태는 모듈에 남으므로 새 코드와 옛 코드를 같은 씨앗 차례로 돌린다.
    let opened = 0;
    for (let seed = 1; seed <= 250; seed += 1) {
      const mine = await run(phone as unknown as Old, seed * 104729);
      expect(mine).toEqual(await run(old.phone, seed * 104729));
      opened += mine.filter((one) => one === true).length;
    }
    expect(opened).toBeGreaterThan(100);
  }, 120000);
});

describe('결정 보내기', () => {
  async function run(kit: Old, tableKit: Old, seed: number): Promise<unknown[]> {
    const pick = new Picker(seed);
    const cards = Array.from({ length: 1 + pick.number(3) }, (_, i) => {
      const one = inboxCard(pick);
      one.main.id = 10 + i;
      return one;
    });
    const rows = Array.from({ length: pick.one([0, 2, 3]) }, (_, i) => {
      const one = inboxCard(pick);
      one.main.id = 100 + i;
      one.main.op = 'update';
      one.main.fields = [{ field: 'payload.pref_label', label: '이름', before: '옛 이름', after: '새 이름' }] as never;
      one.group = undefined;
      return one;
    });
    replies = new Picker(seed * 3);
    log = [];
    agree = !!pick.number(4);
    document.body.innerHTML = '<div id="root"><ul data-ds-inbox-cards></ul></div>';
    const root = document.getElementById('root')!;
    const list = root.firstElementChild as HTMLElement;
    cards.forEach((one) => { list.appendChild((one.bin === 'decide' ? question.build(one) : card.build(one, ctx))); });
    const sheet = document.createElement('ul');
    tableKit.render(sheet, rows, 'names');
    Array.from(sheet.children).forEach((node) => list.appendChild(node));
    const all = cards.concat(rows);
    const deps = {
      urls: { proposals: '/p', bulk: '/p/bulk' }, root,
      findView: (id: unknown) => all.map((one) => one.main).find((view) => String(view.id) === String(id)) || null,
      reload: async () => { log.push(['다시']); },
      defer: (id: unknown) => { log.push(['미룸', id]); },
      status: (text: string, kind?: string) => { log.push(['알림', text, kind]); },
    };
    const handler = kit.create(deps);
    for (let step = 0; step < 14; step += 1) {
      fiddle(root, pick);
      const tables = Array.from(root.querySelectorAll<HTMLButtonElement>('[data-ds-table-apply]'));
      const buttons = Array.from(root.querySelectorAll<HTMLButtonElement>('[data-ds-act]'));
      const move = pick.number(8);
      if (move === 0 && tables.length) await handler.applyTable(tables[0]);
      else if (move === 1) await handler.bulk(document.createElement('button'), pick.one([[], [1, 2, 3]]));
      else if (buttons.length) {
        const pressed = pick.one(buttons);
        handler.onAct(pressed);
      }
      await settle();
      log.push(shot(root));
    }
    return log;
  }

  it('승인 · 고치기 · 거절 · 고르기 · 표 · 한꺼번에 승인이 같다', async () => {
    let sent = 0;
    const paths = new Set<string>();
    for (let seed = 1; seed <= 200; seed += 1) {
      const mine = await run(act as unknown as Old, table as unknown as Old, seed * 7919);
      expect(mine).toEqual(await run(old.act, old.table, seed * 7919));
      mine.forEach((one) => {
        if (!Array.isArray(one) || one[0] !== '보냄') return;
        sent += 1;
        paths.add(String(one[1]).replace(/\d+/, 'n'));
      });
    }
    expect(sent).toBeGreaterThan(200);
    expect(Array.from(paths).sort()).toEqual(['/p/bulk', '/p/n/apply', '/p/n/pick', '/p/n/reject', '/p/n/unsure']);
  }, 120000);
});
