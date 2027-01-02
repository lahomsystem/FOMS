/** 확인 끝 · 마감 · 마감 풀기 · 돈 드림이 보내는 요청과 확인 글이 옛것과 같은지 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { MONTH_API, bad, fixToday, good } from './support';
import type { Opened, Setup } from './support';
import { CHECKS, CLOSINGS, INQUIRIES, STATEMENTS, expectSame, monthReply, person } from './table-support';

fixToday();

const OK = '[data-settlement-ip-dok]';
const CANCEL = '[data-settlement-ip-dcancel]';
const box = (name: string): string => `input[data-settlement-ip-check="key-${name}"]`;
const PUT_CHECK = `PUT ${CHECKS}`;
const PEOPLE = [person('하늘'), person('나루', { checked: true, fingerprint: null })];
const PAID_PEOPLE = [
  person('하늘', { statement_id: 11, pay_after_advance: -5000 }),
  person('나루', { statement_id: 12, pay: null }),
  person('바다', { statement_id: 13, paid: true, paid_at: '2026-12-01T00:00:00' }),
  person('산들'),
];
const inquiry = (id: number, name: string, status = 'OPEN', at: string | null = '2026-12-01 10:00') =>
  ({ id, worker_key: `key-${name}`, status, created_at: at });
const refuse = (status: number, data: unknown, error = '막혔습니다.'): Reply => () => json({ success: false, data, error }, status);

/** 창에 보이는 글과 그 아래 안내. */
function shown({ root }: Opened): unknown {
  const text = (name: string): string | null => need(root, `[data-settlement-ip-${name}]`).textContent;
  return [need(root, '[data-settlement-ip-dbackdrop]').hidden, ...['dtitle', 'dsub', 'dbody', 'dmsg', 'dok', 'closemsg'].map(text)];
}

/** 마감 띠는 다른 조각이 그리므로 같은 단추를 직접 넣어 누른다. */
async function act({ root }: Opened, name: string, times = 1): Promise<void> {
  const button = document.createElement('button');
  button.setAttribute('data-settlement-ip-act', name);
  root.append(button);
  for (let time = 0; time < times; time += 1) button.click();
  await settled();
}

/** 표 아래 안내 글. */
const last = (seen: unknown): unknown => (seen as unknown[]).slice(-1)[0];

async function giveReason(opened: Opened, reason: string): Promise<void> {
  const field = need<HTMLTextAreaElement>(opened.root, '[data-settlement-ip-dbody] textarea');
  field.value = reason;
  field.dispatchEvent(new Event('input', { bubbles: true }));
  await press(opened.root, OK);
}

const FAILURES: [string, Reply][] = [
  ['400', () => bad(400, '달이 틀렸습니다.')],
  ['403', () => bad(403, null)],
  ['409', refuse(409, null)],
  ['끊김', () => cut],
  ['오류 화면', () => page(502)],
];

