/** 목록에서 주문을 고르는 일과 묶음 막대. */
import { expect, it } from 'vitest';
import { offer } from '../../../frontend/shell/hub';
import { need, textOf } from '../support/screen';
import { PICK_NONE, same, type Tab } from './dashboard-screen';

const box = (id: number): string => `.order-checkbox[value="${id}"]`;

/** 막대가 보이면 적힌 수를, 감췄으면 null 을 준다. */
function bar({ main }: Tab): string | null {
  const classes = need(main, '#batch-action-bar').classList;
  expect(classes.contains('d-flex')).toBe(!classes.contains('d-none'));
  return classes.contains('d-flex') ? textOf(main, '#selected-count') : null;
}

const picked = ({ main }: Tab): string[] => Array.from(main.querySelectorAll<HTMLInputElement>('.order-checkbox:checked'), (one) => one.value);
const allBox = ({ main }: Tab): boolean => need<HTMLInputElement>(main, '#select-all').checked;

it('하나씩 고르면 막대에 고른 수가 보이고, 모두 풀면 막대가 사라진다', async () => {
  await same((tab) => {
    expect(bar(tab)).toBeNull();
    tab.check(box(1));
    expect(bar(tab)).toBe('1');
    tab.check(box(3));
    expect(bar(tab)).toBe('2');
    tab.check(box(1), false);
    expect(bar(tab)).toBe('1');
    tab.check(box(3), false);
    expect(bar(tab)).toBeNull();
  });
});

it('모두 고르기를 켜면 모든 주문이, 끄면 아무것도 골라지지 않는다', async () => {
  await same((tab) => {
    tab.click('#select-all');
    expect([picked(tab), bar(tab), allBox(tab)]).toEqual([['1', '2', '3'], '3', true]);
    tab.click('#select-all');
    expect([picked(tab), bar(tab), allBox(tab)]).toEqual([[], null, false]);
  });
});

it('모두 고른 뒤 하나를 풀어도 모두 고르기 칸은 켜져 있고, 마지막 하나를 풀면 꺼진다', async () => {
  await same((tab) => {
    tab.click('#select-all');
    tab.check(box(1), false);
    tab.check(box(2), false);
    expect([bar(tab), allBox(tab)]).toEqual(['1', true]);
    tab.check(box(3), false);
    expect([bar(tab), allBox(tab)]).toEqual([null, false]);
  });
});

it('선택 해제를 누르면 고른 것과 모두 고르기 칸이 함께 꺼진다', async () => {
  await same((tab) => {
    tab.click('#select-all');
    tab.click(PICK_NONE);
    expect([picked(tab), bar(tab), allBox(tab)]).toEqual([[], null, false]);
  });
});

it.each(['#batch-action-bar', '#selected-count'])('%s 자리가 없는 화면에서도 고르고 풀 수 있다', async (selector) => {
  await same((tab) => {
    tab.click('#select-all');
    expect(picked(tab)).toEqual(['1', '2', '3']);
    tab.check(box(1), false);
    tab.check(box(2), false);
    tab.check(box(3), false);
    // 막대가 없으면 모두 고르기 칸도 그대로 둔다.
    expect(allBox(tab)).toBe(true);
    (window as unknown as { clearAllSelections(): void }).clearAllSelections();
    expect(allBox(tab)).toBe(false);
  }, { before: (main) => { need(main, selector).removeAttribute('id'); } });
});

it('모두 고르기 칸이 없는 화면에서도 선택 해제가 된다', async () => {
  await same((tab) => {
    tab.check(box(2));
    tab.click(PICK_NONE);
    expect([picked(tab), bar(tab)]).toEqual([[], null]);
  }, { before: (main) => { need(main, '#select-all').remove(); } });
});

it('막대는 주문의 고르는 칸이 바뀔 때만 다시 센다. 다른 칸이 바뀐 것은 모른다', async () => {
  const { log } = await same((tab) => {
    offer('updateBatchBar', () => { tab.log.push('막대 다시 셈'); }, { forOldScripts: true });
    document.addEventListener('submit', (event) => { event.preventDefault(); }, { once: true });
    need(tab.main, 'input[name="q"]').dispatchEvent(new Event('change', { bubbles: true }));
    need(tab.main, '#select-all').dispatchEvent(new Event('change', { bubbles: true }));
    expect(tab.log).toEqual([]);
    tab.click(box(1));
  });
  expect(log).toEqual(['막대 다시 셈']);
});
