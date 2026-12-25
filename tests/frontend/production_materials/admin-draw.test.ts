import { expect, it, vi } from 'vitest';
import { API, admin, good, material, materials, notJson, offline, refusal } from './admin-screen';

const last = (shots: string[]): string => shots[shots.length - 1] ?? '';

it('고칠 수 있는 사람이 열면 자재 표와 새 자재 폼이 옛 화면과 같다', async () => {
  const { calls, shots } = await admin(async (visit) => { await visit.open(); });
  expect(calls.map((call) => call.url)).toEqual([API, `${API}/free-names`]);
  expect(shots[0]).toContain('불러오는 중이에요');
  expect(last(shots)).toContain('4개 쓰는 중 · 태블릿에 늘 보이는 것 2개');
  expect(last(shots)).toContain('12/16 시험직원가');
  expect(last(shots)).toContain('목록에 넣기');
});

it('보기만 하는 사람에게는 고치는 칸 없이 글자만 보인다', async () => {
  const { shots } = await admin(async (visit) => { await visit.open(); }, { readOnly: true });
  expect(last(shots)).toContain('<span class="fpm-pill g">켜짐</span>');
  expect(last(shots)).toContain('<span class="fpm-pill k-mdf18">판재</span>');
  expect(last(shots)).not.toContain('fpm-mini');
});

it('종류로 거르면 그 종류만 보이고 줄 번호는 전체 차례 그대로다', async () => {
  const { shots } = await admin(async (visit) => {
    await visit.open();
    for (const index of [1, 2, 5, 0]) await visit.press('#fpmCatFilter button', index);
  }, { readOnly: true });
  expect(shots[3]).toContain('<td class="l">3</td>');
  expect(shots[3]).not.toContain('시험 엣지');
});

it('목록이 비었거나 답에 칸이 빠졌으면 빈 표와 없다는 글이 나온다', async () => {
  const { shots } = await admin(async (visit) => {
    visit.on(`GET ${API}`, good({}));
    visit.on(`GET ${API}/free-names`, good({}));
    await visit.open();
  });
  expect(last(shots)).toContain('<td class="l" colspan="5">없어요</td>');
});

it('목록을 못 받으면 까닭을 알리고 표에 다시 열라고 적는다', async () => {
  for (const answer of [offline, notJson, refusal(403, 'FORBIDDEN', '볼 수 없는 화면이에요'), refusal(500, '', null)]) {
    const { shots } = await admin(async (visit) => {
      visit.on(`GET ${API}`, answer);
      await visit.open();
    });
    expect(last(shots)).toContain('불러오지 못했어요. 화면을 새로 열어 주세요.');
  }
});

it('직접 적은 자재만 못 받으면 자재 표는 그대로 나온다', async () => {
  const { shots } = await admin(async (visit) => {
    visit.on(`GET ${API}/free-names`, offline);
    await visit.open();
  });
  expect(last(shots)).toContain('18T 시험판');
  expect(last(shots)).toContain('없어요');
});

it('화면이 적어 준 고를 목록과 주소가 비었거나 깨졌어도 옛 화면처럼 열린다', async () => {
  for (const broken of ['', '{깨짐', 'null', '[]']) {
    await admin(async (visit) => {
      visit.on(`POST ${API}`, good({ material: material({ id: 9 }) }));
      await visit.open();
      await visit.change('#fpmNfName', '시험 새것');
      await visit.press('#fpmNfAdd');
      expect(visit.calls[2]?.body).toContain('"category":"undefined","unit":"undefined"');
    }, { attributes: { 'data-fpm-cats': broken, 'data-fpm-units': broken, 'data-fpm-api': '' } });
  }
});

it('알림은 2.6초 뒤에 사라지고, 그사이 새 알림이 뜨면 그때부터 다시 센다', async () => {
  const { shots } = await admin(async (visit) => {
    await visit.open();
    vi.useFakeTimers();
    try {
      const add = document.getElementById('fpmNfAdd')!;
      add.click();
      visit.look();
      vi.advanceTimersByTime(2000);
      add.click();
      vi.advanceTimersByTime(2599);
      visit.look();
      vi.advanceTimersByTime(1);
      visit.look();
    } finally {
      vi.useRealTimers();
    }
  });
  expect(shots.slice(-3).map((shot) => shot.includes('fpm-toast is-on'))).toEqual([true, true, false]);
});

it('알림 자리가 없는 화면에서도 저장은 된다', async () => {
  const { calls } = await admin(async (visit) => {
    visit.on(`PATCH ${API}/1`, good({ material: { ...materials()[0], pinned: false } }));
    document.getElementById('fpmToast')!.remove();
    await visit.open();
    await visit.check('.fpm-sw input');
  });
  expect(calls).toHaveLength(3);
});
