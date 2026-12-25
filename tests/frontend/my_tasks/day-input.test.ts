import { beforeEach, expect, it, vi } from 'vitest';

const PC = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0';
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)';

const nextTurn = () => new Promise((resolve) => { setTimeout(resolve, 0); });

/** 어느 기기인지는 파일을 불러올 때 정해지므로 시험마다 새로 불러온다. 문서에 건 것은 앞 시험 것과 섞이지 않게 문서째 바꾼다. */
async function open(agent: string) {
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(agent);
  vi.spyOn(document, 'hasFocus').mockReturnValue(true);
  const { watchDays } = await import('../../../frontend/my_tasks/actions/day-input');
  const picked: string[] = [];
  document.body.innerHTML = '<input type="date" data-mytask-date><button></button>';
  const input = document.querySelector('input') as HTMLInputElement;
  watchDays((field) => { if (field === input) picked.push(field.value); });
  input.focus();
  const set = (value: string) => {
    input.value = value;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  };
  const key = (name: string) => input.dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
  const leave = async () => {
    input.blur();
    await nextTurn();
  };
  return { input, picked, set, key, leave };
}

beforeEach(() => {
  vi.restoreAllMocks();
  vi.resetModules();
});

it('달력에서 고르면 바로 알리고, 칸을 떠날 때 또 알리지 않는다', async () => {
  const { picked, set, leave } = await open(PC);
  set('2027-01-15');
  expect(picked).toEqual(['2027-01-15']);
  await leave();
  expect(picked).toHaveLength(1);
});

it('자판으로 치는 동안에는 기다렸다가 Enter 를 누르면 마지막 날을 한 번만 알린다', async () => {
  const { picked, set, key, leave } = await open(PC);
  key('2');
  set('2027-01-02');
  key('5');
  set('2027-01-25');
  expect(picked).toEqual([]);
  key('Enter');
  expect(picked).toEqual(['2027-01-25']);
  await leave();
  expect(picked).toHaveLength(1);
});

it('자판으로 치고 칸을 떠나면 그때 알린다', async () => {
  const { picked, set, key, leave } = await open(PC);
  key('5');
  set('2027-01-05');
  await leave();
  expect(picked).toEqual(['2027-01-05']);
});

it('아이폰은 달력을 넘겨 보는 동안 알리지 않고, 닫으면 고른 날을 알린다', async () => {
  const { picked, set, leave } = await open(IPHONE);
  set('2026-12-24');
  set('2027-01-02');
  expect(picked).toEqual([]);
  await leave();
  expect(picked).toEqual(['2027-01-02']);
});

it('고치지 않고 떠나면 알리지 않는다', async () => {
  const { picked, key, leave } = await open(PC);
  key('Tab');
  await leave();
  expect(picked).toEqual([]);
});
