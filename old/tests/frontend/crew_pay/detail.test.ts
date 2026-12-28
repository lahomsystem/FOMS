/** 표에서 사람을 눌러 내역 창을 열고, 넘기고, 닫는 일이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled } from '../support/screen';
import { DIALOG, PANEL, busy, expectSame, giveRows, openPerson, panelNow, plain, pressText, replies } from './detail-support';
import { addressWritten, fixToday, good, openNew } from './support';
import type { Opened } from './support';

fixToday();

const title = ({ root }: Opened): string => root.querySelector(`${PANEL} h3`)?.textContent ?? '닫힘';
const esc = async (): Promise<void> => {
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  await settled();
};

describe('창 열기', () => {
  it.each([true, false])('갖가지 줄이 모두 든 사람, 관리 권한: %s', async (isAdmin) => {
    const { seen } = await expectSame(() => ({ isAdmin, replies: replies() }), async (opened) => {
      await openPerson(opened);
      return panelNow(opened);
    });
    for (const text of ['붙박이장', '드레스룸', '마바 손님', '선반', '사다리차', '지난달 장식장', '먼저 드림', '자수가 다른 것 같습니다', '시공자 지움', '치수 틀림']) expect(seen).toContain(text);
    expect(seen).toContain('s-ipp-amtlink');
  });
  it.each([true, false])('마감한 달, 관리 권한: %s', async (isAdmin) => {
    const { seen } = await expectSame(() => ({ isAdmin, replies: replies({ closed: true }) }), async (opened) => {
      await openPerson(opened);
      return panelNow(opened);
    });
    expect(seen).toContain('붙박이장');
    for (const text of ['확인이 필요한 곳이 있습니다', 's-ipp-amtlink', '되돌리기<', '자수 넣기']) expect(seen).not.toContain(text);
  });
  it('날을 고른 화면', async () => {
    for (const day of ['2026-11-08', '2026-11-20']) {
      const search = `?ip_mode=day&ip_month=2026-11&ip_day=${day}&ip_worker=key-${encodeURIComponent('홍길동')}`;
      await expectSame(() => ({ search, isAdmin: true, replies: replies() }), async (opened) => {
        await openPerson(opened).catch(() => undefined);
        return panelNow(opened);
      });
    }
  });
  it.each([
    ['내역이 없는 사람', { days: [], cleared: [], advances: [], adjustments: [] }],
    ['뺀 품목만 있는 사람', { days: [] }],
    ['칸이 모두 빈 사람', { days: undefined, cleared: undefined, checks: undefined, advances: undefined, adjustments: undefined, tax: null, pay: null, construction: null }],
    ['모르는 지급 방식', { tax_type: 'ZZZ' }],
    ['세금 0', { tax: { income: 0, local: 0 }, pay: 0, adjustment: '0' }],
    ['월급', { tax_type: 'NONE' }],
  ])('%s', async (_name, extra) => {
    const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies({ people: [busy(extra)] }) }), async (opened) => {
      await openPerson(opened).catch((error: Error) => error.message);
      return panelNow(opened);
    });
    expect(seen).toContain('홍길동');
  });
});

it('0.05 단위가 섞인 자수도 옛 화면과 끝자리까지 같다', async () => {
  const day = (date: string, units: number, added: number): object => ({ day: date, units, lines: [], manuals: [{ id: 81, item_name: '선반', units: added, work: 0, freight: 0, total: 0 }] });
  const days = [day('2026-11-05', 0.5, 0.5), day('2026-11-06', 1.05, 1.1)];
  const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies({ people: [busy({ days })] }) }), async (opened) => {
    await openPerson(opened);
    return need(opened.root, `${PANEL} .s-ipp-meta`).textContent;
  });
  expect(seen).toContain('2일 · 3.1자');
});

describe('넘기기와 닫기', () => {
  it('이전 · 다음은 표의 차례를 따르고 양 끝에서 잠긴다', async () => {
    const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies() }), async (opened) => {
      const { root } = opened;
      const looks: string[] = [];
      const look = (): void => { looks.push(`${title(opened)} ${Array.from(root.querySelectorAll<HTMLButtonElement>('[data-settlement-ip-step]'), ({ disabled }) => disabled).join()}`); };
      await openPerson(opened);
      look();
      for (const by of ['-1', '1', '1', '1', '1', '-1']) {
        await press(root, `[data-settlement-ip-step="${by}"]`);
        look();
      }
      return looks;
    });
    expect(new Set(seen as string[]).size).toBe(3);
    expect((seen as string[]).some((text) => text.endsWith('true,false'))).toBe(true);
    expect((seen as string[]).some((text) => text.endsWith('false,true'))).toBe(true);
  });
  it('표에서 걸러져 안 보이는 사람은 앞뒤로 넘기지 못한다', async () => {
    const search = `?ip_w=${encodeURIComponent('김철수')}&ip_worker=${encodeURIComponent('key-홍길동')}`;
    await expectSame(() => ({ search, replies: replies() }), (opened) => { panelNow(opened); });
  });
  it('닫기 단추, Esc, 빈 곳을 누르면 닫힌다', async () => {
    const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies() }), async (opened) => {
      const { root } = opened;
      const looks: string[] = [];
      for (const leave of [() => press(root, '[data-settlement-ip-pclose]'), esc, async () => { document.body.click(); await settled(); }, () => press(root, `${PANEL} h3`)]) {
        await openPerson(opened);
        looks.push(title(opened));
        await leave();
        await addressWritten();
        looks.push(`${title(opened)} ${panelNow(opened).length < 400} ${window.location.search} ${root.querySelectorAll('.is-open').length}`);
      }
      return looks;
    });
    const looks = seen as string[];
    expect([looks[1], looks[3], looks[5]].every((text) => text?.startsWith('닫힘 true'))).toBe(true);
    expect(looks[7]).toMatch(/^홍길동/);
  });
  it('작은 창이 떠 있으면 Esc 는 내역 창을 닫지 않는다', async () => {
    const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies() }), async (opened) => {
      await openPerson(opened);
      need(opened.root, DIALOG).hidden = false;
      await esc();
      const during = title(opened);
      need(opened.root, DIALOG).hidden = true;
      await esc();
      return [during, title(opened)];
    });
    expect(seen).toEqual(['홍길동', '닫힘']);
  });
  it('창 안에서 작은 창을 열고 Esc 를 거듭 누른다', async () => {
    await expectSame(() => ({ isAdmin: true, replies: replies() }), async (opened) => {
      await openPerson(opened);
      await pressText(need(opened.root, PANEL), '이 품목 빼기');
      await esc();
      const first = [title(opened), need(opened.root, DIALOG).hidden];
      await esc();
      return [first, title(opened)];
    });
  });
});

describe('주소', () => {
  it('연 사람이 주소에 남고, 그 주소로 들어오면 다시 열린다', async () => {
    const { seen } = await expectSame(() => ({ replies: replies() }), async (opened) => {
      await openPerson(opened, '김철수');
      await addressWritten();
      return window.location.search;
    });
    expect(decodeURIComponent(String(seen))).toContain('김철수');
    const again = await expectSame(() => ({ search: String(seen), replies: replies() }), (opened) => Promise.resolve(title(opened)));
    expect(again.seen).toBe('김철수');
    const gone = await expectSame(() => ({ search: String(seen), replies: replies({ people: [plain('이영희')] }) }), (opened) => Promise.resolve(title(opened)));
    expect(gone.seen).toBe('닫힘');
  });
});

it('같은 사람을 다시 그리면 스크롤 자리를 지키고, 다른 사람이면 맨 위에서 시작한다', async () => {
  const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies() }), async (opened) => {
    const body = (): HTMLElement => need(opened.root, '.s-ipp-panelbody');
    await openPerson(opened);
    body().scrollTop = 120;
    await openPerson(opened);
    const same = body().scrollTop;
    await press(opened.root, '[data-settlement-ip-step]:not(:disabled)');
    return [same, body().scrollTop];
  });
  expect(seen).toEqual([120, 0]);
});

it('화면을 떠나면 더는 듣지 않는다', async () => {
  giveRows();
  const opened = await openNew({ replies: { ...replies(), 'GET /x': () => good({}) } });
  await openPerson(opened);
  opened.shell.remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  const before = panelNow(opened);
  document.body.click();
  await esc();
  expect(panelNow(opened)).toBe(before);
});
