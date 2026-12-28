import { describe, expect, it, vi } from 'vitest';

import { board, row, table } from './pieces';
import { cut, expectSame, json, type Stage } from './support';

const HINT = '<div id="as-timeline-hint">안내 <button type="button" class="as-timeline-hint__dismiss">×</button></div>';

describe('화면을 열 때', () => {
  it('시공자 이름을 받아 고를 목록을 채운다', async () => {
    const { log, screens } = await expectSame({ html: board(table(row())) });
    expect(log).toHaveLength(1);
    expect(screens[0]).toContain('이영희');
  });

  it('시공자 이름을 못 받아도 조용히 넘어간다', async () => {
    const { log } = await expectSame({ html: board(table(row())), answers: { 'GET /api/erp/shipment-settings': cut } });
    expect(log).toHaveLength(1);
    await expectSame({ html: board(table(row())), answers: { 'GET /api/erp/shipment-settings': json({ success: false }, 500) } });
  });

  it('찾아온 주문의 줄을 보이게 옮기고 잠시 칠한다', async () => {
    const { log } = await expectSame({ html: board(table(row(), row({ id: 8 }))), query: '?focus_order=8' }, async ({ keep, pass }) => {
      await pass(399);
      keep();
      await pass(1);
      keep();
      await pass(2499);
      keep();
      await pass(1);
    });
    expect(log.flat()).toContain('보이게 옮김');
  });

  it('줄이 없으면 카드로 옮긴다', async () => {
    const { log } = await expectSame({ html: board('<article class="erp-pro-order-card" data-order-id="8"></article>'), query: '?focus_order=8' }, async ({ pass, keep }) => {
      await pass(400);
      keep();
      await pass(2500);
    });
    expect(log.flat()).toContain('보이게 옮김');
  });

  it('찾아온 주문이 화면에 없으면 가만히 있는다', async () => {
    const { log } = await expectSame({ html: board(table(row())), query: '?focus_order=99' }, ({ pass }) => pass(3000));
    expect(log).toHaveLength(1);
  });

  it('안내를 닫으면 사라지고 다음에도 안 나온다', async () => {
    const cookies: boolean[] = [];
    const { screens } = await expectSame({ html: board(HINT) }, async ({ keep, press }) => {
      keep();
      await press('.as-timeline-hint__dismiss');
      cookies.push(document.cookie.includes('foms_as_timeline_hint_dismissed'));
    });
    expect(screens[0]).toContain('안내');
    expect(screens[1]).not.toContain('안내');
    expect(cookies).toEqual([true, true]);
  });

  it.each([
    ['쿠키', () => { document.cookie = 'foms_as_timeline_hint_dismissed=1; path=/'; }],
    ['저장소', () => { localStorage.setItem('foms_as_timeline_hint_dismissed', '1'); }],
  ])('%s에 닫았다고 적혀 있으면 안내를 지운다', async (_where, before) => {
    const { screens } = await expectSame({ html: board(HINT), before });
    expect(screens[0]).not.toContain('안내');
  });
});

describe('저장 알림 띠', () => {
  const answers = { 'POST /api/update_order_field': json({ success: true }) };
  const names = (log: unknown[]) => log.map((one) => (one as unknown[])[0]);
  const saveAndWait = async ({ put, pass, log }: Stage): Promise<void> => {
    await put('tr [data-field="as_visit_date"]', '2026-12-20', 'change');
    await pass(1999);
    expect(names(log())).toContain('알림');
    expect(names(log())).not.toContain('알림 닫기');
    await pass(1);
    expect(names(log())).toContain('알림 닫기');
  };

  it('2초 떠 있다가 닫힌다', async () => {
    await expectSame({ html: board(table(row())), answers }, saveAndWait);
  });

  it('부트스트랩이 이 스크립트보다 늦게 실려도 문서를 다 읽으면 쓸 수 있다', async () => {
    let arrive = (): void => undefined;
    const before = (): void => {
      const late: unknown = Reflect.get(globalThis, 'bootstrap');
      vi.stubGlobal('bootstrap', undefined);
      const reading = vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive');
      arrive = () => {
        vi.stubGlobal('bootstrap', late);
        reading.mockReturnValue('complete');
        document.dispatchEvent(new Event('DOMContentLoaded'));
      };
    };
    await expectSame({ html: board(table(row())), answers, before }, async (stage) => {
      arrive();
      await stage.settle();
      await saveAndWait(stage);
    });
  });
});
