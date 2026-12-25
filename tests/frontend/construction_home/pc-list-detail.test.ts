import { describe, expect, it, vi } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { answered, LIST, only, onlyNew, onlyOld, same, urls } from './pc-list-screen';
import type { Did, Screen, Setting } from './pc-list-screen';

const DETAIL = '/api/orders/7/detail-payload';
const FILES = '/api/orders/7/attachments';
const BOX = '#order-detail-content-7';
const PHOTO = { id: 1, category: 'as', filename: '사진.jpg', file_type: 'image', small_url: '/s/1', view_url: '/v/1', download_url: '/d/1', can_delete: true };
const always = (reply: ReturnType<Reply>): Reply => () => reply;
const files = (...attachments: object[]) => json({ success: true, attachments });
const order = (structured: unknown, more: object = {}) => json({ success: true, structured_data: structured, ...more });
const server = (detail: Reply, attachments: Reply = always(files())): Setting => ({ replies: { [`GET ${DETAIL}`]: detail, [`GET ${FILES}`]: attachments } });
const unfold = async (screen: Screen): Promise<void> => { await screen.unfold(7); };
const drawn = (did: Did[]): string => String(only(did, '모양').pop()?.[1]);
/** 상세 칸에 적어 두는 표시까지 견준다. */
const marks = ({ did, find }: Screen): void => { did.push(['표시', { ...find(BOX).dataset }]); };

const ITEM = { product_name: '붙박이장', spec_width: '100', spec_depth: 60, spec_height: '200', internal: '화이트', color: '오크', option_detail: '거울', handle: '없음', misc: '-', extra_input: '첫 줄\n둘째 줄', price: 1234567 };
const FULL = {
  parties: { customer: { name: '홍길동', phone: '000-0000-0000' }, orderer: { name: '발주사' }, manager: { name: '김철수', names: ['이영희', '김철수'] } },
  site: { address_full: '서울시 어느 길 1' },
  notes: { address_note: ' 뒷문 ', phone_note: '문자로', measurement_note: '천장 낮음' },
  schedule: { measurement: { date: '2026-01-02', time: '10:00' }, construction: { date: '2026-02-03' } },
  items: [ITEM],
};

