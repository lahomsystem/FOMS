/** PC 와 태블릿에서는 상차지를 누르면 바로 저장한다. */
import { describe, expect, it, vi } from 'vitest';
import type { Server } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import { SAVE, allOf, bothOf, chip, named, pcTable, pickOf, saved, tablet, turnedOn, useLoadScreens } from './scenes';

const run = useLoadScreens();
/** 일부러 늦추는 답. 다 쓰면 바로 답한다. */
const replies: ReturnType<typeof delayed>[] = [];
const answer = (reply: ReturnType<typeof json>) => (server: Server): void => server.on(SAVE, () => reply);

describe('PC 표', () => {
  const orders = { 1: [['a', 1], ['b', 2]], 2: [['c', 2]] } satisfies Parameters<typeof pcTable>[0];

  it('누른 제품만 저장하고, 단추 · 판 번호 · 요약을 고친다', async () => {
    const seen = await run(pcTable(orders), (watch) => watch.press(pickOf('b', 1)), answer(saved({ a: 1, b: 1 })));
    expect(named(seen, 'fetch')).toEqual([['/api/erp/shipment/update/1', 'POST', 'same-origin', false,
      { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': 'fixed' },
      '{"item_load":{"b":1},"settings_version":7}']]);
    expect(turnedOn(seen.html)).toEqual(['a:1', 'b:1', 'c:2']);
    expect(seen.html).toContain('data-order-id="1" data-version="8" data-load-places="1" data-load-n="2"');
    expect(seen.html).toMatch(/homes">2<.*items">3<[^]*one">1<.*two">1<.*both">0<.*없는 것">0</);
    expect(seen.html).not.toContain('is-busy');
  });

  it('이미 그 한 곳이면 저장하지 않는다', async () => {
    const seen = await run(pcTable(orders), async (watch) => {
      await watch.press(pickOf('a', 1));
      await watch.press('[data-load-summary]');
    });
    expect(seen.requests).toEqual([]);
    expect(turnedOn(seen.html)).toEqual(['a:1', 'b:2', 'c:2']);
  });

  it('두 곳에 싣던 제품은 누른 한 곳으로 바꾼다', async () => {
    const seen = await run(pcTable({ 1: [['a', 12]], 2: [['c', 12]] }), (watch) => watch.press(pickOf('a', 2)), answer(saved({ a: 2 })));
    expect(seen.requests).toMatchObject([{ body: { item_load: { a: 2 } } }]);
    expect(turnedOn(seen.html)).toEqual(['a:2', 'c:1', 'c:2']);
    expect(seen.html).toMatch(/one">1<.*two">2<.*both">1</);
  });

  it('같은 집이 두 줄로 나와도 요약에는 한 번만 센다', async () => {
    const last = '<tr class="shipment-row" data-order-id="99"';
    const again = '<tr class="shipment-row" data-order-id="2" data-load-places="2" data-load-n="1"><td>둘째 줄</td></tr>';
    const seen = await run(pcTable(orders).replace(last, again + last), (watch) => watch.press(pickOf('b', 1)), answer(saved({ a: 1, b: 1 })));
    expect(seen.html).toContain('둘째 줄');
    expect(seen.html).toMatch(/homes">2<.*items">3<[^]*one">1<.*two">1<.*both">0</);
  });

  it('저장하는 동안 누른 것은 모아서 새 판 번호로 한 번에 보낸다', async () => {
    const seen = await run(pcTable({ 1: [['a', 1], ['b', 1], ['c', 1]] }), async (watch) => {
      const first = delayed();
      replies.push(first);
      await watch.press(pickOf('a', 2));
      await watch.press(pickOf('b', 2));
      await watch.press(pickOf('c', 2));
      await watch.step(() => first.send(saved({ a: 2, b: 1, c: 1 })));
    }, (server) => server.on(SAVE, () => replies.shift()?.reply ?? saved({ a: 2, b: 2, c: 2 }, { version: 9 })));
    expect(seen.requests).toMatchObject([
      { body: { item_load: { a: 2 }, settings_version: 7 } }, { body: { item_load: { b: 2, c: 2 }, settings_version: 8 } }]);
    expect(seen.steps[1]).toContain('is-busy');
    expect(turnedOn(seen.html)).toEqual(['a:2', 'b:2', 'c:2']);
  });

  it('앞 저장이 안 되면 모아 둔 것도 보내지 않고, 다시 누르면 새로 보낸다', async () => {
    const seen = await run(pcTable({ 1: [['a', 1], ['b', 1]] }), async (watch) => {
      const first = delayed();
      replies.push(first);
      await watch.press(pickOf('a', 2));
      await watch.press(pickOf('b', 2));
      await watch.step(() => first.send(json({ success: false, message: '이미 나간 주문이에요' }, 400)));
      await watch.press(pickOf('b', 2));
    }, (server) => server.on(SAVE, () => replies.shift()?.reply ?? saved({ a: 1, b: 2 })));
    expect(seen.requests).toMatchObject([{ body: { item_load: { a: 2 } } }, { body: { item_load: { b: 2 } } }]);
    expect(named(seen, 'toast')).toEqual([['저장하지 못했어요. 이미 나간 주문이에요']]);
  });

  it.each([
    ['다른 사람이 먼저 바꿈', json({ success: false, message: '어긋남' }, 409), '다른 사람이 먼저 바꿨어요. 새로 고친 뒤 다시 골라 주세요.'],
    ['권한 없음', json({ success: false }, 403), '상차지를 바꿀 권한이 없어요.'],
    ['까닭 없는 거절', json({ success: false }), '저장하지 못했어요. 잠시 뒤 다시 해 주세요.'],
    ['화면 글이 옴', page(500), '저장하지 못했어요. 잠시 뒤 다시 해 주세요.'],
    ['빈 답', json(null), '저장하지 못했어요. 잠시 뒤 다시 해 주세요.'],
    ['끊김', cut, '연결이 끊겨 저장하지 못했어요. 연결을 확인하고 다시 눌러 주세요.'],
  ])('저장하지 못하면 까닭을 알리고 그대로 둔다: %s', async (name, reply, text) => {
    const seen = await run(pcTable(orders), (watch) => watch.press(pickOf('a', 2)), answer(reply));
    expect(named(seen, 'toast')).toEqual([[text]]);
    expect(named(seen, 'error')).toEqual(name === '끊김' ? [['[ship-item-load] 저장 실패:', 'TypeError: Failed to fetch']] : []);
    expect(seen.steps[1]).toBe(seen.steps[0]);
  });

  it('알림 스크립트가 없으면 기록만 남긴다', async () => {
    const seen = await run(pcTable(orders), async (watch) => {
      vi.stubGlobal('fomsShowToast', undefined);
      vi.spyOn(console, 'warn').mockImplementation((...call) => watch.note('warn', ...call));
      await watch.press(pickOf('a', 2));
    }, answer(json({}, 403)));
    expect(named(seen, 'warn')).toEqual([['[ship-item-load]', '상차지를 바꿀 권한이 없어요.']]);
  });

  it('판 번호가 없으면 빼고 보내고, 돌려받은 것이 없어도 견딘다', async () => {
    const seen = await run(pcTable(orders, ''), (watch) => watch.press(pickOf('a', 2)), answer(json({ success: true })));
    expect(seen.requests).toMatchObject([{ body: { item_load: { a: 2 } } }]);
    expect(seen.requests[0]?.body).not.toHaveProperty('settings_version');
    expect(seen.html).toContain('data-version="" data-load-places="" data-load-n="0"');
  });

  it('저장 열쇠를 만들어 주지 않는 브라우저에서는 스스로 만든다', async () => {
    const seen = await run(pcTable(orders), async (watch) => {
      vi.stubGlobal('crypto', {});
      await watch.press(pickOf('a', 2));
    }, answer(saved({ a: 2, b: 2 })));
    expect(named(seen, 'fetch')[0]?.[4]).toMatchObject({ 'Idempotency-Key': 'load' });
  });
});

describe('태블릿 표와 옆 창', () => {
  it('[전부]는 이미 그곳인 제품을 빼고 보낸다', async () => {
    const seen = await run(tablet([['a', 1], ['b', 2], ['c', 12]]), (watch) => watch.press(allOf(1)), answer(saved({ a: 1, b: 1, c: 1 })));
    expect(seen.requests).toMatchObject([{ body: { item_load: { b: 1, c: 1 }, settings_version: 7 } }]);
    expect(seen.steps[1]).toContain(`data-load-chips="" data-order-id="1">${chip(1)}</div>`);
    expect(turnedOn(seen.html)).toEqual(['a:1', 'b:1', 'c:1', 'a:1', 'b:1', 'c:1']);
  });

  it('모두 그곳이거나 제품이 없으면 [전부]를 눌러도 보내지 않는다', async () => {
    expect((await run(tablet([['a', 1]]), (watch) => watch.press(allOf(1)))).requests).toEqual([]);
    expect((await run(tablet([]), (watch) => watch.press(allOf(1)))).requests).toEqual([]);
  });

  it.each([['2', 2], ['1', 1], ['', 1]])('두 곳에서 싣기를 켜고, 끄면 만든 공장으로 돌아간다: %s', async (made, back) => {
    const loads = [12, back];
    const seen = await run(tablet([['a', 1]], { made }), async (watch) => {
      loads.splice(0, 2, 12, back);
      await watch.press(bothOf('a'));
      await watch.press(bothOf('a'));
    }, (server) => server.on(SAVE, () => saved({ a: loads.shift() ?? 0 })));
    expect(seen.requests).toMatchObject([{ body: { item_load: { a: 12 } } }, { body: { item_load: { a: back } } }]);
    expect(turnedOn(seen.steps[1] ?? '')).toEqual(['a:1', 'a:2', 'a:1', 'a:2']);
    expect(seen.steps[1]).toContain(`${chip(1)}${chip(2)}`);
  });

  it('저장하면서 제품 참조가 바뀌면 단추에 새것을 적고, 그 참조로 이어 저장한다', async () => {
    const seen = await run(tablet([['idx:0', 1], ['b', 2]]), async (watch) => {
      document.addEventListener('foms:ship-refs-changed', ({ detail }) => watch.note('참조', detail), { once: true });
      await watch.press(pickOf('idx:0', 2));
      await watch.press(pickOf('u1', 1));
    }, (server) => server.on(SAVE, () => saved({ u1: 2, b: 2 }, { item_refs: { 'idx:0': 'u1' } })));
    expect(named(seen, '참조')).toEqual([[{ orderId: '1', refs: { 'idx:0': 'u1' } }]]);
    expect(seen.requests).toMatchObject([{ body: { item_load: { 'idx:0': 2 } } }, { body: { item_load: { u1: 1 } } }]);
    expect(seen.html).toContain('data-load-refs="u1,b"');
    expect(seen.html).not.toContain('idx:0');
  });

  it('다른 날 나가는 제품은 이 줄의 상차지로 세지 않고, 셀 것이 없으면 주문 전체의 값을 쓴다', async () => {
    const other = await run(tablet([['a', 1]]), (watch) => watch.press(pickOf('a', 2)), answer(saved({ a: 2, z: 1 }, { load_places: [1, 2] })));
    expect(other.html).toContain('data-load-places="2" data-load-n="1"');
    const none = await run(tablet([['a', 1]]), (watch) => watch.press(pickOf('a', 2)), answer(saved({ z: 1 }, { load_places: [1, 2], version: null })));
    expect(none.html).toContain('data-version="7" data-load-places="1,2" data-load-n="1"');
  });

  it('시공자를 저장하면서 바뀐 참조도 따라 적는다', async () => {
    const tell = (orderId: string, refs: Record<string, string>): boolean =>
      document.dispatchEvent(new CustomEvent('foms:ship-refs-changed', { detail: { orderId, refs } }));
    const seen = await run(tablet([['idx:0', 12], ['b', 2]]), async (watch) => {
      await watch.step(() => tell('2', { b: '다른 주문' }));
      await watch.step(() => tell('1', { 'idx:0': 'u1' }));
    });
    expect(seen.steps[1]).toBe(seen.steps[0]);
    expect(seen.html).toContain('data-load-refs="u1,b"');
    expect(seen.html).toContain('data-load-both="" data-order-id="1" data-load-ref="u1"');
  });
});
