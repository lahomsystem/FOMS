import { expect, it } from 'vitest';
import { DAY, doneOrder, order, sheets } from './sheet-data';
import { LIST, SHEETS, calm, later, loadScript, notJson, ok, refuse, sameInBoth } from './sheet-screen';

const CUT = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
type Shared = Window & { __fomsMatHeads?: Record<string, string>; __fomsMatBound?: boolean };

it('카드의 자재 칸을 누르면 목록과 도면을 받아 첫 도면부터 보인다', async () => {
  const seen = await sameInBoth({}, async (screen) => {
    await screen.click('#card small');
    expect(screen.modal.hidden).toBe(false);
    expect(screen.text('[data-mat-head]')).toBe('가온집 #7 · 붙박이장 · 1공장 · 2공장');
    expect(screen.text('[data-mat-count]')).toBe('도면 3장 — 한 장씩 넣어 주세요');
    expect(screen.text('[data-mat-cur]')).toBe('도면 1');
    expect(document.activeElement).toBe(screen.need('[data-mat-close]'));
  });
  expect(seen.sent.map((one) => one.url)).toEqual(['/api/production/materials', '/api/orders/7/production/materials']);
  expect(seen.events).toEqual(['click 막음']);
});

it('도면마다 붙는 배지와 주문 합계를 판재 장수와 그 밖의 종수로 센다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    expect(screen.texts('[data-bd]')).toEqual(['넣음 · 판재 3.7장 + 5종', '아직 안 넣음', '자재 없음']);
    expect(screen.text('[data-mat-sum]')).toBe('이 주문 합계 — MDF 18T 3.7장 · 기타 1개 · 흰 엣지 3m · 없어진 판재 1장 · 무늬목 & 시트 1롤 · LED 바 2개');
  });
});

it('판재만 넣은 도면과 아무것도 안 넣은 주문도 옛 글 그대로 보인다', async () => {
  const [first, ...others] = sheets();
  const boards = { ...order(), sheets: [{ ...first, lines: first?.lines?.slice(0, 1) }, ...others] };
  const empty = { ...order(), sheets: sheets().slice(1) };
  await sameInBoth({ replies: { [SHEETS]: [ok(boards), ok(empty)] } }, async (screen) => {
    await screen.click('#card');
    expect(screen.text('[data-bd]')).toBe('넣음 · 판재 2.5장');
    await screen.click('[data-mat-close]');
    await screen.click('#card');
    expect(screen.text('[data-mat-sum]')).toBe('이 주문 합계 — 아직 없음');
  });
});

it('도면 그림은 다 받은 뒤에 도면 번호 자리로 들어간다', async () => {
  await sameInBoth({}, async (screen) => {
    await screen.click('#card');
    expect(screen.images.map((img) => img.getAttribute('src'))).toEqual(['k%201', 'k2', 'k3'].map((key) => `/erp/production/parts/thumb/7?key=${key}`));
    expect(screen.need('.thumb').innerHTML).toBe('도면 1');
    screen.images[0]?.dispatchEvent(new Event('load'));
    expect(screen.need('.thumb').children).toHaveLength(1);
  });
});

it('날짜 줄의 칸을 누르면 줄 링크로 넘어가지 않고 그 날의 안 넣은 도면부터 보인다', async () => {
  const seen = await sameInBoth({}, async (screen) => {
    await screen.click('#day');
    expect(screen.text('[data-mat-cur]')).toBe('도면 2');
  });
  expect(seen.events).toEqual(['click 막음']);
});

it('그 날 도면을 다 넣었으면 그 날 첫 도면을, 그 날 도면이 없으면 맨 앞 도면을 보인다', async () => {
  const filled = { ...order(), sheets: sheets().map((sheet) => ({ ...sheet, state: 'DONE' })) };
  const none = { ...order(), days: { [DAY]: { done: 0, total: 0, summary: null, keys: ['없는 도면'] } } };
  await sameInBoth({ replies: { [SHEETS]: [ok(filled), ok(none)] } }, async (screen) => {
    await screen.click('#day');
    expect(screen.text('[data-mat-cur]')).toBe('도면 2');
    await screen.click('[data-mat-close]');
    await screen.click('#day');
    expect(screen.text('[data-mat-cur]')).toBe('도면 1');
  });
});

