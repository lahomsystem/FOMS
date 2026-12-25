/** 네이버 창에서 누르고 고르는 일이 옛 화면과 같은지 본다. */

import { describe, expect, test, vi } from 'vitest';
import { addon, couponView, items, loose, main, plain, twice } from './samples';
import { same } from './twin';
import type { Side } from './twin';

const PANE = '#erpNaverDockPane';
const FILL_ALL = `${PANE} [data-naver-dock-fill-all]`;
const chip = (target: string) => `${PANE} [data-naver-dock-target="${target}"]`;
const check = (linkId: number) => `${PANE} [data-naver-dock-check="${linkId}"]`;
const requests = (log: string[]) => log.filter((line) => line.startsWith('요청'));

describe('값 넣기', () => {
  const press = (selector: string) => async (side: Side): Promise<void> => {
    await side.click(selector);
    await side.wait(1100);
    await side.wait(200);
    await side.wait(1000);
  };

  test.each(['product_name', 'color', 'handle', 'spec_width'])('%s 단추 하나', async (target) => {
    const log = await same({ payload: plain, items: items({}) }, press(chip(target)));
    expect(log.some((line) => line.startsWith('복사'))).toBe(true);
    expect(log.some((line) => line.startsWith('물음'))).toBe(false);
  });

  test('적힌 값이 있으면 묻고, 취소하면 그대로 둔다', async () => {
    for (const confirms of [[true], [false]]) {
      const log = await same({ payload: plain, items: items({ color: ' 검정 ' }), confirms }, press(chip('color')));
      expect(log.join()).toContain('지금 값: 검정');
    }
  });

  test('규격 줄이 여럿이면 빈칸이어도 묻는다', async () => {
    for (const confirms of [[true], [false]]) {
      const log = await same({ payload: plain, items: items({ specs: 2 }), confirms }, press(chip('spec_width')));
      expect(log.join()).toContain('규격 행이 2개입니다');
    }
  });

  test('넣을 제품이나 칸이 없으면 복사만 한다', async () => {
    await same({ payload: plain }, press(chip('color')));
    await same({ payload: plain, items: items({ specs: 0 }) }, press(chip('spec_width')));
    await same({ payload: plain, items: items({}) }, press(`${PANE} [data-naver-dock-copy="1500"]`));
    await same({ payload: { ...plain, shipping_memo: '메모', recipient_tel2: '1' } }, press(`${PANE} .naver-dock-memo button`));
  });

  test('마지막에 만진 제품에 넣고, 가려졌으면 펼친 제품이나 보이는 제품에 넣는다', async () => {
    const hidden = 'erp-item-row--md-hidden';
    const rows = [
      items({}, {}, {}),
      items({ className: hidden }, {}, { className: 'is-open' }),
      items({ className: hidden }, { className: hidden }, {}),
      items({ className: hidden }, { className: hidden }, { className: hidden }),
      items({ className: `${hidden} is-open` }, {}, {}),
      items({ index: '' }, { index: ' ' }, { index: '둘' }),
    ];
    for (const one of rows) {
      await same({ payload: plain, items: one }, async (side) => {
        await side.click(chip('color'));
        await side.focus('#color-0');
        await side.click(chip('handle'));
        await side.focus('#color-2');
        await side.focus('#chip');
        await side.click(chip('product_name'));
        await side.click(FILL_ALL);
      });
    }
  });

  test('한 번에 넣을 때는 적힌 칸만 묶어서 묻는다', async () => {
    for (const confirms of [[true], [false]]) {
      const log = await same({ payload: plain, items: items({ color: '검정', name: '옛 이름', specs: 2 }), confirms }, press(FILL_ALL));
      expect(log.filter((line) => line.startsWith('물음'))).toHaveLength(1);
    }
    await same({ payload: plain, items: items({}) }, press(FILL_ALL));
  });

  test('한 번에 넣을 것이나 칸이 없으면 까닭을 말한다', async () => {
    const noTarget = { ...plain, rows: [{ ...main, copy_chips: null, copies: ['흰색'], width_unit_mm: null }] };
    await same({ payload: noTarget, items: items({}) }, press(FILL_ALL));
    await same({ payload: plain }, press(FILL_ALL));
    await same({ payload: plain, items: '<div class="erp-item-row"></div>' }, press(FILL_ALL));
    const allFilled = { ...plain, rows: [{ ...main, width_unit_mm: null, copy_chips: [{ value: '흰색', target: 'color' }] }] };
    await same({ payload: allFilled, items: items({ color: '검정' }), confirms: [false] }, press(FILL_ALL));
  });

  test('한 칸에 넣을 값이 둘이면 먼저 나온 것만 넣고 빈 값은 넣지 않는다', async () => {
    const both = { ...plain, rows: [{ ...main, copy_chips: [
      { value: '', target: 'handle' }, { value: '흰색', target: 'color' }, { value: '회색', target: 'color' }, { value: '은색', target: 'handle' }, { value: '값', target: 'other' }] }] };
    await same({ payload: both, items: items({}) }, press(FILL_ALL));
  });

  test('본품이 둘이면 한 번에 넣지 못한다', async () => {
    const log = await same({ payload: twice, items: items({}) }, press(FILL_ALL));
    expect(log).toEqual([]);
  });
});

