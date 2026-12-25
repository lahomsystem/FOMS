/** 승인 대기의 질문 카드 답하기와 거절 · 고르기 — 화면 본체 없이 카드 하나를 그려 눌러 본다. */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as act from '../../../frontend/knowledge/inbox/act';
import * as card from '../../../frontend/knowledge/inbox/card';
import * as question from '../../../frontend/knowledge/inbox/question';
import type { InboxCard, InboxChange, InboxCtx } from '../../../frontend/knowledge/inbox/types';

const ACTIONS = [
  { name: 'apply', label: '승인', params: [] },
  { name: 'reject', label: '거절', params: [{ name: 'code', choices: [{ value: 'one_customer', label: '그 손님만' },
    { value: 'other', label: '기타' }] }] },
];
const ctx = { actions: ACTIONS, display: {}, isAdmin: false, urls: { itemBase: '/brain/item/' } } as unknown as InboxCtx;
const ANSWER_URL = '/api/brain/proposals/10/answer';

let posts: { url: string; body: Record<string, unknown> }[] = [];
let said: string[] = [];
let clock = 1000;
let askMoney = false;

beforeEach(() => {
  posts = [];
  said = [];
  clock = 1000;
  askMoney = false;
  document.body.textContent = '';
  vi.spyOn(window.performance, 'now').mockImplementation(() => clock);
  vi.stubGlobal('fetch', async (url: string, init: { body: string }) => {
    const body = JSON.parse(init.body);
    posts.push({ url, body });
    const data = askMoney && !body.money_ok ? { saved: false, message: '합성 금액 알림 한 줄' } : { saved: true };
    return new Response(JSON.stringify({ success: true, data }), { headers: { 'Content-Type': 'application/json' } });
  });
});

function change(more: Record<string, unknown>): InboxChange {
  return { id: 10, op: 'update', fields: [], evidence: [], photos: [], gates: [], confirm: null, reason: '',
           proposer: '홍길동', ...more } as unknown as InboxChange;
}

function inboxCard(main: InboxChange, more: Record<string, unknown> = {}): InboxCard {
  return { id: 'c1', name: '합성 문짝', type: 'conflict', main, attached: [], ...more } as unknown as InboxCard;
}

const ABOUT = [{ key: 'common/door', title: '여닫이 문짝', text: '옛 글', version: 3 }];

/** 질문 카드 하나를 그리고 답 누르기 도우미를 준다. */
function ask(about: unknown[], more: Record<string, unknown> = {}) {
  const data = inboxCard(change({ about, sentence: '다른 곳 글' }), more);
  const li = question.build(data);
  document.body.appendChild(li);
  const deps = { urls: { proposals: '/api/brain/proposals' }, findView: () => data.main,
                 reload: async () => undefined, done: (text: string) => { said.push(text); } };
  const press = (name: string) => question.answer(li.querySelector('[data-ds-answer="' + name + '"]')!, deps);
  const type = (name: string, value: string) => {
    li.querySelector<HTMLInputElement>('[data-ds-answer-text="' + name + '"]')!.value = value;
  };
  const labels = () => Array.from(li.querySelector('.f-actions')!.querySelectorAll('button')).map((b) => b.textContent!.trim());
  return { li, press, type, labels };
}