it('엔터와 빈칸으로도 열리고 다른 글쇠와 칸 밖은 그냥 둔다', async () => {
  const seen = await sameInBoth({}, async (screen) => {
    await screen.key('#card', 'a');
    await screen.click('#cells');
    expect(screen.modal.hidden).toBe(true);
    await screen.key('#card', 'Enter');
    expect(screen.modal.hidden).toBe(false);
    await screen.key('[data-mat-close]', 'Escape');
    await screen.key('#day', ' ');
    expect(screen.modal.hidden).toBe(false);
  });
  expect(seen.events).toEqual(['keydown 그대로', 'click 그대로', 'keydown 막음', 'keydown 막음', 'keydown 막음']);
});

it('머리 글이 없는 칸은 처음 받은 머리 글을 쓰고, 그것도 없으면 주문 번호를 쓴다', async () => {
  const replies = { 'GET /api/orders/8/production/materials': [ok(order())] };
  await sameInBoth({ replies }, async (screen) => {
    await screen.click('#bare');
    expect(screen.text('[data-mat-head]')).toBe('가온집 #7 · 붙박이장 · 1공장 · 2공장');
    await screen.click('[data-mat-close]');
    await screen.click('#other');
    expect(screen.text('[data-mat-head]')).toBe('#8 · 1공장 · 2공장');
  });
});

it('머리 글은 화면을 갈아 끼워도 남고, 스크립트를 두 번 실어도 창은 한 번만 열린다', async () => {
  const seen = await sameInBoth({ before: () => { (window as Shared).__fomsMatHeads = { 8: '먼저 받은 머리' }; }, replies: { 'GET /api/orders/8/production/materials': [ok(order())] } }, async (screen) => {
    screen.need('#card').setAttribute('data-foms-mat-head', '새 머리');
    await loadScript(screen.side);
    expect((window as Shared).__fomsMatHeads).toEqual({ 7: '새 머리', 8: '먼저 받은 머리' });
    await screen.click('#other');
    expect(screen.text('[data-mat-head]')).toBe('먼저 받은 머리 · 1공장 · 2공장');
  });
  expect(seen.sent).toHaveLength(2);
});

it('다른 스크립트가 이미 칸을 묶었으면 머리 글만 적고 칸은 묶지 않는다', async () => {
  const seen = await sameInBoth({ before: () => { (window as Shared).__fomsMatBound = true; } }, async (screen) => {
    await screen.click('#card');
    expect(screen.modal.hidden).toBe(true);
    expect((window as Shared).__fomsMatHeads).toEqual({ 7: '가온집 #7 · 붙박이장' });
  });
  expect(seen.sent).toEqual([]);
});

it('창이 둘이면 뒤엣것을 열고, 하나도 없으면 아무 일도 하지 않는다', async () => {
  const seen = await sameInBoth({}, async (screen) => {
    const last = screen.modal;
    last.before(last.cloneNode(true));
    await screen.click('#card');
    expect([last.hidden, (last.previousElementSibling as HTMLElement).hidden]).toEqual([false, true]);
    document.querySelectorAll('[data-foms-mat-modal]').forEach((modal) => { modal.remove(); });
    await screen.click('#card');
  });
  expect(seen.sent).toHaveLength(2);
});

it('불러오지 못하면 까닭을 알리고 창을 열지 않는다', async () => {
  const replies = {
    [LIST]: ['cut' as const, refuse(403, '권한이 없어요'), notJson(500), ok(null)],
    [SHEETS]: [refuse(404, null), ok(order()), ok(order()), refuse(500, 42), ok({ sheets: [] }), ok(null), 'cut' as const],
  };
  const seen = await sameInBoth({ replies }, async (screen) => {
    for (let turn = 0; turn < 7; turn += 1) await screen.click('#card');
    expect(screen.modal.hidden).toBe(true);
  });
  const failed = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
  expect(seen.asked).toEqual([CUT, '권한이 없어요', failed, '42', '확정 도면이 아직 없어요', '확정 도면이 아직 없어요', CUT].map((text) => `alert: ${text}`));
});