describe('상세 모양', () => {
  it.each<[string, unknown, Partial<Setting>]>([
    ['칸이 모두 찬 주문', FULL, {}],
    ['칸이 모두 빈 주문', {}, {}],
    ['자료가 없는 주문', null, {}],
    ['제품이 여럿', { items: [ITEM, { name: '신발장', options: '선반' }, {}] }, {}],
    ['제품이 여럿인데 공용 틀이 없음', { items: [ITEM, { name: '신발장' }] }, { without: ['items'] }],
    ['좁은 화면', FULL, { width: 992 }],
    ['좁은 화면보다 한 칸 넓음', FULL, { width: 993 }],
  ])('%s: 옛 화면과 모양이 같다', async (_, structured, setting) => {
    await same({ ...server(always(order(structured)), always(files(PHOTO))), ...setting }, unfold);
  });

  it.each([
    [{ name: '홍길동', names: ['이영희', '홍길동', '김철수'] }, '홍길동, 이영희, 김철수'],
    [{ name: '홍길동', names: ['이영희'] }, '홍길동'],
    [{ name: '홍길동 / 이영희,김철수\n', names: ['홍길동'] }, '홍길동, 이영희, 김철수'],
    ['홍길동,이영희', '홍길동, 이영희'],
    [{ name: ' ', names: ['홍길동'] }, '-'],
    [null, '-'],
  ])('담당자 %j 는 %s 로 적는다', async (manager, text) => {
    const did = await same(server(always(order({ parties: { manager } }))), unfold);
    expect(drawn(did)).toContain(`담당자:</strong><span class="erp-detail-value">${text}</span>`);
  });

  it.each([
    [{ spec: ' 100x60X200 ' }, 'W:100 × D:60 × H:200'], [{ spec: '100*60' }, 'W:100 × D:60'], [{ spec: '100' }, 'W:100'], [{ spec: '1×2×3×4' }, 'W:1 × D:2 × H:3'],
    [{ spec: '100x-x200' }, 'W:100 × H:200'], [{ spec_depth: '60', spec: '1x2x3' }, 'D:60'], [{ spec_width: 0, spec: '' }, '-'], [{}, '-'],
  ])('규격 %j 는 %s 로 적는다', async (item, text) => {
    const did = await same(server(always(order({ items: [item] }))), unfold);
    expect(drawn(did)).toContain(`규격:</span><span class="erp-product-items-value">${text}</span>`);
  });

  it.each([
    [{ address_main: '서울시', address_detail: '1층' }, '서울시 1층'], [{ address_main: '서울시' }, '서울시'], [{ address_detail: '1층' }, '1층'], [{}, '-'],
  ])('주소 %j 는 %s 로 적는다', async (site, text) => {
    const did = await same(server(always(order({ site }))), unfold);
    expect(drawn(did)).toContain(`주소:</strong><span class="erp-detail-value">${text}</span>`);
  });

  it('특수 글자는 글로만 보이고, 백틱과 $ 앞에는 예전처럼 역슬래시가 붙는다', async () => {
    const odd = '<img src=x onerror=alert(1)>"\'&`$1$&';
    const text = { name: odd, phone: odd };
    const item = { product_name: odd, spec: odd, extra_input: `${odd}\n<br>`, price: 0, color: 0, handle: '  ', internal: 12 };
    const setting = server(always(order({ parties: { customer: text, manager: odd }, site: { address_full: odd }, notes: { phone_note: odd }, schedule: { measurement: { date: '-', time: '10:00' }, construction: { date: ' ', time: '1' } }, items: [item, item] })), always(files({ ...PHOTO, filename: odd })));
    const did = await same(setting, unfold);
    expect(only(did, 'alert')).toEqual([]);
    expect(drawn(did)).toContain('\\`\\$1\\$&amp;');
  });
});

describe('함께 온 첨부', () => {
  it.each<[string, unknown]>([
    ['목록', [PHOTO]], ['빈 목록', []], ['없음(null)', null], ['답 모양', { success: true, attachments: [PHOTO, { id: 2, file_type: 'video', view_url: '/v/2' }, { id: 3, file_type: 'file' }] }], ['거절 모양', { success: false, message: '거절' }],
  ])('%s 이면 첨부를 따로 묻지 않는다', async (_, attachments) => {
    const did = await same(server(always(order(FULL, { attachments }))), async (screen) => {
      await screen.unfold(7);
      marks(screen);
      await screen.unfold(7);
    });
    expect(urls(did)).toEqual([DETAIL]);
  });
});

