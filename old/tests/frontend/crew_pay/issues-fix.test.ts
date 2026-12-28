/** 확인 필요 카드에서 자수 · AS 금액 · 거리를 넣고, 창을 열어 고치기. */

import { describe, expect, it } from 'vitest';
import { cut, delayed } from '../support/server';
import type { Reply } from '../support/server';
import { press } from '../support/screen';
import { OK, write } from './entries-support';
import { ENTRIES_API, busyMonth, calm, click, endText, fill, issue, issuesSame, kind, look, sentTo, withKinds } from './issues-support';
import { bad, fixToday, good } from './support';
import { person } from './table-support';

fixToday();

const REFRESH = '/api/installer-pay/distances/refresh';
const MANUAL = '/api/installer-pay/distances/manual';
const REFUSALS: [string, Reply][] = [['400', () => bad(400, '품목이 바뀌었습니다.')], ['403', () => bad(403, null)], ['409', () => bad(409, '그사이 바뀌었습니다.')], ['끊김', () => cut]];

/** 창의 까닭 칸. */
const REASON = 'textarea, input.s-ip-in--wide';

async function confirmReason(root: HTMLElement, reason: string): Promise<unknown> {
  const opened = look(root);
  await press(root, OK);
  const empty = look(root);
  write(root, REASON, reason);
  await press(root, OK);
  await calm();
  return [opened, empty];
}

describe('자수 0', () => {
  const zero = (extra: object = {}): unknown[] => [kind('ZERO_UNITS', [issue({ item_units: 0, ...extra })])];

  it.each(['2.4', '3', '0', '-1', '', '둘', '1,2'])('자수 %j', async (units) => {
    await issuesSame(withKinds(() => zero()), async ({ root }) => {
      fill(root, '자수 넣기', units);
      await click(root, '자수 넣기');
      const noRate = look(root);
      fill(root, '1자 단가 고르기', '45000');
      await click(root, '자수 넣기', { times: 2 });
      return noRate;
    });
  });

  it('시공자가 비면 그 현장에 간 두 분에게 차례로 넣는다', async () => {
    const same = await issuesSame(withKinds(() => zero({ worker: '' })), async ({ root }) => {
      fill(root, '자수 넣기', '2.4');
      fill(root, '1자 단가 고르기', '30000');
      await click(root, '자수 넣기');
    });
    expect(sentTo(same, ENTRIES_API)).toMatchObject([
      { worker_name: '가나다', override_rate: 30000, reason: '확인 필요 화면에서 자수 0을 2.4자로 넣음' }, { worker_name: '라마바' }]);
  });

  it('누가 갔는지 모르면 알린다', async () => {
    const same = await issuesSame(withKinds(() => zero({ worker: null, order_id: 999 })), async ({ root }) => {
      fill(root, '자수 넣기', '2');
      fill(root, '1자 단가 고르기', '0');
      await click(root, '자수 넣기');
    });
    expect(sentTo(same, ENTRIES_API)).toEqual([]);
  });

  it.each(REFUSALS)('거절 %s', async (_, reply) => {
    await issuesSame(withKinds(() => zero({ worker: '', item_units: null }), () => ({ [`POST ${ENTRIES_API}`]: reply })), async ({ root }) => {
      fill(root, '자수 넣기', '2');
      fill(root, '1자 단가 고르기', '45000');
      await click(root, '자수 넣기');
    });
  });

  it('저장하는 동안 단추를 잠근다', async () => {
    let wait = delayed();
    const same = await issuesSame(withKinds(() => zero(), () => {
      wait = delayed();
      return { [`POST ${ENTRIES_API}`]: () => wait.reply };
    }), async ({ root }) => {
      fill(root, '자수 넣기', '2');
      fill(root, '1자 단가 고르기', '45000');
      await click(root, '자수 넣기');
      const waiting = look(root);
      wait.send(good({ id: 1 }));
      return waiting;
    });
    expect(endText(same)).toContain('자수 2자를 넣었습니다');
  });
});