it('받는 사이에 다른 주문을 누르면 나중에 누른 주문만 보인다', async () => {
  let send: () => void = () => undefined;
  const slow = () => new Promise<{ status: number; body: unknown }>((resolve) => {
    send = () => { resolve({ status: 200, body: { success: true, data: doneOrder() } }); };
  });
  const stage = { get replies() { return { [SHEETS]: [slow()], 'GET /api/orders/8/production/materials': [ok(order())] }; } };
  await sameInBoth(stage, async (screen) => {
    await screen.click('#card');
    await screen.click('#other');
    send();
    await calm();
    expect(screen.text('[data-mat-head]')).toBe('#8 · 1공장 · 2공장');
  });
});

it('영어 표가 있으면 창의 글을 모두 그 표로 바꾼다', async () => {
  const words = { t: (text: string, given?: object) => `[${text}${given ? JSON.stringify(given) : ''}]` };
  await sameInBoth({ before: () => { Object.assign(window, { FomsProdLang: words }); } }, async (screen) => {
    await screen.click('#card');
    expect(screen.text('[data-mat-cur]')).toBe('[도면 {no}{"no":1}]');
    await screen.click('[data-mat-add]');
    expect(screen.text('.pkcat')).toBe('[유리·거울]');
    await screen.click('[data-pk-ok]');
  });
});

it('누르자마자 창이 열려 불러오는 중이라고 알리고, 앞 주문의 내용은 보이지 않는다', async () => {
  let slow = later(order());
  const stage = { get replies() { slow = later(order()); return { 'GET /api/orders/8/production/materials': [slow.reply] }; } };
  await sameInBoth(stage, async (screen) => {
    await screen.click('#card');
    await screen.click('[data-mat-add]');
    await screen.click('[data-mat-close]');
    await screen.click('#other');
    expect([screen.modal.hidden, screen.text('[data-mat-head]'), screen.text('[data-mat-count]')]).toEqual([false, '#8', '불러오는 중…']);
    expect([screen.texts('.dwg'), screen.texts('.mrow'), screen.text('[data-mat-cur]'), screen.text('[data-mat-sum]')]).toEqual([[], [], '', '']);
    expect([screen.modal.classList.contains('is-ro'), screen.need('[data-mat-picker]').className]).toEqual([true, 'picker']);
    await screen.click('[data-foms-mat-modal]');
    for (const name of ['save', 'add', 'copy', 'none']) await screen.click(`[data-mat-${name}]`);
    await screen.click('[data-pk-ok]');
    expect(screen.modal.hidden).toBe(false);
    await slow.send();
    expect([screen.text('[data-mat-count]'), screen.modal.classList.contains('is-ro')]).toEqual(['도면 3장 — 한 장씩 넣어 주세요', false]);
  });
});

it('불러오는 동안 닫으면 나중에 답이 와도 다시 열리지 않는다', async () => {
  let slow = later(order());
  const stage = { get replies() { slow = later(order()); return { [SHEETS]: [slow.reply] }; } };
  const seen = await sameInBoth(stage, async (screen) => {
    await screen.click('#card');
    await screen.key('[data-mat-close]', 'Escape');
    expect(screen.modal.hidden).toBe(true);
    await slow.send();
    expect(screen.modal.hidden).toBe(true);
  });
  expect(seen.asked).toEqual([]);
});

it('20초 동안 불러오지 못하면 창을 닫고 알린다', async () => {
  const stage = { get replies() { return { [SHEETS]: [later(null).reply] }; } };
  const seen = await sameInBoth(stage, async (screen) => {
    await screen.click('#card');
    await screen.wait(20_000);
    expect(screen.modal.hidden).toBe(true);
  });
  expect(seen.asked).toEqual(['alert: 응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.']);
});
