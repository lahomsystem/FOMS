import { expect, it, vi } from 'vitest';
import { doneOrder, order } from './sheet-data';
import { SHEETS, type Screen, notJson, ok, refuse, sameInBoth } from './sheet-screen';

const PUT = 'PUT /api/orders/7/production/materials/a%2F1';
const ASK = 'confirm: 저장하지 않은 자재가 있어요. 저장하지 않고 넘어갈까요?';
const more = (screen: Screen): Promise<void> => screen.click('.mrow [data-s="1"]');
const toast = (screen: Screen): string => screen.text('[data-mat-toast]');

it('지금 도면의 줄만 보내고, 남은 도면 수를 알리고, 목록의 칸을 새 셈으로 바꾼다', async () => {
  const seen = await sameInBoth({ replies: { [PUT]: [ok(order())] } }, async (screen) => {
    await screen.click('#card');
    await more(screen);
    await screen.click('[data-mat-save]');
    expect(toast(screen)).toBe('저장했어요. 아직 안 넣은 도면이 1장 남아서 목록에 "도면 2/3 넣음"으로 보여요');
    expect([screen.text('#card small'), screen.text('#day small'), screen.text('#other small')]).toEqual(['도면 2/3 넣음', '도면 1/2 넣음', '처음']);
    expect(screen.body()).toEqual({
      lines: [
        { material_id: 1, model_no: 'M-1', qty: 3 },
        { material_id: 3, model_no: '', qty: 1 },
        { material_id: 4, model_no: '', qty: 3 },
        { material_id: 77, model_no: 'X-1', qty: 1 },
        { material_id: 1, model_no: 'M-99', qty: 1.2 },
        { name: '무늬목 & 시트', unit: '롤', model_no: '', qty: 1 },
        { name: 'LED 바', unit: '개', model_no: 'L-1', qty: 2 },
      ],
      none: false,
    });
  });
  expect(seen.sent.slice(-1)[0]?.init).toMatchObject({ credentials: 'same-origin', headers: { 'Content-Type': 'application/json' } });
});

it('다 넣은 주문은 칸을 민트색으로 바꾸고 합계 글이 없으면 다 넣음이라고 적는다', async () => {
  await sameInBoth({ replies: { [PUT]: [ok(doneOrder()), ok({ ...order(), done: 0, days: {} })] } }, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-save]');
    expect(toast(screen)).toBe('저장했어요. 목록의 자재 칸이 민트색으로 바뀌어요');
    expect([screen.text('#card small'), screen.text('#day small'), screen.need('#bare').className]).toEqual(['MDF 18T 3장', '다 넣음', 'is-ok']);
    await screen.click('[data-mat-save]');
    expect([screen.text('#card small'), screen.text('#day small'), screen.need('#card').className]).toEqual(['미입력 · 도면 0/3', '미입력 · 도면 0/3', '']);
  });
});

it('자재 없음과 수량을 모두 뺀 도면도 옛 꼴 그대로 보낸다', async () => {
  await sameInBoth({ replies: { [PUT]: [ok(order())], 'PUT /api/orders/7/production/materials/b2': [ok(order())] } }, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-none]');
    await screen.click('[data-mat-save]');
    expect(screen.body()).toEqual({ lines: [], none: true });
    await screen.click('.dwg', 1);
    await screen.click('[data-mat-save]');
    expect(screen.body()).toEqual({ lines: [], none: false });
  });
});

it('알림 글은 2.6초 뒤에 사라지고, 새 알림이 오면 그때부터 다시 센다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-copy]');
    await screen.wait(2000);
    await screen.click('[data-mat-copy]');
    await screen.wait(2599);
    expect(screen.need('[data-mat-toast]').hidden).toBe(false);
    await screen.wait(1);
    expect(screen.need('[data-mat-toast]').hidden).toBe(true);
  });
});

it('저장이 거절되면 까닭만 알리고 고치던 내용을 그대로 둔다', async () => {
  const seen = await sameInBoth({ replies: { [PUT]: [refuse(400, '수량이 너무 커요'), notJson(500), 'cut'] } }, async (screen) => {
    await screen.click('#card');
    await more(screen);
    const said: string[] = [];
    for (let turn = 0; turn < 3; turn += 1) {
      await screen.click('[data-mat-save]');
      said.push(toast(screen));
    }
    expect(said).toEqual(['수량이 너무 커요', '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.']);
    expect([screen.text('.mrow .n'), screen.need<HTMLButtonElement>('[data-mat-save]').disabled]).toEqual(['3', false]);
  });
  expect(seen.sent).toHaveLength(5);
});