describe('시공비 없음 확정', () => {
  it.each([['ZERO_UNITS', { item_units: 0 }], ['NO_WORKER', { worker: '', item_name: null }]])('%s', async (code, extra) => {
    const same = await issuesSame(withKinds(() => [kind(code, [issue(extra)])]), async ({ root }) => {
      await click(root, '시공비 없음 확정');
      return confirmReason(root, '서비스 품목');
    });
    expect(sentTo(same, ENTRIES_API)).toMatchObject([{ kind: 'DISMISS', issue_kind: code, reason: '서비스 품목' }]);
    expect(endText(same)).toContain('시공비 없음으로 확정했습니다');
  });

  it.each(REFUSALS)('거절 %s 이면 카드는 그대로다', async (_, reply) => {
    await issuesSame(withKinds(() => [kind('ZERO_UNITS')], () => ({ [`POST ${ENTRIES_API}`]: reply })), async ({ root }) => {
      await click(root, '시공비 없음 확정');
      return confirmReason(root, '서비스 품목');
    });
  });
});

describe('AS 확인', () => {
  const visit = (extra: object = {}): unknown[] => [kind('AS_CHECK', [issue({ order_id: 911, item_ref: null, item_units: null, ...extra })])];

  it.each([['0', null], ['1', null], ['0', '20000'], ['', '15,000'], ['', '0'], ['', ''], ['', '-3'], ['0', '']])('항목 %j, 금액 %j', async (item, amount) => {
    await issuesSame(withKinds(() => visit()), async ({ root }) => {
      fill(root, 'AS 항목 고르기', item);
      const picked = look(root);
      if (amount !== null) fill(root, 'AS 금액 직접 넣기', amount);
      await click(root, '금액 정하기', { times: 2 });
      return picked;
    });
  });

  it.each([{}, { worker: '' }, { worker: '', order_id: 912 }, { entry_id: 41 }])('안 갔음 %j', async (extra) => {
    await issuesSame(withKinds(() => visit(extra)), ({ root }) => click(root, '안 갔음'));
  });

  it('일정표와 다른 기사님이 갔으면 그 이름으로 넣는다', async () => {
    const same = await issuesSame(withKinds(() => visit()), async ({ root }) => {
      fill(root, '실제로 간 기사님', '   ');
      await click(root, '안 갔음');
      const empty = look(root);
      fill(root, '실제로 간 기사님', ' 산들 ');
      fill(root, 'AS 항목 고르기', '0');
      await click(root, '금액 정하기');
      return empty;
    });
    expect(sentTo(same, ENTRIES_API)).toMatchObject([{ worker_name: '산들', slot_worker: '라마바', as_item_key: 'a1' }]);
  });

  it.each(REFUSALS)('거절 %s', async (_, reply) => {
    await issuesSame(withKinds(() => visit(), () => ({ [`POST ${ENTRIES_API}`]: reply })), ({ root }) => click(root, '안 갔음'));
  });
});