describe('질문 카드 답하기', () => {
  it('답 하나에 한 번 보내고, 본 시간을 싣는다', async () => {
    const one = ask(ABOUT);
    clock = 4200;
    await one.press('knowledge');
    expect(posts).toEqual([{ url: ANSWER_URL, body: { code: 'knowledge_right', view_ms: 3200 } }]);
    expect(said).toEqual(['회사 지식이 맞는 것으로 결정했습니다.']);
  });

  it('금액 알림은 한 번 보이고, 같은 글로 다시 누르면 저장한다', async () => {
    askMoney = true;
    const one = ask(ABOUT);
    const save = one.li.querySelector<HTMLButtonElement>('[data-ds-answer="outside-save"]')!;
    await one.press('outside');
    one.type('outside', '합성 손잡이는 12,345원');
    await one.press('outside-save');
    expect(one.li.querySelector('[data-ds-prop-status]')!.textContent).toBe('합성 금액 알림 한 줄');
    expect(save.disabled).toBe(false);
    one.type('outside', '합성 손잡이는 23,456원');  // 글을 바꾸면 다시 묻는다
    await one.press('outside-save');
    await one.press('outside-save');
    const base = { code: 'outside_right', view_ms: 0, base_version: 3 };
    expect(posts.map((p) => p.body)).toEqual([{ ...base, text: '합성 손잡이는 12,345원' },
      { ...base, text: '합성 손잡이는 23,456원' }, { ...base, text: '합성 손잡이는 23,456원', money_ok: true }]);
    expect(said).toEqual(['다른 곳의 내용이 맞는 것으로 결정했습니다.']);
  });

  it('이어진 지식이 없으면 왼쪽 · 오른쪽 없이 직접 쓰기만 있다', async () => {
    const title = '합성 천고 한도를 네 항목이 글로 되풀이한다 — 새 규격 항목 하나를 정본으로 두고 가리킨다(새 4).';
    const data = { title, name: title };
    const one = ask([], data);
    expect(one.labels()).toEqual(['맞는 말 직접 쓰기', '보류']);
    expect(one.li.querySelector('.fb-pair')).toBeNull();
    expect(one.li.textContent).not.toContain('왼쪽');
    const shown = one.li.querySelector('.f-strong')!.textContent!;
    expect(shown).not.toContain('정본');
    expect(shown).not.toContain('(새 4)');
    await one.press('direct');
    one.type('direct', '합성 맞는 말');
    await one.press('direct-save');
    expect(posts[0]!.body).toMatchObject({ code: 'outside_right', text: '합성 맞는 말' });
  });

  it('이어진 지식이 있으면 네 단추와 보류가 있고 두 칸을 나란히 보인다', () => {
    const one = ask([{ ...ABOUT[0], title: '배송 · 시공 기간' }]);
    expect(one.labels()).toEqual(['왼쪽이 맞음', '오른쪽이 맞음', '맞는 말 직접 쓰기', '둘 다 맞음', '보류']);
    expect(one.li.textContent).toContain("왼쪽: 회사 지식 '배송 · 시공 기간'");
  });
});

/** 지식 고침 · 연결 카드를 그리고 누르기에 잇는다. */
function acting(data: InboxCard) {
  const li = card.build(data, ctx);
  document.body.appendChild(li);
  const handler = act.create({
    urls: { proposals: '/api/brain/proposals' } as never, root: document.body, findView: () => data.main,
    reload: async () => undefined, defer: () => undefined, status: () => undefined,
  });
  const press = async (selector: string) => {
    handler.onAct(li.querySelector<HTMLElement>(selector)!);
    await new Promise((done) => setTimeout(done, 0));
  };
  return { li, press };
}

describe('거절과 고르기', () => {
  it('거절은 까닭 칩과 한 줄이 있어야 보낸다', async () => {
    const one = acting(inboxCard(change({}), { type: 'rule' }));
    const send = one.li.querySelector<HTMLButtonElement>('[data-ds-act="reject-send"]')!;
    const type = (value: string) => {
      const note = one.li.querySelector<HTMLInputElement>('[data-ds-reject-note]')!;
      note.value = value;
      note.dispatchEvent(new Event('input'));
    };
    await one.press('[data-ds-act="reject"]');
    expect(send.disabled).toBe(true);
    type('합성 손님 일');
    expect(send.disabled).toBe(true);  // 칩을 안 골랐다
    await one.press('[data-reject-code="one_customer"]');
    expect(posts).toEqual([]);  // 칩은 고르기만
    expect(send.disabled).toBe(false);
    type('가');
    expect(send.disabled).toBe(true);
    type('합성 그 손님만 따로 부탁');
    await one.press('[data-ds-act="reject-send"]');
    expect(posts).toEqual([{ url: '/api/brain/proposals/10/reject',
                             body: { code: 'one_customer', note: '합성 그 손님만 따로 부탁' } }]);
  });

  it('연결 카드에서 다른 곳을 고르면 /pick 을 한 번 보낸다', async () => {
    const link = { kind: 'applies_to', from: 'lahom/r', to: 'lahom/s', from_label: '합성 높이 추가비', to_label: '합성 슬라이딩장' };
    const main = change({ op: 'link_add', link, base_version: null,
                          choices: [{ key: 'lahom/w', label: '합성 여닫이장', type: 'product_line' }] });
    const one = acting(inboxCard(main, { type: 'rule', bin: 'rules' }));
    await one.press('[data-pick="other"]');
    expect(posts).toEqual([{ url: '/api/brain/proposals/10/pick',
                             body: { pick: 'other', base_version: null, to: 'lahom/w' } }]);
  });
});