it('그사이 도면이 바뀌었거나 없어졌으면 알리고 다시 불러온다', async () => {
  const fewer = { ...doneOrder(), sheets: doneOrder().sheets.slice(1) };
  const replies = { [PUT]: [refuse(409, '도면이 바뀌었어요'), refuse(404, '도면이 없어졌어요')], [SHEETS]: [ok(order()), ok(doneOrder()), ok(fewer), 'cut' as const] };
  const seen = await sameInBoth({ replies }, async (screen) => {
    await screen.click('#card');
    await more(screen);
    await screen.click('[data-mat-save]');
    expect([toast(screen), screen.text('.mrow .n'), screen.text('#card small')]).toEqual(['도면이 바뀌었어요', '2.5', 'MDF 18T 3장']);
    await screen.click('[data-mat-save]');
    expect([toast(screen), screen.texts('.dwg').length]).toEqual(['도면이 없어졌어요', 2]);
  });
  expect(seen.sent.map((one) => one.init.method)).toEqual(['GET', 'GET', 'PUT', 'GET', 'GET', 'PUT', 'GET', 'GET']);
});

it('저장하는 동안에는 단추가 잠기고, 그사이 창을 닫으면 답이 와도 화면을 바꾸지 않는다', async () => {
  let send: () => void = () => undefined;
  const slow = () => new Promise<{ status: number; body: unknown }>((resolve) => {
    send = () => { resolve({ status: 200, body: { success: true, data: doneOrder() } }); };
  });
  await sameInBoth({ get replies() { return { [PUT]: [slow()] }; } }, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-save]');
    expect(screen.need<HTMLButtonElement>('[data-mat-save]').disabled).toBe(true);
    await screen.click('[data-mat-close]');
    send();
    await screen.wait(0);
    expect([screen.need<HTMLButtonElement>('[data-mat-save]').disabled, screen.text('#card small')]).toEqual([false, '처음']);
  });
});

it('저장하지 않은 것이 있으면 묻고, 넘어가면 저장된 내용으로 되돌린다', async () => {
  const seen = await sameInBoth({ says: [false, true, false, true] }, async (screen) => {
    await screen.click('#card');
    await screen.click('.dwg');
    await more(screen);
    await screen.click('.dwg', 1);
    expect(screen.text('[data-mat-cur]')).toBe('도면 1');
    await screen.key('.dwg', 'Enter', 1);
    expect([screen.text('[data-mat-cur]'), screen.need('.dwg', 1).className]).toEqual(['도면 2', 'dwg on']);
    await screen.key('.dwg', ' ', 0);
    expect(screen.text('.mrow .n')).toBe('2.5');
    await more(screen);
    await screen.click('[data-mat-close]');
    expect(screen.modal.hidden).toBe(false);
    await screen.key('.dwg', 'Escape');
    expect(screen.modal.hidden).toBe(true);
  });
  expect(seen.asked).toEqual([ASK, ASK, ASK, ASK]);
});

it('창 바깥을 누르면 닫히고 안쪽이나 다른 글쇠는 그대로 둔다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.click('.fmat');
    await screen.click('[data-mat-count]');
    await screen.click('[data-mat-list]');
    await screen.key('.dwg', 'a');
    await screen.key('[data-mat-close]', 'Enter');
    expect(screen.modal.hidden).toBe(false);
    await screen.click('[data-foms-mat-modal]');
    expect(screen.modal.hidden).toBe(true);
    await screen.click('[data-mat-save]');
    await screen.key('[data-mat-close]', 'Escape');
  });
});

it('앞 도면과 같게를 누르면 앞 도면을 옮겨 담되 앞 도면은 바뀌지 않는다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-copy]');
    expect(toast(screen)).toBe('첫 도면이라 가져올 앞 도면이 없어요');
    await screen.click('.dwg', 1);
    await screen.click('[data-mat-copy]');
    await more(screen);
    expect(screen.texts('[data-bd]').slice(0, 2)).toEqual(['넣음 · 판재 3.7장 + 5종', '넣음 · 판재 4.2장 + 5종']);
    expect(toast(screen)).toBe('앞 도면과 똑같이 넣었어요. 다른 곳만 고치세요');
  });
});

it('도면 목록이 가로로 넘치면 고른 도면이 보이는 자리로 옮긴다', async () => {
  const place = vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
    return { left: this.matches('.dwg') ? 40 + 120 * Number(this.getAttribute('data-d')) : 15 } as DOMRect;
  });
  await sameInBoth({}, async (screen) => {
    const list = screen.need('[data-mat-list]');
    Object.defineProperty(list, 'clientWidth', { value: 300 });
    Object.defineProperty(list, 'scrollWidth', { value: 900, configurable: true });
    await screen.click('#card');
    expect(list.scrollLeft).toBe(25);
    await screen.click('.dwg', 2);
    expect(list.scrollLeft).toBe(290);
    await screen.click('[data-mat-undo]');
    expect(list.scrollLeft).toBe(290);
    Object.defineProperty(list, 'scrollWidth', { value: 300 });
    await screen.click('[data-mat-copy]');
    await screen.click('.dwg');
    expect(list.scrollLeft).toBe(290);
  });
  place.mockRestore();
});
