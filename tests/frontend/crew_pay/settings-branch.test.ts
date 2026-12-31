/** 설정의 "지사 실측비 · 운영비용" 상자가 옛것과 같은지 견준다. 이름 · 주소 · 금액은 모두 지어낸 것이다. */

import { describe, expect, it, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import type { Sent } from '../support/server';
import { BODY, OPEN, SAVE, SETTINGS_API, expectSame, look, opened, savedBy, settingsData, write } from './settings-support';
import { fixToday, good, openNew, openOld } from './support';
import type { Opened, Setup } from './support';

const FEE_API = '/api/installer-pay/branch/fee-preview';
const DIALOG = '[data-settlement-ip-dbackdrop]';

type Fill = (screen: Opened) => Promise<unknown> | void;
interface Worker { name: string; branch?: { measure: object[]; monthly_fee: object[] } }

const RULE = { free_km: 30, base: 40000, step_km: 10, step_pay: 5000 };
const PAST = { from: '2026-02', origin: { address: '나루시 옛길 3', lat: 35.1, lng: 128.1 }, ...RULE, base: 35000 };
const NOW = { from: '2026-10', origin: { address: '나루시 강변로 7', lat: 35.2, lng: 128.2 }, ...RULE };
const BRANCH = {
  measure: [PAST, NOW],
  monthly_fee: [
    { from: '2026-03', amount: 500000, reason: '처음 정함' }, { from: '2026-11', amount: 700000, reason: '' },
    { from: '2027-03', amount: 900000, reason: '새해 뒤 올림' },
  ],
};

function withBranch(branch: object | null): object {
  const data = settingsData() as { workers: object[] };
  if (!branch) return data;
  return { ...data, workers: [...data.workers, { name: '한빛지사', aliases: [], tax_type: 'VAT_10', user_id: null, freight_regions: [], branch }] };
}

function setupOf(branch: object | null): Setup {
  const settings = withBranch(branch);
  const feeRows = ({ query }: Sent) => good({ rows: (query.kms ?? '').split(',').map((km) => ({ km: Math.floor(Number(km)), amount: 40000 })) });
  return {
    replies: {
      [`GET ${SETTINGS_API}`]: () => good({ version: 7, settings, accounts: [] }),
      [`PUT ${SETTINGS_API}`]: () => good({ version: 8, settings }),
      [`GET ${FEE_API}`]: feeRows,
    },
  };
}

/** 적다가 멈춘 뒤에 금액을 묻기까지 기다린다. */
async function pause(): Promise<void> {
  await new Promise((resolve) => { window.setTimeout(resolve, 350); });
  await settled();
}

const message = ({ root }: Opened): string | null => need(root, '[data-settlement-ip-settings-msg]').textContent;
const pressIn = ({ root }: Opened, selector: string): Promise<void> => press(need(root, BODY), selector);

async function saveWith(fill: Fill, branch: object | null = BRANCH) {
  const result = await expectSame(setupOf(branch), opened(async (screen) => {
    await fill(screen);
    await pause();
    const before = look(screen);
    await press(screen.root, SAVE);
    return [message(screen), before];
  }));
  const [body] = savedBy(result) as { settings: { workers: Worker[] } }[];
  return {
    workers: body?.settings.workers ?? null,
    message: (result.seen as string[])[0],
    asked: result.requests.filter((sent) => sent.path === FEE_API).map((sent) => sent.query),
  };
}

const branchOf = (workers: Worker[] | null): Worker['branch'] => workers?.find((worker) => worker.name === '한빛지사')?.branch;

/** 거점 주소, 네 칸, 적용 시작 달, 계산해 볼 거리. */
const rule = (key: string): string => `[data-ipb-rule="${key}"]`;
const fillRule: Fill = (screen) => {
  for (const [key, value] of Object.entries(RULE)) write(screen, rule(key), String(value));
};

/** 지사를 더한다. */
const addBranch = (name: string): Fill => async (screen) => {
  write(screen, '[data-ipb-pick]', name);
  await pressIn(screen, '[data-ipb-add]');
};

async function pressDialog({ root }: Opened, text: string): Promise<void> {
  const button = [...need(root, DIALOG).querySelectorAll('button')].find((one) => one.textContent === text);
  button?.click();
  await settled();
}

function typeDialog({ root }: Opened, selector: string, value: string): void {
  const field = need<HTMLInputElement>(root, `${DIALOG} ${selector}`);
  field.value = value;
  field.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 운영비용 바꾸기 창을 열어 적고 넣기를 누른 뒤의 창을 돌려준다. */
const changeFee = (month: string, amount: string, why: string, seen: (string | null)[] = []): Fill => async (screen) => {
  await pressIn(screen, '[data-ipb-fee-open]');
  typeDialog(screen, 'input[type=month]', month);
  typeDialog(screen, 'input[inputmode=numeric]', amount);
  typeDialog(screen, 'textarea', why);
  const ok = [...need(screen.root, DIALOG).querySelectorAll('button')].find((one) => one.textContent === '넣기');
  seen.push(ok?.disabled ? '잠김' : '열림');
  await pressDialog(screen, '넣기');
};

fixToday();

describe('지사 상자 저장', () => {
  it('지사가 없으면 기사님 줄에 branch 칸이 없다', async () => {
    const { workers } = await saveWith(() => undefined, null);
    expect(workers?.map((worker) => 'branch' in worker)).toEqual([false, false]);
  });
  it('지난 기준이 있는 지사는 손대지 않으면 그대로 다시 보낸다', async () => {
    const { workers } = await saveWith(() => undefined);
    expect(branchOf(workers)).toEqual({ measure: [PAST, NOW], monthly_fee: [...BRANCH.monthly_fee].reverse() });
    expect(workers?.filter((worker) => 'branch' in worker)).toHaveLength(1);
  });
  it('적용 시작 달을 그대로 두면 그 달 기준을 고치고, 주소를 고치면 좌표를 비운다', async () => {
    const { workers, asked } = await saveWith((screen) => {
      write(screen, rule('base'), '45,000');
      write(screen, '[data-ipb-addr]', '나루시 새길 1');
    });
    expect(branchOf(workers)?.measure).toEqual([PAST, { ...NOW, base: 45000, origin: { address: '나루시 새길 1', lat: null, lng: null } }]);
    expect(asked.length).toBeGreaterThan(1);
  });
  it('적용 시작 달을 바꾸면 기준이 따로 생긴다', async () => {
    const { workers } = await saveWith((screen) => write(screen, '[data-ipb-from]', '2027-01'));
    expect(branchOf(workers)?.measure).toHaveLength(3);
  });
  it('칸에는 보고 있는 달에 쓰는 기준을 채우고, 앞으로 쓸 기준은 따로 보인다', async () => {
    const next = { ...NOW, from: '2027-03', base: 50000 };
    const { workers } = await saveWith((screen) => write(screen, rule('base'), '41000'), { ...BRANCH, measure: [PAST, NOW, next] });
    expect(branchOf(workers)?.measure).toEqual([next, PAST, { ...NOW, base: 41000 }]);
  });
  it('앞으로 쓸 기준만 있으면 그것을 채운다', async () => {
    const next = { ...NOW, from: '2027-03' };
    const { workers } = await saveWith(() => undefined, { ...BRANCH, measure: [next] });
    expect(branchOf(workers)?.measure).toEqual([next]);
  });
  it('다른 달 기준을 지운다', async () => {
    const { workers } = await saveWith((screen) => pressIn(screen, '[aria-label="2026년 2월부터 쓰는 기준 지우기"]'));
    expect(branchOf(workers)?.measure).toEqual([NOW]);
  });
  it('거점 주소를 비우면 안내가 나온다', () => saveWith((screen) => write(screen, '[data-ipb-addr]', '  ')));
  it.each([['base', ''], ['step_km', '많이'], ['step_pay', '1.5']])('%s 칸이 "%s" 이면 저장하지 않는다', async (key, value) => {
    const result = await saveWith((screen) => write(screen, rule(key), value));
    expect(result.workers).toBeNull();
    expect(result.message).toContain('칸에 숫자를 적어 주세요');
  });
  it('적용 시작 달이 비면 저장하지 않는다', async () => {
    expect((await saveWith((screen) => write(screen, '[data-ipb-from]', ''))).workers).toBeNull();
  });
  it('거리를 적으면 그 거리의 금액을 먼저 보인다. 숫자가 아니면 예만 보인다', async () => {
    const { asked } = await saveWith((screen) => write(screen, '[data-ipb-km]', '96.3'));
    expect(asked.map((query) => query.kms?.split(',')[0])).toContain('96.3');
    await saveWith((screen) => write(screen, '[data-ipb-km]', '멀다'));
  });
  it('금액을 묻다가 거절당하면 까닭을 보인다', async () => {
    const setup = setupOf(BRANCH);
    const replies = { ...setup.replies, [`GET ${FEE_API}`]: () => () => new Response(JSON.stringify({ success: false, error: '셈할 수 없습니다.' }), { status: 400, headers: { 'Content-Type': 'application/json' } }) };
    await expectSame({ replies }, opened(() => undefined));
  });
});

describe('지사 더하기 · 빼기', () => {
  it('이름을 고르지 않고 누르면 고르는 칸에 초점이 간다', () => saveWith((screen) => pressIn(screen, '[data-ipb-add]'), null));
  it('더한 빈 카드는 아무것도 없으면 저장하지 않는다', async () => {
    const result = await saveWith(addBranch('가나다'), null);
    expect(result.workers).toBeNull();
    expect(result.message).toContain('[지사에서 빼기]');
  });
  it('요금을 채워 더한 지사를 저장한다', async () => {
    const { workers } = await saveWith(async (screen) => {
      await addBranch('가나다')(screen);
      write(screen, '[data-ipb-addr]', '나루시 항구로 2');
      await fillRule(screen);
    }, null);
    expect(workers?.[0]?.branch?.measure).toEqual([{ from: '2026-12', origin: { address: '나루시 항구로 2', lat: null, lng: null }, ...RULE }]);
  });
  it('운영비용만 쓰는 지사', async () => {
    const { workers } = await saveWith(async (screen) => {
      await addBranch('마바사')(screen);
      await changeFee('2026-12', '300,000', '새로 시작')(screen);
    }, null);
    expect(workers?.[1]?.branch).toEqual({ measure: [], monthly_fee: [{ from: '2026-12', amount: 300000, reason: '새로 시작' }] });
  });
  it('빼면 그 줄에서 branch 가 빠지고 고르는 칸에 다시 나온다', async () => {
    const { workers } = await saveWith((screen) => pressIn(screen, '.s-ipb-cardhead button'));
    expect(workers?.some((worker) => 'branch' in worker)).toBe(false);
  });
});

describe('월 운영비용', () => {
  it('까닭이 비면 넣지 않는다', async () => {
    const seen: (string | null)[] = [];
    const { workers } = await saveWith(changeFee('2026-12', '800000', ' ', seen));
    expect(seen[0]).toBe('잠김');
    expect(branchOf(workers)?.monthly_fee).toHaveLength(3);
  });
  it('같은 달은 덮어쓴다', async () => {
    const { workers } = await saveWith(changeFee('2026-11', '750,000', '다시 정함'));
    expect(branchOf(workers)?.monthly_fee).toHaveLength(3);
    expect(branchOf(workers)?.monthly_fee[1]).toEqual({ from: '2026-11', amount: 750000, reason: '다시 정함' });
  });
  it.each([['', '1000'], ['2026-12', ''], ['2026-12', '많이']])('달 "%s", 금액 "%s" 은 넣지 않는다', async (month, amount) => {
    await saveWith(changeFee(month, amount, '까닭'));
  });
  it('지우면 지금 금액 표시가 옮겨 가고, 다 지우면 안내 줄이 나온다', async () => {
    const remove = '[aria-label$="운영비용 지우기"]';
    await saveWith((screen) => pressIn(screen, '[aria-label^="2026년 11월"]'));
    const { workers } = await saveWith(async (screen) => {
      for (let turn = 0; turn < 3; turn += 1) await pressIn(screen, remove);
    });
    expect(branchOf(workers)?.monthly_fee).toEqual([]);
  });
});

describe('지사 이름을 주고 설정 열기', () => {
  it('확인 필요의 단추로 열면 그 지사의 거점 주소 칸에 초점이 간다', async () => {
    const found: string[] = [];
    for (const open of [openOld, openNew]) {
      const screen = await open({
        replies: {
          ...setupOf(BRANCH).replies,
          'GET /api/installer-pay/issues': () => good({
            month: '2026-11',
            kinds: [{ code: 'NO_BRANCH_ORIGIN', reason: '거점', count: 1, left_out: 'MEASURE', how: '거점을 넣어 주세요', items: [{ worker: '한빛지사', day: '2026-11-05', order_id: 901 }] }],
          }),
        },
      });
      await press(screen.root, '[data-settlement-ip-checks]');
      await pause();
      const button = [...screen.root.querySelectorAll('button')].find((one) => one.textContent === '거점 주소 넣기');
      button?.click();
      await pause();
      const focus = document.activeElement;
      found.push(`${focus?.getAttribute('aria-label')} ${focus?.closest('[data-ip-branch]')?.getAttribute('data-ip-branch')}`);
      screen.shell.remove();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
    }
    expect(found).toEqual(['거점 주소 한빛지사', '거점 주소 한빛지사']);
  });
  it('설정 단추로 열면 지사 카드로 가지 않는다', async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    const screen = await openNew(setupOf(BRANCH));
    await press(screen.root, OPEN);
    await pause();
    expect(document.activeElement?.getAttribute('aria-label')).not.toBe('거점 주소');
  });
});
