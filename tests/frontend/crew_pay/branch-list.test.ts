/** 시공자 목록 · 숫자 칸 · 확인 필요의 지사 글이 옛것과 같은지 견준다. 이름과 금액은 모두 지어낸 것이다. */

import { describe, expect, it } from 'vitest';
import { need, press } from '../support/screen';
import { giveRows } from './detail-support';
import { BOX, CHECKS_BUTTON, busyMonth, calm, click, issue, issuesSame, kind, withKinds } from './issues-support';
import { fixToday, openNew, openOld } from './support';
import { expectSame, monthReply, person, SUMMARY } from './table-support';

const branch = (measure_total: unknown, monthly_total: unknown): object => ({
  origin_state: 'ok', rule: null, measures: [], monthly: null, install_total: 300000, notes: [], measure_total, monthly_total,
});

const PEOPLE = [
  person('한빛지사', { branch: branch(120000, 700000) }),
  person('가람', { branch: null }),
  person('두리지사', { branch: branch('45000.4', null) }),
];

const month = (people: object[]) => () => ({ replies: monthReply({ people, summary: SUMMARY }) });

fixToday();

describe('목록과 숫자 칸의 지사 글', () => {
  it('지사의 줄에 실측 · 운영 글이 붙고 숫자 칸에 합이 나온다', async () => {
    const { html } = await expectSame(month(PEOPLE));
    const text = html.join('');
    expect(text).toContain('실측 120,000 · 운영 700,000');
    expect(text).toContain('실측비 165,000원 · 운영비용 700,000원 포함 · 추가 ');
  });
  it('지사가 없으면 아무 글도 붙지 않는다', async () => {
    const { html } = await expectSame(month([person('가람')]));
    expect(html.join('')).not.toContain('실측');
  });
  it('시공자를 고르면 고른 분의 합만 나온다', async () => {
    const { html } = await expectSame(() => ({ ...month(PEOPLE)(), search: `?ip_w=${encodeURIComponent('두리지사')}` }));
    expect(html.join('')).toContain('실측비 45,000원 · 운영비용 0원 포함');
  });
  it('하루만 볼 때는 글이 없다', async () => {
    const { html } = await expectSame(() => ({ ...month(PEOPLE)(), search: '?ip_mode=day&ip_day=2026-11-05' }));
    expect(html.join('')).not.toContain('실측비');
  });
});

const item = issue({ worker: '한빛지사' });
const kinds = () => [
  kind('NO_BRANCH_ORIGIN', [item], { left_out: 'MEASURE' }),
  kind('NO_BRANCH_DISTANCE', [item], { left_out: 'MEASURE' }),
  kind('BRANCH_MOVED', [item], { left_out: 'MEASURE' }),
];
const branchMonth = () => busyMonth({ people: [person('한빛지사', { branch: branch(0, 700000) })] });

describe('확인 필요의 지사 카드', () => {
  it('카드 세 종류와 단추를 그린다', () => issuesSame(withKinds(kinds, () => ({}), branchMonth)));
  // 내역 창 안의 지사 표는 내역 창 시험이 견준다. 여기서는 누구의 창이 열리고 확인 필요가 닫히는지만 본다.
  it('내역에서 고치기를 누르면 그 지사의 내역이 열린다', async () => {
    const found: unknown[] = [];
    for (const open of [openOld, openNew]) {
      const { root, shell } = await open(withKinds(kinds, () => ({}), branchMonth)());
      giveRows();
      await press(root, CHECKS_BUTTON);
      await calm();
      await click(root, '내역에서 고치기');
      const panel = need(root, '[data-settlement-ip-panel]');
      found.push([panel.getAttribute('data-who'), panel.getAttribute('aria-hidden'), need(root, BOX).hidden]);
      shell.remove();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
    }
    expect(found).toEqual([['key-한빛지사', 'false', true], ['key-한빛지사', 'false', true]]);
  });
  it('거점 주소 넣기를 누르면 설정으로 간다', () => issuesSame(withKinds(kinds, () => ({}), branchMonth), async ({ root }) => {
    await click(root, '거점 주소 넣기');
  }));
  it('내역에 없는 분이면 아무 일도 없다', () => issuesSame(withKinds(kinds), async ({ root }) => {
    await click(root, '내역에서 고치기');
  }));
});