describe('확인 끝', () => {
  const setup = (reply: Reply, inquiries: Reply = () => good({ inquiries: [] })) => (): Setup => ({
    replies: { ...monthReply({ people: PEOPLE }), [PUT_CHECK]: reply, [`GET ${INQUIRIES}`]: inquiries },
  });
  const saved: Reply = () => good({});

  it('켜고 끈다', async () => {
    const { requests } = await expectSame(setup(saved), async (opened) => {
      await press(opened.root, box('하늘'));
      await press(opened.root, box('나루'));
      return shown(opened);
    });
    expect(requests.filter(({ method }) => method === 'PUT').map(({ body }) => body)).toEqual([
      { month: '2026-11', worker_key: 'key-하늘', checked: true, fingerprint: 'print-하늘' },
      { month: '2026-11', worker_key: 'key-나루', checked: false, fingerprint: '' },
    ]);
  });
  it.each([...FAILURES, ['내용이 바뀜', refuse(409, { fingerprint: 'new' })] as [string, Reply], ['지문이 든 400', refuse(400, { fingerprint: 'new' })] as [string, Reply]])(
    '거절되면 까닭을 보이고 다시 받는다: %s', async (_name, reply) => {
      const { seen, requests } = await expectSame(setup(reply), async (opened) => {
        await press(opened.root, box('하늘'));
        return shown(opened);
      });
      expect(last(seen)).not.toBe('');
      expect(requests.filter(({ path }) => path === MONTH_API)).toHaveLength(2);
    });
  it('겹쳐 누르고 답이 늦게 온다', () => {
    const waiting = [delayed(), delayed()];
    let turn = -1;
    return expectSame(() => {
      turn += 1;
      return setup(() => (waiting[turn] ?? delayed()).reply)();
    }, async ({ root }) => {
      await press(root, box('하늘'));
      need(root, box('하늘')).click();
      await settled();
      const disabled = need<HTMLInputElement>(root, box('하늘')).disabled;
      waiting[turn]?.send(good({}));
      return disabled;
    });
  });
  it('표에 없는 사람은 보내지 않는다', () => expectSame(setup(saved), async ({ root }) => {
    need(root, box('하늘')).setAttribute('data-settlement-ip-check', 'none');
    await press(root, '[data-settlement-ip-check="none"]');
  }));

  describe('답하지 않은 문의', () => {
    const asked: Reply = () => good({ inquiries: [inquiry(2, '하늘'), inquiry(1, '하늘', 'OPEN', null), inquiry(3, '하늘', 'DONE'), inquiry(4, '나루')] });
    it('한 번 더 묻고, 그래도 누르면 저장한다', async () => {
      const { seen, requests } = await expectSame(setup(saved, asked), async (opened) => {
        await press(opened.root, box('하늘'));
        const asking = [shown(opened), need<HTMLInputElement>(opened.root, box('하늘')).checked];
        await press(opened.root, OK);
        return [asking, shown(opened)];
      });
      expect(JSON.stringify(seen)).toContain('문의가 2건 있습니다');
      expect(requests.find(({ body }) => body)?.body).toMatchObject({ checked: true });
    });
    it('그만두면 보내지 않고, 곧바로 다시 누르면 문의를 다시 받지 않는다', async () => {
      const { requests } = await expectSame(setup(saved, asked), async (opened) => {
        for (let time = 0; time < 2; time += 1) {
          await press(opened.root, box('하늘'));
          await press(opened.root, CANCEL);
        }
        vi.setSystemTime(new Date('2026-12-20T10:00:05+09:00'));
        await press(opened.root, box('하늘'));
        vi.setSystemTime(new Date('2026-12-20T10:00:00+09:00'));
        return shown(opened);
      });
      expect(requests.filter(({ path }) => path === INQUIRIES)).toHaveLength(2);
      expect(requests.some(({ method }) => method === 'PUT')).toBe(false);
    });
    it('끌 때는 묻지 않는다', () => expectSame(setup(saved, asked), async (opened) => { await press(opened.root, box('나루')); return shown(opened); }));
    it.each([...FAILURES, ['빈 답', () => good(null)] as [string, Reply]])('문의를 못 받으면 묻지 않고 저장한다: %s', async (_name, reply) => {
      const { requests } = await expectSame(setup(saved, reply), async ({ root }) => press(root, box('하늘')));
      expect(requests.some(({ method }) => method === 'PUT')).toBe(true);
    });
    it('그래도 눌렀는데 거절된다', () => expectSame(setup(refuse(409, { fingerprint: 'new' }), asked), async (opened) => {
      await press(opened.root, box('하늘'));
      await press(opened.root, OK);
      return shown(opened);
    }));
  });
});

describe('마감', () => {
  const setup = (reply: Reply) => (): Setup => ({
    replies: { ...monthReply({ people: PEOPLE, summary: { checks: 3 } }), [`POST ${CLOSINGS}`]: reply },
  });
  it('묻지 않고 바로 마감한다', async () => {
    const { requests } = await expectSame(setup(() => good({})), async (opened) => {
      await act(opened, 'close', 2);
      return shown(opened);
    });
    expect(requests.filter(({ method }) => method === 'POST').map(({ body }) => body)).toEqual([{ month: '2026-11' }]);
  });
  const blocked = [{ code: 'CHECKS_LEFT', message: '남음' }, { code: 'NOT_CHECKED' }, { code: 'ODD', message: '서버 글' }];
  it.each([...FAILURES,
    ['막힌 까닭', refuse(409, { closing: { people: 5, checked: 2, blocked } })] as [string, Reply],
    ['까닭이 없음', refuse(409, { closing: { blocked: [] } })] as [string, Reply],
    ['빈 까닭', refuse(409, { closing: { blocked: [{ code: 'ODD' }] } })] as [string, Reply],
  ])('막히면 까닭을 보인다: %s', async (name, reply) => {
    const { seen } = await expectSame(setup(reply), async (opened) => { await act(opened, 'close'); return shown(opened); });
    if (name === '막힌 까닭') expect(last(seen)).toBe('확인 필요가 3건 남아 있습니다. 확인 끝이 안 된 기사님이 3명 있습니다. 서버 글');
  });
});