describe('저장', () => {
  test('반영 표시는 두 창에 함께 켜진다', async () => {
    const log = await same({ payload: plain }, async (side) => {
      await side.check(check(11), true);
      await side.check('#erpNaverDockDrawer [data-naver-dock-check="12"]', true);
      await side.check(check(11), false);
    });
    expect(requests(log)).toHaveLength(3);
  });

  test('저장하지 못하면 앞의 값으로 되돌린다', async () => {
    for (const answer of ['cut', { success: false, error: '권한이 없습니다' }, {}] as const) {
      await same({ payload: plain, answers: [answer] }, async (side) => {
        await side.check(check(11), true);
        await side.fill(`${PANE} [data-naver-dock-assign]`, 'COMMON');
      });
    }
  });

  test('본품을 바꾸면 묶음과 합계가 다시 그려진다', async () => {
    const payload = { ...plain, rows: [main, addon, loose] };
    const log = await same({ payload }, async (side) => {
      await side.fill(`${PANE} [data-naver-dock-assign="13"]`, 'P1');
      await side.fill(`${PANE} [data-naver-dock-assign="12"]`, 'COMMON');
      await side.fill(`${PANE} [data-naver-dock-assign="13"]`, '');
    });
    expect(requests(log)[2]).toContain('{"assigned_main":null}');
  });

  test('줄의 아무 데나 눌러도 표시되고, 글자를 고르는 중이면 그대로다', async () => {
    const log = await same({ payload: plain }, async (side) => {
      await side.click(`${PANE} [data-naver-dock-row="11"] .naver-dock-src`);
      await side.click(`${PANE} [data-naver-dock-row="12"] select`);
      side.select('고른 글');
      await side.click(`${PANE} [data-naver-dock-row="12"] .naver-dock-src`);
    });
    expect(requests(log)).toHaveLength(1);
  });

  const ready = { ...plain, rows: [{ ...main, checked: true }, { ...addon, checked: true }, { ...addon, link_id: 15, checked: true, reviewed: true }] };
  const DONE = `${PANE} [data-naver-dock-done]`;

  test('확인 완료는 아직 확인하지 않은 줄만 차례로 저장한다', async () => {
    const log = await same({ payload: ready }, async (side) => { await side.click(DONE); await side.click(DONE); });
    expect(requests(log).map((line) => line.split(' ')[2])).toEqual(['/admin/naver-ingest/11/review', '/admin/naver-ingest/12/review']);
  });

  test('저장하는 동안 다시 눌러도 한 번만 저장한다', async () => {
    const log = await same({ payload: ready }, async (side) => {
      document.querySelector(DONE)?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await Promise.resolve();
      side.snap('누른 바로 뒤');
      document.querySelector('#erpNaverDockDrawer [data-naver-dock-done]')?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await side.wait(1);
    });
    expect(requests(log)).toHaveLength(2);
  });

  test('확인 완료가 도중에 끊기면 남은 줄부터 다시 저장한다', async () => {
    for (const answers of [[{ success: true }, 'cut', { success: true }], [{ success: false }, { success: true }]] as (object | 'cut')[][]) {
      const log = await same({ payload: ready, answers }, async (side) => { await side.click(DONE); await side.click(DONE); });
      expect(requests(log)).toHaveLength(3);
    }
  });

  test('다 반영하지 않았으면 확인 완료를 누르지 못한다', async () => {
    expect(await same({ payload: plain }, async (side) => { await side.click(DONE); })).toEqual([]);
  });
});

