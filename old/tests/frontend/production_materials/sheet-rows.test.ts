import { expect, it } from 'vitest';
import { type Screen, sameInBoth } from './sheet-screen';

const names = (screen: Screen): string[] => screen.texts('.mrow .nm');
const amounts = (screen: Screen): string[] => screen.texts('.mrow .n');

it('늘 보이는 자재, 같은 자재의 다른 번호, 더한 자재, 직접 적은 자재 차례로 줄을 그린다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    expect(names(screen)).toEqual(['MDF 18T', 'MDF 18T', 'PB 15T', '기타', '흰 엣지', '없어진 판재', '무늬목 & 시트', 'LED 바']);
    expect(amounts(screen)).toEqual(['2.5', '1.2', '0', '1', '3', '1', '1', '2']);
    expect(screen.texts('.mname small')).toEqual(['판재', '같은 자재 · 다른 번호', '판재', '기타', '추가한 자재', '추가한 자재', '직접 적음', '직접 적음']);
    expect([...document.querySelectorAll('.mname small')].map((node) => node.className)).toEqual(['k-mdf18', 'k-mdf18', 'k-mdf18', 'k-etc', 'k-add', 'k-mdf18', 'k-etc', 'k-etc']);
    expect(screen.texts('.mrow .chip.on')).toEqual(['M-1', 'M-99', 'X-1']);
  });
});

it('장과 m 는 0.5 씩, 개와 롤은 1 씩 바뀌고 0 아래로는 내려가지 않는다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    for (const nth of [0, 1, 3, 4, 6]) await screen.click('.mrow [data-s="1"]', nth);
    expect(amounts(screen)).toEqual(['3', '1.7', '0', '2', '3.5', '1', '2', '2']);
    for (let turn = 0; turn < 4; turn += 1) await screen.click('.mrow [data-s="-1"]', 1);
    await screen.click('.mrow [data-s="-1"]', 2);
    expect(amounts(screen)).toEqual(['3', '0', '0', '2', '3.5', '1', '2', '2']);
    expect(screen.need('.mrow', 1).className).toBe('mrow dup');
  });
});

it('모델 번호를 누르면 그 줄의 번호만 바뀐다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.click('.mrow .chip[data-i="2"]');
    await screen.click('.mrow.dup .chip[data-i="1"]');
    expect(screen.texts('.mrow .chip.on')).toEqual(['M-3', 'M-2', 'X-1']);
  });
});

it('다른 번호를 적으면 앞뒤 빈칸을 떼고 40자까지만 쓰고, 비우거나 그만두면 그대로 둔다', async () => {
  const seen = await sameInBoth({ says: [`  ${'가'.repeat(45)} `, '   ', null] }, async (screen) => {
    await screen.click('#card');
    for (let turn = 0; turn < 3; turn += 1) await screen.click('.chip.add');
    expect(screen.text('.mrow .chip.on')).toBe('가'.repeat(40));
  });
  expect(seen.asked).toEqual(Array(3).fill('prompt: 모델 번호를 적어 주세요 (이번 도면에만 쓰여요)'));
});

it('같은 자재를 다른 번호로 더하면 안 쓴 번호부터 고르고, 다 썼으면 비워 둔다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    for (let turn = 0; turn < 3; turn += 1) await screen.click('.dupadd');
    await screen.click('.dupadd', 1);
    expect(names(screen).slice(0, 7)).toEqual(['MDF 18T', 'MDF 18T', 'MDF 18T', 'MDF 18T', 'MDF 18T', 'PB 15T', 'PB 15T']);
    expect(screen.texts('.mrow .chip.on')).toEqual(['M-1', 'M-99', 'M-2', 'M-3', 'X-1']);
  });
});

it('빼기를 누르면 다른 번호 줄, 더한 자재와 그 다른 번호 줄, 직접 적은 줄이 빠진다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.press('.mrow.dup', '빼기');
    await screen.click('.dupadd', 2);
    expect(names(screen)).toEqual(['MDF 18T', 'PB 15T', '기타', '흰 엣지', '흰 엣지', '없어진 판재', '무늬목 & 시트', 'LED 바']);
    await screen.press('.mrow:not(.dup)', '빼기');
    await screen.press('[data-mat-extras]', '빼기');
    expect(names(screen)).toEqual(['MDF 18T', 'PB 15T', '기타', '없어진 판재', 'LED 바']);
  });
});

it('직접 적은 줄의 모델 번호는 적는 대로 남아 다시 그려도 보인다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.type('[data-mat-extras] input', 'OK-09');
    await screen.click('.mrow [data-s="1"]');
    expect(screen.need<HTMLInputElement>('[data-mat-extras] input').value).toBe('OK-09');
  });
});

it('보기만 하는 화면은 고치는 단추를 그리지 않고 저장도 보내지 않는다', async () => {
  const seen = await sameInBoth({ write: false }, async (screen) => {
    await screen.click('#card');
    expect(screen.modal.classList.contains('is-ro')).toBe(true);
    expect(document.querySelectorAll('.mrow [data-s], .mrow .del, .dupadd, .chip.add')).toHaveLength(0);
    expect(document.querySelectorAll('.mrow .chip:not([disabled]), .mrow input:not([disabled])')).toHaveLength(0);
    expect([screen.need('[data-mat-none]').hidden, screen.need('[data-mat-add]').hidden]).toEqual([true, true]);
    await screen.click('.dwg', 2);
    expect(screen.text('.nonebox')).toBe('이 도면은 자재 없음으로 표시했어요');
    expect(document.querySelector('[data-mat-undo]')).toBeNull();
    await screen.click('[data-mat-save]');
  });
  expect(seen.sent).toHaveLength(2);
});

it('자재 없음으로 표시하면 줄을 감추고, 다시 넣기를 누르면 빈 줄부터 시작한다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-add]');
    await screen.click('[data-mat-none]');
    expect(screen.need('[data-mat-picker]').classList.contains('on')).toBe(false);
    expect(screen.text('[data-mat-toast]')).toBe('이 도면은 자재 없음으로 셀게요. 목록에서는 "넣음"으로 쳐요');
    expect([names(screen), screen.need('[data-mat-none]').hidden, screen.text('[data-bd]')]).toEqual([[], true, '자재 없음']);
    await screen.click('[data-mat-undo]');
    expect(amounts(screen)).toEqual(['0', '0', '0']);
  });
});