describe('마감 풀기', () => {
  it.each([['됨', () => good({})] as [string, Reply], ...FAILURES])('까닭을 적어 보낸다: %s', async (_name, reply) => {
    const { requests } = await expectSame(() => ({
      replies: { ...monthReply({ people: PAID_PEOPLE, closed: true }), [`POST ${CLOSINGS}/2026-11/reopen`]: reply },
    }), async (opened) => {
      await act(opened, 'reopen');
      const asking = shown(opened);
      await giveReason(opened, '   ');
      const empty = shown(opened);
      await giveReason(opened, ' 금액이 틀림 ');
      return [asking, empty, shown(opened)];
    });
    expect(requests.filter(({ method }) => method === 'POST')).toHaveLength(1);
  });
});

describe('돈 드림', () => {
  const paidOf = (id: number): string => `POST ${STATEMENTS}/${id}/paid`;
  const setup = (replies: Record<string, Reply>, people = PAID_PEOPLE) => (): Setup => ({
    isAdmin: true, replies: { ...monthReply({ people, closed: true }), ...replies },
  });
  const press1 = (name: string, what: string): string => `[data-settlement-ip-act="${what}"][data-settlement-ip-key="key-${name}"]`;

  it.each([['됨', () => good({})] as [string, Reply], ...FAILURES])('한 사람: %s', async (_name, reply) => {
    const { requests } = await expectSame(setup({ [paidOf(11)]: reply }), async (opened) => {
      await press(opened.root, press1('하늘', 'paid'));
      const asking = shown(opened);
      need(opened.root, OK).click();
      await press(opened.root, OK);
      return [asking, shown(opened)];
    });
    expect(requests.filter(({ method }) => method === 'POST')).toHaveLength(1);
  });
  it.each([['됨', () => good({})] as [string, Reply], ...FAILURES])('되돌리기: %s', async (_name, reply) => {
    const { requests } = await expectSame(setup({ [`${paidOf(13)}/undo`]: reply }), async (opened) => {
      await press(opened.root, press1('바다', 'paid-undo'));
      const asking = shown(opened);
      await giveReason(opened, '잘못 누름');
      return [asking, shown(opened)];
    });
    expect(requests.filter(({ method }) => method === 'POST').map(({ body }) => body)).toEqual([{ reason: '잘못 누름' }]);
  });
  const answers: Record<string, [Reply, Reply]> = {
    '모두 됨': [() => good({}), () => good({})],
    '앞사람만 안 됨': [() => bad(409, '이미 드렸습니다.'), () => good({})],
    '뒷사람만 안 됨': [() => good({}), () => cut],
    '모두 안 됨': [() => bad(400, '첫째'), () => bad(403, '둘째')],
  };
  it.each(Object.entries(answers))('남은 사람 모두: %s', async (_name, [first, second]) => {
    const { seen, requests } = await expectSame(setup({ [paidOf(11)]: first, [paidOf(12)]: second }), async (opened) => {
      await act(opened, 'paid-all');
      const asking = shown(opened);
      await press(opened.root, OK);
      return [asking, shown(opened)];
    });
    expect(JSON.stringify(seen)).toContain('2명 · 실지급액 합계 -5,000원');
    expect(requests.filter(({ method }) => method === 'POST').map(({ path }) => path)).toEqual([`${STATEMENTS}/11/paid`, `${STATEMENTS}/12/paid`]);
  });
  it('남은 사람이 없으면 창을 열지 않는다', () => expectSame(setup({}, [person('산들')]), async (opened) => {
    await act(opened, 'paid-all');
    return shown(opened);
  }));
  it('꺼진 단추와 모르는 일과 없는 사람은 아무 일도 하지 않는다', () => expectSame(setup({}), async (opened) => {
    for (const name of ['odd', 'paid', 'paid-undo']) await act(opened, name);
    const button = need<HTMLButtonElement>(opened.root, press1('하늘', 'paid'));
    button.disabled = true;
    button.dispatchEvent(new Event('click', { bubbles: true }));
    return shown(opened);
  }));
});