describe('거리', () => {
  const far = (extra: object = {}): unknown[] => [kind('NO_DISTANCE', [issue({ order_id: null, item_ref: null, ...extra })])];

  it.each([{ ok: [902, 903] }, { route_fail: [902], ok: [903] }, { later: [902], ok: [903] }, { later: [902] }, {}, null])('다시 잰 결과 %j', async (measured) => {
    const same = await issuesSame(withKinds(() => far(), () => ({ [`POST ${REFRESH}`]: () => good(measured && { measured }) })), ({ root }) => click(root, '다시 재기', { times: 2 }));
    expect(sentTo(same, REFRESH)).toEqual([{ order_ids: [902, 903] }]);
  });

  it.each([{ order_id: 901 }, { order_id: 999, day: '2026-11-30' }, { worker: '라마바' }, { worker: '' }, { day: '2026-11-30' }])('잴 현장 %j', async (extra) => {
    await issuesSame(withKinds(() => far(extra), () => ({ [`POST ${REFRESH}`]: () => good({ measured: {} }) })), ({ root }) => click(root, '다시 재기'));
  });

  it.each(REFUSALS)('다시 재기 거절 %s', async (_, reply) => {
    await issuesSame(withKinds(() => far(), () => ({ [`POST ${REFRESH}`]: reply })), ({ root }) => click(root, '다시 재기'));
  });

  it.each([['12.5', ''], ['12', '30'], ['', ''], ['12', '멀다'], ['0', '-1']])('km 를 %j, %j 로 직접 넣는다', async (first, second) => {
    await issuesSame(withKinds(() => far(), () => ({ [`POST ${MANUAL}`]: () => good({}) })), async ({ root }) => {
      await click(root, 'km 직접 넣기');
      write(root, 'input.s-ip-in--num', first, 0);
      write(root, 'input.s-ip-in--num', second, 1);
      return confirmReason(root, '지도에서 쟀음');
    });
  });

  it('현장을 못 찾은 날의 창', async () => {
    await issuesSame(withKinds(() => far({ day: '2026-11-30', worker: '' })), async ({ root }) => {
      await click(root, 'km 직접 넣기');
      return confirmReason(root, '모름');
    });
  });

  it('두 곳 가운데 뒤가 거절되면 알린다', async () => {
    const reply: Reply = ({ body }) => (body as { order_id: number }).order_id === 902 ? good({}) : bad(400, '거리가 너무 멉니다.');
    const same = await issuesSame(withKinds(() => far(), () => ({ [`POST ${MANUAL}`]: reply })), async ({ root }) => {
      await click(root, 'km 직접 넣기');
      write(root, 'input.s-ip-in--num', '10', 0);
      write(root, 'input.s-ip-in--num', '9999', 1);
      return confirmReason(root, '지도에서 쟀음');
    });
    expect(sentTo(same, MANUAL)).toHaveLength(2);
  });
});

describe('창을 여는 고치기', () => {
  it('짝 잃은 고침을 지운다', async () => {
    const path = `${ENTRIES_API}/63/void`;
    const same = await issuesSame(withKinds(() => [kind('ORPHAN_OVERRIDE', [issue({ entry_id: 63 })])], () => ({ [`POST ${path}`]: () => good({}) })), async ({ root }) => {
      await click(root, '고친 것 지우기');
      return confirmReason(root, '품목 바뀜');
    });
    expect(sentTo(same, path)).toEqual([{ reason: '품목 바뀜' }]);
  });

  it('지급 방식은 설정을 열어 정한다', async () => {
    const same = await issuesSame(withKinds(() => [kind('NO_TAX_TYPE')]), ({ root }) => click(root, '지급 방식 정하기'));
    expect(endText(same)).toBe('');
  });

  it.each([['NO_RATE', '고치기'], ['NOT_INSTALL', '고치기'], ['FILL_HELD', '채움 고치기'], ['FREIGHT_HELD', '운임 고치기'], ['NO_REGION', '운임 고치기']])('%s 은 고치기 창을 연다', async (code, text) => {
    const same = await issuesSame(withKinds(() => [kind(code)]), async ({ root }) => {
      await click(root, text);
      const opened = look(root);
      write(root, 'input[type=text]', '33000', 0);
      write(root, REASON, '현장에서 정함');
      await press(root, OK);
      await calm();
      return opened;
    });
    expect(sentTo(same, ENTRIES_API)).toHaveLength(1);
  });

  it.each(['NO_RATE', 'FILL_HELD', 'NO_REGION'])('거르기로 안 보이는 사람의 %s 은 푸는 법을 적는다', async (code) => {
    const same = await issuesSame(withKinds(() => [kind(code)], undefined, () => busyMonth({ people: [person('마바사')] })));
    expect(endText(same)).not.toContain('운임 고치기');
  });
});

