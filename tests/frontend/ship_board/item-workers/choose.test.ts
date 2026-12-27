/** 어느 품목에 누가 들어가는지: 체크 목록 · 이름 누르기 · 비우기 · 외주 섞지 않기. */
import { describe, expect, it } from 'vitest';
import type { Row } from './scenes';
import { SAVE, act, cellOf, checkOf, checkedIn, nameOf, pcTable, phone, saved, single, tablet, textIn, useWorkerScreens, whoIn, writtenIn } from './scenes';

const run = useWorkerScreens();
const sameThree: Row[] = [['a', '붙박이장', 8.5, ['김철수']], ['b', '화장대', 6, ['김철수']], ['c', '신발장', 0, []]];
const mixed: Row[] = [['a', '붙박이장', 8.5, ['김철수']], ['b', '화장대', 6, ['이영희']], ['c', '신발장', 3, []]];
const hint = (html?: string): string => textIn(html, '.foms-ship-names__hint');

describe('판을 열 때', () => {
  it.each([
    ['PC 표', pcTable(sameThree)], ['펼쳐진 태블릿 표', tablet(sameThree, {}, false)], ['휴대폰 세부 창', phone(sameThree)],
  ])('%s: 첫 품목을 누르면 사람이 같거나 빈 품목도 함께 체크한다', async (_, markup) => {
    const seen = await run(markup, (watch) => watch.press(cellOf(0)));
    expect(checkedIn(seen.html)).toEqual([0, 1, 2]);
    expect(hint(seen.html)).toBe('품목 3개 모두 · 14.5자에 넣어요');
    expect(seen.html.match(/is-picked/g)).toHaveLength(3);
    expect(seen.html).toContain('<span class="ship-iw-chk__who">미정</span>');
  });

  it('사람이 다른 품목은 체크하지 않는다', async () => {
    const seen = await run(pcTable(mixed), (watch) => watch.press(cellOf(0)));
    expect(checkedIn(seen.html)).toEqual([0, 2]);
    expect(hint(seen.html)).toBe('품목 2개 · 11.5자에 넣어요');
  });

  it('첫 품목이 아니면 누른 품목만 체크하고, 닫으면 표시를 지운다', async () => {
    const seen = await run(pcTable(sameThree), async (watch) => {
      await watch.press(cellOf(1));
      await watch.press(act('close'));
    });
    expect(checkedIn(seen.steps[1])).toEqual([1]);
    expect(seen.steps[1]).toContain('is-picked');
    expect(seen.html).not.toMatch(/is-picked|ship-iw-chk|foms-ship-names/);
  });

  it.each([
    ['품목이 하나뿐인 칸', pcTable([['a', '붙박이장', 8.5, ['김철수']]]), cellOf(0)],
    ['품목으로 나누지 않은 칸', single(['김철수']), '[data-ship-worker-cell]'],
    ['품목 자료가 깨진 칸', pcTable(sameThree).replace(/data-items='[^']*'/, 'data-items="{"'), cellOf(0)],
    ['품목 자료가 목록이 아닌 칸', pcTable(sameThree).replace(/data-items='[^']*'/, 'data-items="{}"'), cellOf(0)],
  ])('%s은 체크 목록이 없다', async (_, markup, cell) => {
    const seen = await run(markup, (watch) => watch.press(cell));
    expect(seen.html).toContain('foms-ship-names__grid');
    expect(seen.html).not.toContain('ship-iw-chks');
  });

  it('제품 이름과 시공자 이름에 든 꺾쇠를 글로 적는다', async () => {
    const seen = await run(pcTable([['a', '<b>장</b>', 1, ['<i>갑</i>']], ['b', '화장대', 2, ['<i>갑</i>']]]), (watch) => watch.press(cellOf(0)));
    expect(textIn(seen.html, '.ship-iw-chk__p')).toBe('<b>장</b>');
    expect(textIn(seen.html, '.ship-iw-chk__who')).toBe('<i>갑</i>');
  });
});

describe('이름을 누르면', () => {
  it('체크한 품목에 한 번에 넣고, 칸 · 건수 · 자수를 고친다', async () => {
    const seen = await run(pcTable(mixed), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
    }, (server) => server.on(SAVE, () => saved({ a: ['김철수', '홍길동'], c: ['김철수', '홍길동'] })));
    expect(seen.calls.filter(([call]) => call === 'fetch')).toEqual([['fetch', '/api/erp/shipment/update/1', 'POST', 'same-origin', false,
      { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': 'fixed' },
      '{"item_workers":{"a":["김철수","홍길동"],"c":["김철수","홍길동"]},"settings_version":7}']]);
    expect(writtenIn(seen.html)).toEqual([[['a', '붙박이장', 8.5, ['김철수', '홍길동']], ['b', '화장대', 6, ['이영희']], ['c', '신발장', 3, ['김철수', '홍길동']]]]);
    expect(textIn(seen.html, `${nameOf('홍길동')} small`)).toBe('1건 · 5.8자');
    expect(textIn(seen.html, `${nameOf('이영희')} small`)).toBe('1건 · 6.0자');
    expect(seen.html).toContain('data-version="8"');
  });

  it('서버가 다르게 적어 돌려주면 그 이름을 쓴다', async () => {
    const seen = await run(pcTable(mixed), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
    }, (server) => server.on(SAVE, () => saved({ a: ['홍길동'] })));
    expect(whoIn(seen.html)).toEqual([['홍길동'], ['이영희'], ['김철수', '홍길동']]);
  });

  it('든 이름을 누르면 빠지고, 비면 [＋ 시공자]가 나온다', async () => {
    const seen = await run(pcTable(mixed), async (watch) => {
      await watch.press(cellOf(1));
      await watch.press(nameOf('이영희'));
    }, (server) => server.on(SAVE, () => saved({ b: [] })));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { b: [] } } }]);
    expect(seen.html).toContain('aria-label="화장대 시공자 — 비어 있음"><span class="foms-tablet-shipgrid__add">＋ 시공자</span>');
    expect(textIn(seen.html, `${nameOf('이영희')} small`)).toBe('0건');
  });

  it('위와 한 칸처럼 보이던 품목은 누른 이름으로 바꾸고, 그다음부터는 더한다', async () => {
    const seen = await run(pcTable(sameThree), async (watch) => {
      await watch.press(cellOf(1));
      await watch.press(nameOf('이영희'));
      await watch.press(nameOf('홍길동'));
    }, (server) => server.on(SAVE, ({ body }) => saved((body as { item_workers: Record<string, string[]> }).item_workers)));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { b: ['이영희'] } } }, { body: { item_workers: { b: ['이영희', '홍길동'] }, settings_version: 8 } }]);
  });

  it('[비우기]는 체크한 품목을 모두 비운다', async () => {
    const seen = await run(phone(sameThree), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(act('clear'));
    }, (server) => server.on(SAVE, () => saved({ a: [], b: [], c: [] })));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { a: [], b: [], c: [] } } }]);
    expect(seen.html.match(/이 품목만 바꾸기/g)).toHaveLength(2);
    expect(textIn(seen.html, '.ship-iw')).not.toContain('김철수');
  });

  it('외주를 넣으면 우리 시공자가 빠지고, 자수는 외주에게 세지 않는다', async () => {
    const seen = await run(pcTable(mixed), async (watch) => {
      await watch.press(cellOf(1));
      await watch.press(nameOf('외주 갑'));
      await watch.press(nameOf('협력사 을'));
      await watch.press(nameOf('홍길동'));
    }, (server) => server.on(SAVE, ({ body }) => saved((body as { item_workers: Record<string, string[]> }).item_workers)));
    expect(seen.requests.map(({ body }) => (body as { item_workers: unknown }).item_workers)).toEqual([
      { b: ['외주 갑'] }, { b: ['외주 갑', '협력사 을'] }, { b: ['홍길동'] }]);
    expect(seen.steps[3]).toContain('data-sep-kind="outsource">외주 시공</span>');
    expect(seen.steps[3]).toContain('data-sep-kind="partner">협력사 시공</span>');
    expect(textIn(seen.steps[3], `${nameOf('이영희')} small`)).toBe('0건');
  });

  it('이미 섞여 있던 품목은 우리 시공자를 앞에 둔다', async () => {
    const seen = await run(pcTable([['a', '장', 4, ['외주 갑', '김철수', '이영희']], ['b', '대', 2, ['홍길동']]]), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('이영희'));
    }, (server) => server.on(SAVE, () => saved({})));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { a: ['김철수', '외주 갑'] } } }]);
  });

  it('두 명까지만 적고 나머지는 수로 적는다. 자수가 많으면 표시한다', async () => {
    const seen = await run(tablet([['a', '장', 24, ['김철수', '이영희']], ['b', '대', 2, ['홍길동']]], {}, false), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
    }, (server) => server.on(SAVE, () => saved({ a: ['김철수', '이영희', '홍길동'] })));
    expect(textIn(seen.html, '.ship-iw__blob')).toBe('김철수이영희 외 1');
    expect(seen.html).toContain('aria-label="장 시공자 — 지금 김철수, 이영희, 홍길동"');
  });

  it('맡을 수 있는 자수를 넘으면 표시한다', async () => {
    const seen = await run(pcTable([['a', '장', 9, []], ['b', '대', 2, ['홍길동']]]), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('김철수'));
    }, (server) => server.on(SAVE, () => saved({ a: ['김철수'] })));
    expect(seen.html).toContain('<b>김철수</b><small class="is-over">2건 · 11.0자</small>');
  });

  it('열 명이 넘으면 보내지 않고 알린다', async () => {
    const ten = Array.from({ length: 10 }, (_, k) => `시공 ${k}`);
    const seen = await run(pcTable([['a', '장', 9, ten], ['b', '대', 2, ['홍길동']]]), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('김철수'));
    });
    expect(seen.requests).toEqual([]);
    expect(textIn(seen.html, '.foms-ship-names__msg')).toBe('한 품목에 10명까지 넣을 수 있어요');
  });

  it('판에 없는 이름도 직접 써서 넣는다', async () => {
    const seen = await run(pcTable(mixed), async (watch) => {
      await watch.press(cellOf(2));
      await watch.press(act('write'));
      watch.find<HTMLInputElement>('.foms-ship-names__input').value = ' 가평 ';
      await watch.press(act('add'));
    }, (server) => server.on(SAVE, () => saved({ c: ['가평'] })));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { c: ['가평'] } } }]);
    expect(textIn(seen.html, `${nameOf('가평')} small`)).toBe('1건 · 3.0자');
  });
});