describe('상세 읽기', () => {
  it('상세를 먼저 그리고 첨부는 뒤따라 채운다. 다 읽은 뒤에는 다시 묻지 않는다', async () => {
    let gate = delayed();
    const did = await same({ ...server(always(order(FULL)), () => gate.reply), before: () => { gate = delayed(); } }, async (screen) => {
      await screen.unfold(7);
      screen.look('첨부 읽는 중');
      marks(screen);
      await screen.unfold(7);
      gate.send(files(PHOTO, PHOTO));
      await answered();
      marks(screen);
      await screen.unfold(7);
    });
    expect(only(did, 'fetch')).toEqual([[DETAIL, undefined], [FILES, undefined]]);
    expect(drawn(did)).toContain('2개');
  });

  it('상세를 읽는 동안에는 읽는 중이라고 적는다', async () => {
    let gate = delayed();
    const did = await same({ ...server(() => gate.reply), before: () => { gate = delayed(); } }, async (screen) => {
      await screen.unfold(7);
      screen.look('읽는 중');
      gate.send(order(FULL));
    });
    expect(String(only(did, '모양')[0]?.[1])).toContain('로딩 중...');
  });

  it.each<[string, Reply]>([
    ['400', always(json({ success: false, message: '거절' }, 400))], ['403', always(json({ success: false }, 403))], ['409', always(json({ success: true }, 409))],
    ['거절', always(json({ success: false }))], ['로그인 화면', always(page(200))], ['오류 화면', always(page(500))], ['null', always(json(null))],
    ['깨진 JSON', () => () => new Response('{', { headers: { 'Content-Type': 'application/json' } })],
  ])('답이 %s 이면 읽지 못했다고 적고, 다시 펼치면 또 묻는다', async (_, reply) => {
    const did = await same(server(reply), async (screen) => { await screen.unfold(7); await screen.unfold(7); });
    expect(urls(did)).toEqual([DETAIL, DETAIL]);
    expect(drawn(did)).toContain('상세 정보를 불러올 수 없습니다.');
  });

  it('끊기면 까닭을 적고, 다시 펼치면 또 묻는다', async () => {
    let count = 0;
    const did = await same({ ...server(() => ((count += 1) === 1 ? cut : order(FULL))), before: () => { count = 0; } }, async (screen) => {
      await screen.unfold(7);
      screen.look('끊김');
      await screen.unfold(7);
    });
    expect(String(only(did, '모양')[0]?.[1])).toContain('로드 실패: Failed to fetch');
    expect(urls(did)).toEqual([DETAIL, DETAIL, FILES]);
  });

  it('첨부만 끊기면 다시 펼쳤을 때 첨부만 다시 묻는다', async () => {
    let count = 0;
    const did = await same({ ...server(always(order(FULL)), () => ((count += 1) === 1 ? cut : files(PHOTO))), before: () => { count = 0; } }, async (screen) => {
      await screen.unfold(7);
      screen.look('첨부 끊김');
      marks(screen);
      await screen.unfold(7);
      marks(screen);
    });
    expect(String(only(did, '모양')[0]?.[1])).toContain('첨부를 불러오지 못했습니다.');
    expect(urls(did)).toEqual([DETAIL, FILES, FILES]);
    expect(only(did, '표시').pop()).toEqual([{ loaded: '1', attachPhase: 'done' }]);
  });

  it.each<[string, Reply]>([['403', always(json({ success: false }, 403))], ['오류 화면', always(page(500))]])('첨부가 거절되면(%s) 첨부 없음으로 적는다', async (_, reply) => {
    const did = await same(server(always(order(FULL)), reply), unfold);
    expect(drawn(did)).toContain('첨부 없음');
  });

  it('상세가 오기 전에 두 번 펼치면 두 번 묻고 늦은 첨부는 버린다', async () => {
    let gate = delayed();
    const did = await same({ ...server(() => gate.reply, always(files(PHOTO))), before: () => { gate = delayed(); } }, async (screen) => {
      await screen.unfold(7);
      await screen.unfold(7);
      gate.send(order(FULL));
      await answered();
      marks(screen);
    });
    expect(urls(did)).toEqual([DETAIL, DETAIL, FILES, FILES]);
  });

  it('상세 칸이 없으면 묻지 않는다', async () => {
    const did = await same({ html: LIST.replace('id="order-detail-content-7"', '') }, unfold);
    expect(urls(did)).toEqual([]);
  });

  it('첨부를 읽는 중에 떠났다 돌아와도 새 화면에서 끝까지 읽는다', async () => {
    const play = (gate: ReturnType<typeof delayed>, late: 'before' | 'after') => async (screen: Screen): Promise<void> => {
      await screen.unfold(7);
      if (late === 'before') screen.leave();
      if (late === 'before') gate.send(files(PHOTO));
      await answered();
      await screen.comeBack();
      await screen.unfold(7);
      if (late === 'after') gate.send(files(PHOTO));
    };
    for (const late of ['before', 'after'] as const) {
      for (const run of [onlyOld, onlyNew]) {
        const gate = delayed();
        const did = await run({ ...server(always(order(FULL)), () => gate.reply), without: ['badge'] }, play(gate, late));
        expect(urls(did)).toEqual([DETAIL, FILES, DETAIL, FILES]);
        expect(drawn(did)).toContain('1개');
      }
    }
  });

  it('상세를 읽는 중에 떠나면 첨부는 묻지 않는다', async () => {
    let gate = delayed();
    const did = await same({ ...server(() => gate.reply), before: () => { gate = delayed(); } }, async (screen) => {
      await screen.unfold(7);
      screen.leave();
      gate.send(order(FULL));
    });
    expect(urls(did)).toEqual([DETAIL]);
  });

  it('떠난 화면의 늦은 답이 와도 돌아온 화면은 상세를 제대로 보인다', async () => {
    const run = async (which: typeof onlyNew): Promise<Did[]> => {
      const gate = delayed();
      return which({ ...server(() => gate.reply, always(files(PHOTO))), without: ['badge'] }, async (screen) => {
        await screen.unfold(7);
        await screen.comeBack();
        gate.send(order(FULL));
        await answered();
        await screen.unfold(7);
      });
    };
    // 옛것은 떠난 화면의 늦은 답으로도 첨부를 한 번 더 묻고, 새것은 새 화면에서 처음부터 읽는다.
    const did = [await run(onlyOld), await run(onlyNew)];
    expect(did.map(urls)).toEqual([[DETAIL, FILES, FILES], [DETAIL, DETAIL, FILES]]);
    for (const each of did) expect(drawn(each)).toContain('홍길동');
  });
});