describe('자리', () => {
  test('너비와 계산기에 따라 옆에 붙거나 서랍이 된다', async () => {
    await same({ payload: plain, width: 1399 }, async (side) => {
      await side.click('#erpNaverDockFab');
      await side.resize(1400);
      await side.split(true);
      await side.click('#chip');
      await side.split(false);
      await side.resize(1000);
    });
  });

  test('서랍은 닫기와 Esc 로 닫힌다', async () => {
    await same({ payload: plain }, async (side) => {
      await side.click('#chip');
      await side.click('[data-naver-dock-close]');
      await side.click('#erpNaverDockFab span');
      await side.key('Enter');
      await side.key('Escape');
    });
  });

  test('네이버 주문이 아니어도 서랍 단추에서 멈추지 않는다', async () => {
    await same({ payload: null }, async (side) => { await side.click('#chip'); await side.key('Escape'); });
  });
});

describe('화면 갈아 끼우기', () => {
  test.each(['erpNaverDockDrawer', 'erpNaverDockFab', 'erp-coupon-box', 'erp-coupon-line', 'erp-coupon-icon', 'naver-origin-data', 'form'])('%s 이 없는 화면에서도 멈추지 않는다', async (missing) => {
    await same({ payload: { ...plain, coupon_view: couponView }, isLate: true }, async (side) => {
      await side.arrive({ payload: { ...plain, coupon_view: couponView }, without: missing, width: 1500 });
      await side.resize(1000);
      await side.key('Escape');
    });
  });

  test('넣은 칸이 바뀌었다고 주문 화면에도 알린다', async () => {
    const heard: string[] = [];
    const listen = (event: Event): void => { heard.push(`${event.type} ${(event.target as Element).id}`); };
    window.addEventListener('input', listen);
    window.addEventListener('change', listen);
    await same({ payload: plain, items: items({}) }, async (side) => { await side.click(chip('color')); });
    window.removeEventListener('input', listen);
    window.removeEventListener('change', listen);
    expect(heard).toEqual(['input color-0', 'change color-0', 'input color-0', 'change color-0']);
  });

  test('나중에 온 주문도 그리고, 떠났다 오면 새 주문을 그린다', async () => {
    const next = { ...twice, coupon_view: { tone: 'naver', line: '쿠폰' } };
    const log = await same({ payload: plain, isLate: true }, async (side) => {
      await side.click('body');
      await side.arrive({ payload: plain, width: 1500 });
      await side.check(check(11), true);
      await side.leave();
      await side.arrive({ payload: next, items: items({}) });
      await side.click('#erp-coupon-icon');
      await side.check(check(21), true);
      await side.arrive({ payload: null });
      await side.key('Escape');
    });
    expect(requests(log)).toHaveLength(2);
  });

  test('스크립트가 다시 돌아도 한 번만 저장한다', async () => {
    let reruns = 0;
    const log = await same({ payload: plain }, async (side) => {
      if (Reflect.get(window, 'fomsHub')) {
        vi.resetModules();
        await import('../../../frontend/naver_dock/main');
        reruns += 1;
      }
      await side.check(check(11), true);
    });
    expect(reruns).toBe(1);
    expect(requests(log)).toHaveLength(1);
  });

  test('옛 스크립트가 돌던 탭이면 한 번 새로 읽는다', async () => {
    const reload = vi.fn();
    vi.stubGlobal('location', { reload });
    vi.stubGlobal('__fomsNaverDockMounted', true);
    document.body.innerHTML = '<div id="erpNaverDockPane"><div class="erp-naver-dock-mount"></div></div>';
    vi.resetModules();
    await import('../../../frontend/naver_dock/main');
    expect(reload).toHaveBeenCalledOnce();
    vi.unstubAllGlobals();
    Reflect.deleteProperty(window, 'fomsHub');
  });
});
