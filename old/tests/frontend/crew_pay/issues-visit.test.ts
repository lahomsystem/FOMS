/** 'AS 줄 확인' 창. 내역 창이 아직 없어 창을 여는 함수를 바로 부른다. */

import { describe, expect, it } from 'vitest';
import type { VisitTarget } from '../../../frontend/crew_pay/tab/parts';
import { press } from '../support/screen';
import { cut } from '../support/server';
import type { Reply } from '../support/server';
import { ALT, ENTRIES_API, OK, entriesIn, look, windowsSame, write } from './entries-support';
import type { Ways } from './entries-support';
import { SETTINGS_API, answer, settingsData } from './settings-support';
import { bad, fixToday } from './support';

fixToday();

const TARGET: VisitTarget = { day: '2026-11-05', orderId: 911, slot: '라마바' };

/** 옛 함수가 받던 이름으로 바꿔 부른다. */
function ways(target: VisitTarget): Ways {
  const { day, orderId, slot, worker, entryId } = target;
  return {
    old: (names, tab) => names.run('openAsConfirm', tab, { day, order_id: orderId, slot, who: worker, entryId }),
    now: async (tab) => {
      const { issuesPart } = await import('../../../frontend/crew_pay/tab/issues/part');
      tab.state.names = ['가나다', '라마바']; // 달을 받으면 채워지는 이름
      issuesPart(tab).confirmVisit(target);
    },
  };
}
const settings = (reply: Reply = answer()) => () => ({ [`GET ${SETTINGS_API}`]: reply });

describe('AS 줄 확인', () => {
  it.each([TARGET, { ...TARGET, worker: '산들' }, { ...TARGET, slot: '' }, { ...TARGET, entryId: 88 }, { ...TARGET, day: '2026-01-02' }])('%j', async (target) => {
    await windowsSame(ways(target), settings(), async (root) => {
      write(root, 'input[list]', target.worker || '가나다');
      await press(root, OK);
    });
  });

  it('항목을 고르면 항목으로, 직접 적으면 금액으로 정한다', async () => {
    const picked = await windowsSame(ways(TARGET), settings(), async (root) => {
      write(root, 'select', '1');
      await press(root, OK);
    });
    expect(entriesIn(picked)).toMatchObject([{ kind: 'AS_VISIT', worker_name: '라마바', slot_worker: '라마바', as_item_key: 'a2' }]);
    const typed = await windowsSame(ways({ ...TARGET, entryId: 5 }), settings(), async (root) => {
      write(root, 'select', 'own');
      const shown = look(root);
      write(root, 'input.s-ip-in--num', '25,000');
      await press(root, OK);
      return shown;
    });
    expect(entriesIn(typed)).toMatchObject([{ amount: 25000, replaces: 5 }]);
  });

  it.each(['', '-1', '많이', '0'])('금액을 %j 로 적는다', async (amount) => {
    await windowsSame(ways(TARGET), settings(), async (root) => {
      write(root, 'select', 'own');
      write(root, 'input.s-ip-in--num', amount);
      await press(root, OK);
    });
  });

  it('안 갔음은 0원으로 정하고, 이름이 비면 보내지 않는다', async () => {
    const same = await windowsSame(ways(TARGET), settings(), async (root) => {
      write(root, 'input[list]', '  ');
      await press(root, ALT);
      const empty = look(root);
      write(root, 'input[list]', ' 산들 ');
      await press(root, ALT);
      return empty;
    });
    expect(entriesIn(same)).toMatchObject([{ worker_name: '산들', absent: true, amount: 0 }]);
  });

  const failed: [string, Reply][] = [['거절', () => bad(403, '권한이 없습니다.')], ['끊김', () => cut], ['항목 없음', answer(settingsData({ price_versions: [] }))]];
  it.each(failed)('설정이 %s 이어도 금액은 적을 수 있다', async (_, reply) => {
    const same = await windowsSame(ways(TARGET), settings(reply), async (root) => {
      write(root, 'input.s-ip-in--num', '1000');
      await press(root, OK);
    });
    expect(entriesIn(same)).toMatchObject([{ amount: 1000 }]);
  });

  it.each([['거절', () => bad(409, '그사이 바뀌었습니다.')], ['끊김', () => cut]] as [string, Reply][])('저장 %s', async (_, reply) => {
    await windowsSame(ways(TARGET), () => ({ ...settings()(), [`POST ${ENTRIES_API}`]: reply }), (root) => press(root, OK));
  });
});