describe('펼친 줄을 머리띠 아래로 맞추기', () => {
  const setPlace = ({ find }: Screen, top: number): void => {
    vi.spyOn(find('#order-detail-collapse-7 .erp-order-detail-title'), 'getBoundingClientRect').mockReturnValue(new DOMRect(0, top, 10, 10));
  };
  const twice = async (screen: Screen): Promise<void> => {
    setPlace(screen, 500);
    await screen.unfold(7);
    setPlace(screen, 520);
    await vi.advanceTimersByTimeAsync(20);
    setPlace(screen, 540);
    await vi.advanceTimersByTimeAsync(98);
    screen.did.push(['아직']);
    await vi.advanceTimersByTimeAsync(10);
  };

  it.each([
    ['머리띠가 없으면 56', undefined, 64],
    ['머리띠가 있으면 그 높이', 80, 88],
  ])('%s 만큼 띄워 펼친 직후 · 다 그린 뒤 · 조금 뒤에 맞춘다', async (_, height, gap) => {
    const nav = document.createElement('nav');
    nav.className = 'navbar';
    Object.defineProperty(nav, 'offsetHeight', { value: height });
    if (height) document.body.append(nav);
    const did = await same(server(always(order(FULL))), twice);
    nav.remove();
    expect(only(did, 'scrollTo')).toEqual([500, 520, 540].map((top) => [{ top: top - gap, behavior: 'auto' }]));
    expect(did.findIndex(([name]) => name === '아직')).toBeLessThan(did.map(([name]) => name).lastIndexOf('scrollTo'));
  });

  it('맨 위보다 더 올리지 않고, 제목이 없으면 펼친 줄 자체에 맞춘다', async () => {
    const html = LIST.replace(/erp-order-detail-title/g, '');
    const did = await same({ html, ...server(always(order(FULL))) }, async (screen) => {
      vi.spyOn(screen.find('#order-detail-collapse-7'), 'getBoundingClientRect').mockReturnValueOnce(new DOMRect(0, 300, 10, 10)).mockReturnValue(new DOMRect(0, 10, 10, 10));
      await screen.unfold(7);
      await vi.advanceTimersByTimeAsync(200);
    });
    expect(only(did, 'scrollTo')).toEqual([236, 0, 0].map((top) => [{ top, behavior: 'auto' }]));
  });
});