describe('체크를 바꾸면', () => {
  it('더한 품목에 누른 칸의 이름을 바로 넣고, 뺀 품목은 그대로 둔다', async () => {
    const seen = await run(pcTable(mixed), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(checkOf(1));
      await watch.press(checkOf(2));
    }, (server) => server.on(SAVE, () => saved({ b: ['김철수'] })));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { b: ['김철수'] } } }]);
    expect(checkedIn(seen.steps[2])).toEqual([0, 1, 2]);
    expect(checkedIn(seen.html)).toEqual([0, 1]);
    expect(whoIn(seen.html)).toEqual([['김철수'], ['김철수'], []]);
  });

  it('마지막 하나는 빼지 못한다. 다른 줄을 누르면 알림 글이 사라진다', async () => {
    const seen = await run(pcTable(sameThree), async (watch) => {
      await watch.press(cellOf(2));
      await watch.press(checkOf(2));
      await watch.press(checkOf(0));
    });
    expect(textIn(seen.steps[2], '.foms-ship-names__msg')).toBe('품목을 하나는 골라야 해요.');
    expect(textIn(seen.html, '.foms-ship-names__msg')).toBe('');
    expect(checkedIn(seen.html)).toEqual([0, 2]);
    expect(seen.requests).toEqual([]);
  });

  it('누른 품목의 체크를 뺐거나 이름을 바꿀 참이면 바로 넣지 않는다', async () => {
    const seen = await run(pcTable(sameThree), async (watch) => {
      await watch.press(cellOf(1));
      await watch.press(checkOf(2));
      await watch.press(checkOf(1));
      await watch.press(checkOf(0));
    });
    expect(checkedIn(seen.html)).toEqual([0, 2]);
    expect(seen.requests).toEqual([]);
  });
});

describe('품목으로 나누지 않은 칸', () => {
  it.each([
    ['시공 줄은 외주를 넣으면 우리 시공자가 빠진다', '', ['외주 갑']],
    ['AS 줄은 외주와 우리 시공자를 함께 둔다', 'data-is-as="1"', ['김철수', '외주 갑']],
  ])('이름을 더한다: %s', async (_, more, workers) => {
    const seen = await run(single(['김철수'], more), async (watch) => {
      await watch.press('[data-ship-worker-cell]');
      watch.find<HTMLInputElement>('.foms-ship-names__input').value = '외주 갑';
      await watch.press(act('add'));
    }, (server) => server.on(SAVE, () => saved({})));
    expect(seen.requests).toMatchObject([{ body: { construction_workers: workers } }]);
  });
});
