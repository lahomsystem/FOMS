/** 저절로 저장하기에서 드물게 겹치는 때(다른 창 · 늦은 답 · 저장하는 사이)도 옛 스크립트와 똑같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import { type Desk, KEY, type Work, el, hide, kept, press, same, saves, tell } from './e4a-both';

const ADD = { order: 0 };
const EDIT = { order: 31 };
const NAME = '#erp-customer-name';
const NOTES = '#erp-notes';
const RESUME = '#erp-restore-resume';
const DISCARD = '#erp-restore-discard';
const ADD_WAITING = `${KEY.add}:waiting`;
const EDIT_WAITING = `${KEY.edit}:waiting`;
const LOADED = 'foms:erp-structured-loaded';

const asking = () => el('#erp-restore-banner').style.display !== 'none';
const put = (key: string, value: unknown) => { localStorage.setItem(key, JSON.stringify(value)); };
const notesIn = (key: string) => kept<Work>(key)?.payload.notes;
const waitingNotes = (key: string) => (kept<Work[]>(key) ?? []).map((snap) => snap.payload.notes);
const page = () => window as { __erpLastStructuredData?: Record<string, unknown> };

/** 저장된 주문의 메모를 고쳐 작업본을 남긴다. */
async function editNotes({ type, wait }: Desk, notes: string) {
  type(NOTES, notes);
  await wait(700);
}

/** 메모를 고치고 새로 고쳐 이어쓸지 묻는 띠를 띄운다. change 로 남은 작업본을 손볼 수 있다. */
async function leaveEdit(desk: Desk, change: (snap: Work) => unknown = (snap) => snap) {
  await editNotes(desk, '먼저 쓰던 글');
  put(KEY.edit, change(kept<Work>(KEY.edit)!));
  await desk.reload(EDIT);
}

/** [저장]을 눌러 저장을 끝낸다. during 은 저장이 오가는 사이에 하는 일이다. */
async function save(desk: Desk, during?: () => void) {
  tell('erp:order-saving');
  during?.();
  Object.assign(window, { __erpLastMutationVersion: 6 });
  tell('erp:order-saved');
  await desk.wait(0);
}

/** 새 주문의 작업본. */
const work = (word: string, ts: number, order_id = 0) => ({ ts, order_id, payload: { draft_token: word, notes: word, structured_data: null } });

/** 새 주문을 쓰다가 서버에 초안을 남기고 새로 고친다. more 를 주면 끊긴 동안 이 기기에만 더 쓴다. */
async function leaveDraft(desk: Desk, more?: string) {
  desk.type(NAME, '홍길동');
  await desk.wait(2500);
  if (more) {
    desk.server.online = false;
    desk.type(NOTES, more);
    await desk.wait(3000);
    desk.server.online = true;
  }
  await desk.reload(ADD);
}

/** 주소에 part 가 든 요청의 답을 바꾼다. */
function answerWith(desk: Desk, part: string, given: (times: number) => Record<string, unknown> | null) {
  const own = desk.server.answer.bind(desk.server);
  let times = 0;
  desk.server.answer = (url, options) => (url.includes(part) ? given(++times) : null) ?? own(url, options);
}

describe('저장된 주문에서 고친 것으로 보는 것', () => {
  it.each([
    ['단계에 딸린 기록', { workflow: { stage: 'RECEIVED', history: ['접수'] } }],
    ['입금 확인', { payment: { deposit_confirmed: true } }],
    ['잔금 결제수단', { payment: { balance_method: '현금' } }],
    ['담당자 배정', { assignments: { owner: '김철수' } }],
  ])('%s 만 바뀌면 고친 것이 아니다', async (_, change) => {
    const { last } = await same(EDIT, () => { Object.assign(page().__erpLastStructuredData!, change); });
    expect(last.dirty).toEqual([false, false]);
  });

  it('초안에서 이어진 주문은 입금 확인도 고친 것이다', async () => {
    const { last } = await same(EDIT, () => { Object.assign(page().__erpLastStructuredData!, { payment: { deposit_confirmed: true } }); },
      (server) => { Object.assign(server.orders[31]!.structured_data as object, { meta: { draft: true } }); });
    expect(last.dirty).toEqual([true, true]);
  });

  it('화면의 표식만 새로 지으면 고친 것이 아니다', async () => {
    const { last } = await same(EDIT, () => { Object.assign(window, { __ERP_DRAFT_REQUEST_TOKEN: '새 표식' }); });
    expect(last.dirty).toEqual([false, false]);
  });

  it('시공 담당자를 고치면 작업본을 남긴다', async () => {
    const { last } = await same(EDIT, async ({ type, wait }) => { type('#erp-construction-workers', '이영희'); await wait(700); });
    expect(KEY.edit in last.kept).toBe(true);
  });

  it('견적서 손줄을 합계에 넣을지만 바꿔도 고친 것이다', async () => {
    const rows = (affects_total: boolean) => ({ estimate_preview: { manual_rows: [{ product_name: '선반', affects_total }] } });
    const { last } = await same(EDIT, () => { Object.assign(page().__erpLastStructuredData!, rows(true)); },
      (server) => { Object.assign(server.orders[31]!.structured_data as object, rows(false)); });
    expect(last.dirty).toEqual([true, true]);
  });

  it('메모 끝의 빈칸과 지방 시공 방식도 그대로 적는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      desk.type('#erp-regional-construction-type', '협력사 시공');
      await editNotes(desk, '끝에 빈칸  ');
      const { notes, construction_type } = kept<Work>(KEY.edit)!.payload;
      return [notes, construction_type];
    });
    expect(result).toEqual(['끝에 빈칸  ', '협력사 시공']);
  });
});

it('견적서 손줄에 금액만 적어도 새 주문에 쓴 것이 있다고 본다', async () => {
  const { last } = await same(ADD, async ({ type, wait }) => {
    Object.assign(window, { __erpLastStructuredData: { estimate_preview: { manual_rows: [{ amount: '1000' }] } } });
    type('#erp-manager', '홍길동');
    await wait(2500);
  });
  expect(saves(last)).toHaveLength(1);
});

describe('답을 안 한 작업본에 저장한 것을 옮겨 적을 때', () => {
  it('둘 다 같은 값으로 고쳤으면 번호를 옮긴다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await leaveEdit(desk);
      desk.type(NOTES, '먼저 쓰던 글');
      await save(desk);
      return kept<Work[]>(EDIT_WAITING)![0]!.base_version;
    });
    expect(result).toBe(6);
  });

  it('작업본에 없는 칸을 저장이 바꿨으면 번호를 옮기지 않는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await leaveEdit(desk, ({ payload, ...snap }) => ({ ...snap, payload: { ...payload, received_date: undefined } }));
      desk.type('#erp-received-date', '2026-03-05');
      await save(desk);
      return kept<Work[]>(EDIT_WAITING)![0]!.base_version;
    });
    expect(result).toBe(5);
  });

  it('더 옛 버전을 보고 쓴 작업본의 번호는 옮기지 않는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await leaveEdit(desk, (snap) => ({ ...snap, base_version: 3 }));
      desk.type(NAME, '이영희');
      await save(desk);
      return kept<Work[]>(EDIT_WAITING)![0]!.base_version;
    });
    expect(result).toBe(3);
  });

  it('단가를 다시 계산한 시각만 다르면 같은 칸으로 본다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      const priced = () => {
        let time = Date.now();
        Object.assign(window, {
          ERP_SPEC_PICKER_ENABLED: true,
          ErpSpecCalc: { collectPricing: (_: HTMLElement, item: Record<string, unknown>) => { item.pricing = { computed_at: ++time }; } },
        });
        el('#erp-items').innerHTML = '<div class="erp-item-row"><input data-erp="product_name" value="붙박이장"></div>';
        desk.autosave.recaptureBaseline();
      };
      priced();
      await leaveEdit(desk);
      priced();
      desk.type('#erp-items input', '선반');
      await save(desk);
      const [snap] = kept<{ base_version: number; payload: { structured_data: { items: { product_name: string }[] } } }[]>(EDIT_WAITING)!;
      return [snap!.base_version, snap!.payload.structured_data.items[0]!.product_name];
    });
    expect(result).toEqual([6, '선반']);
  });

  it('화면을 옮겼다 돌아와 저장해도 정리는 한 번만 한다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await leaveEdit(desk);
      await desk.go({ order: 0, html: '<p>주문 목록</p>', loaded: false });
      await desk.go(EDIT);
      desk.type(NOTES, '새로 쓴 글');
      await save(desk);
      return [kept<Work[]>(EDIT_WAITING)![0]!.base_version, waitingNotes(EDIT_WAITING)];
    });
    expect(result).toEqual([5, ['먼저 쓰던 글']]);
  });
});

describe('저장이 끝난 뒤', () => {
  it('사람이 쓰지 않고 값만 바뀌면 떠날 때 적지 않고, 다시 쓰면 적는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      await save(desk);
      el(NOTES).value = '저절로 바뀜';
      tell('beforeunload', window);
      const quiet = kept(KEY.edit);
      await editNotes(desk, '다시 고침');
      return [quiet, notesIn(KEY.edit)];
    });
    expect(result).toEqual([null, '다시 고침']);
  });

  it('저장하는 사이에 값이 저절로 바뀐 것은 작업본으로 남기지 않는다', async () => {
    const { last } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      await save(desk, () => { el(NOTES).value = '저절로 바뀜'; });
    });
    expect(last.kept).toEqual({});
  });

  it('저장하는 사이에 더 쓴 글은 한 번만 적는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await save(desk, () => { desk.type(NOTES, '더 씀'); });
      const at = kept<Work>(KEY.edit)!.ts;
      await desk.wait(1000);
      return kept<Work>(KEY.edit)!.ts - at;
    });
    expect(result).toBe(0);
  });

  it('새 주문은 저장하는 사이에 더 썼어도 떠날 때 다시 보내지 않는다', async () => {
    const { last } = await same(ADD, async (desk) => {
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
      await save(desk, () => { desk.type(NOTES, '더 씀'); });
      tell('beforeunload', window);
    });
    expect(last.sent.filter((row) => (row as unknown[])[0] === '띄워 보냄')).toEqual([]);
  });

  it('다른 창이 기다리는 자리로 옮겨 둔 이 화면의 작업본도 지운다', async () => {
    const { last } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      put(EDIT_WAITING, [kept(KEY.edit)]);
      await save(desk);
    });
    expect(last.kept).toEqual({});
  });

  it.each([['그 주문을 새로 쓰던 글이면 지운다', { payload: {} }, false], ['글이 없는 것은 건드리지 않는다', {}, true]])('새 주문 자리의 것이 %s', async (_, more, stays) => {
    const { last } = await same(EDIT, async (desk) => {
      put(KEY.add, { ts: 1, order_id: 31, ...more });
      await save(desk);
    });
    expect(KEY.add in last.kept).toBe(stays);
  });
});

describe('저장을 쉬는 때', () => {
  it('주문서를 끄면 저장된 주문도 적지 않는다', async () => {
    const { last } = await same(EDIT, async ({ type, wait }) => {
      type(NOTES, '고침');
      Object.assign(window, { ERP_ORDER_ENABLED: false });
      hide('hidden');
      await wait(1000);
    });
    expect(last.kept).toEqual({});
  });

  it('손을 멈춘 때부터 다시 센다', async () => {
    const { result } = await same(EDIT, async ({ type, wait }) => {
      const seen: unknown[] = [];
      for (const [notes, ms] of [['하나', 400], ['둘', 400], ['둘', 300]] as const) {
        if (ms === 400) type(NOTES, notes);
        await wait(ms);
        seen.push(notesIn(KEY.edit));
      }
      return seen;
    });
    expect(result).toEqual([undefined, undefined, '둘']);
  });

  it('[저장]을 누른 뒤에는 불러도 초안을 보내지 않는다', async () => {
    const { last } = await same(ADD, async ({ type, autosave }) => {
      type(NAME, '홍길동');
      tell('erp:order-saving');
      await autosave.saveServer();
    });
    expect(saves(last)).toEqual([]);
  });

  it('빈 새 주문은 남의 작업본을 지우지 않는다', async () => {
    const { last } = await same(ADD, async ({ type, wait }) => {
      put(KEY.add, work('다른 창', 1));
      type(NAME, ' ');
      await wait(700);
    });
    expect(KEY.add in last.kept).toBe(true);
  });
});

describe('서버 초안에 적을 때', () => {
  it('이미 초안이 있으면 비운 것도 적고, 떠날 때도 보낸다', async () => {
    const { last } = await same(ADD, async ({ type, wait }) => {
      type(NAME, '홍길동');
      await wait(2500);
      type(NAME, '');
      await wait(2500);
      tell('beforeunload', window);
    });
    expect(saves(last).map((one) => one.order_id)).toEqual([0, 501]);
    expect(last.sent.filter((row) => (row as unknown[])[0] === '띄워 보냄')).toHaveLength(1);
  });

  it('답을 기다리는 사이에 주문 번호가 바뀌었으면 덮지 않는다', async () => {
    const { last } = await same(ADD, async ({ server, type, wait }) => {
      server.slow = 1000;
      type(NAME, '홍길동');
      await wait(2600);
      Object.assign(window, { ORDER_ID: 900 });
      await wait(1500);
    });
    expect(last.order[0]).toBe(900);
  });

  it('거절당한 글은 다시 이어지면 또 보낸다', async () => {
    const { last } = await same(ADD, async ({ server, type, wait }) => {
      server.refuse = true;
      type(NAME, '홍길동');
      await wait(2500);
      server.refuse = false;
      tell('online', window);
      await wait(10);
    });
    expect(saves(last)).toHaveLength(2);
  });

  it('따로 둔 글은 다시 이어져도 보내지 않는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      desk.server.online = false;
      desk.type(NAME, '김철수');
      await desk.wait(3000);
      press(RESUME);
      await desk.wait(500);
      const before = desk.server.version;
      desk.server.online = true;
      tell('online', window);
      await desk.wait(500);
      return desk.server.version - before;
    });
    expect(result).toBe(0);
  });
});

describe('기다리는 작업본', () => {
  it('다른 창이 치운 것을 되살리지 않는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await leaveEdit(desk);
      const [first] = kept<Work[]>(EDIT_WAITING)!;
      put(EDIT_WAITING, [first, { ...first, ts: 1, payload: { ...first!.payload, draft_token: '둘째', notes: '둘째 글' } }]);
      await desk.reload(EDIT);
      const both = waitingNotes(EDIT_WAITING);
      put(EDIT_WAITING, [first]);
      press(DISCARD);
      return [both, waitingNotes(EDIT_WAITING), asking()];
    });
    expect(result).toEqual([['먼저 쓰던 글', '둘째 글'], [], true]);
  });

  it('이 화면이 지금 쓰는 글은 안내하지도 옮기지도 않는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      desk.server.online = false;
      desk.type(NAME, '김철수');
      await desk.wait(1000);
      desk.server.online = true;
      press(DISCARD);
      await desk.wait(100);
      return [asking(), !!kept(KEY.add), kept(ADD_WAITING)];
    });
    expect(result).toEqual([false, true, null]);
  });

  it('같은 글이 두 자리에 있으면 하나만 남긴다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '새것');
      const snap = kept<Work>(KEY.edit)!;
      put(EDIT_WAITING, [{ ...snap, ts: 1, payload: { ...snap.payload, notes: '옛것' } }]);
      await desk.reload(EDIT);
      return waitingNotes(EDIT_WAITING);
    });
    expect(result).toEqual(['새것']);
  });

  it('따로 둔 글을 맨 앞에 두고, 불러오지 못한 것을 버리면 그 글부터 묻는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      put(ADD_WAITING, [work('하나', 20, 501), work('둘', 10)]);
      await desk.reload(ADD);
      answerWith(desk, '/autosave', () => ({ success: false }));
      answerWith(desk, '/orders/501/structured', (times) => (times === 1 ? { success: true, structured_data: { meta: { draft: true } } } : { success: false }));
      desk.type(NOTES, '방금 쓴 글');
      await desk.wait(1000);
      press(RESUME);
      await desk.wait(500);
      const all = waitingNotes(ADD_WAITING);
      desk.shot();
      press(DISCARD);
      await desk.wait(10);
      const left = waitingNotes(ADD_WAITING);
      press(DISCARD);
      await desk.wait(10);
      return [all, left, waitingNotes(ADD_WAITING)];
    });
    expect(result).toEqual([['방금 쓴 글', '하나', '둘'], ['방금 쓴 글', '둘'], ['둘']]);
  });

  it('할인 금액만 적은 글도 안내한다', async () => {
    const { result } = await same(ADD, async (desk) => {
      const snap = work('할인', 10);
      put(ADD_WAITING, [{ ...snap, payload: { ...snap.payload, notes: '', structured_data: { payment: { discount: 5000 } } } }]);
      await desk.reload(ADD);
      return asking();
    });
    expect(result).toBe(true);
  });

  it('저장 공간이 차서 못 옮긴 글을 버리면 쓰던 자리에서 지운다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '먼저 쓰던 글');
      const own = localStorage;
      vi.stubGlobal('localStorage', {
        getItem: (key: string) => own.getItem(key), removeItem: (key: string) => { own.removeItem(key); },
        setItem: () => { throw new Error('참'); }, key: (at: number) => own.key(at), get length() { return own.length; },
      });
      await desk.reload(EDIT);
      const before = [asking(), !!kept(KEY.edit)];
      press(DISCARD);
      vi.unstubAllGlobals();
      return [before, kept(KEY.edit)];
    });
    expect(result).toEqual([[true, true], null]);
  });
});

describe('이어쓰기와 버리기', () => {
  it('방금 쓴 글을 따로 두었으면 안내를 6초 보여 주고, 이어쓴 글은 한 번만 적는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await leaveEdit(desk);
      desk.type(NOTES, '방금 쓴 글');
      press(RESUME);
      await desk.wait(10);
      const at = kept<Work>(KEY.edit)!.ts;
      await desk.wait(4000);
      const shown = !el('#erp-autosave-indicator').classList.contains('d-none');
      return [shown, kept<Work>(KEY.edit)!.ts - at, waitingNotes(EDIT_WAITING)];
    });
    expect(result).toEqual([true, 0, ['방금 쓴 글']]);
  });

  it('서버 초안을 버리면 이 기기에 더 쓴 글도 버린다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await leaveDraft(desk, '끊긴 동안');
      const before = waitingNotes(ADD_WAITING);
      press(DISCARD);
      await desk.wait(100);
      return [before, waitingNotes(ADD_WAITING), asking()];
    });
    expect(result).toEqual([['끊긴 동안'], [], false]);
  });

  it('방금 쓴 글이 서버에 갔으면 이 기기의 글은 새 초안으로 이어 쓴다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      put(ADD_WAITING, [work('먼저 쓰던 글', 10)]);
      await desk.reload(ADD);
      desk.type(NAME, '김철수');
      await desk.wait(2500);
      press(RESUME);
      await desk.wait(500);
      desk.shot();
      const order = [Reflect.get(window, 'ORDER_ID'), Reflect.get(window, '__erpLastMutationVersion')];
      desk.type(NAME, '이영희');
      await desk.wait(2500);
      return order;
    });
    expect(result).toEqual([0, null]);
    expect(saves(last).map((one) => one.order_id)).toEqual([0, 0]);
  });

  it('서버에 초안이 있는지 알아보는 동안에는 적지 않는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      put(ADD_WAITING, [work('먼저 쓰던 글', 10, 77)]);
      await desk.reload(ADD);
      desk.server.slow = 5000;
      press(RESUME);
      await desk.wait(10);
      desk.type(NAME, '김철수');
      await desk.wait(1000);
      const during = kept(KEY.add);
      await desk.wait(15000);
      return during;
    });
    expect(result).toBeNull();
  });

  it.each([['얹을 글이 남았으면 아직 적지 않는다', '끊긴 동안', false], ['얹을 글이 없으면 적는다', undefined, true]])('불러오는 중에 양식이 다 찼을 때 %s', async (_, more, writes) => {
    const { result } = await same(ADD, async (desk) => {
      await leaveDraft(desk, more);
      desk.server.slow = 5000;
      press(RESUME);
      await desk.wait(10);
      tell(LOADED);
      desk.type(NAME, '김철수');
      await desk.wait(1000);
      const during = !!kept(KEY.add);
      await desk.wait(20000);
      return during;
    });
    expect(result).toBe(writes);
  });

  it('다른 때에 양식이 찼다고 알려도 불러오는 일은 이어진다', async () => {
    await same(ADD, async (desk) => {
      await leaveDraft(desk, '끊긴 동안');
      tell(LOADED);
      press(RESUME);
      await desk.wait(500);
    });
  });

  it('방금 쓴 글을 따로 두고도 못 불러오면 그 글의 초안으로 돌아간다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      desk.type(NAME, '김철수');
      await desk.wait(2500);
      const names = ['ORDER_ID', '__ERP_DRAFT_REQUEST_TOKEN', '__erpLastMutationVersion'];
      const before = names.map((name) => Reflect.get(window, name));
      answerWith(desk, '/structured', () => ({ success: false }));
      press(RESUME);
      await desk.wait(500);
      return [before, names.map((name) => Reflect.get(window, name)), asking()];
    });
    const [before, after, asked] = result as unknown[];
    expect(after).toEqual(before);
    expect(asked).toBe(true);
  });
});

describe('늦게 시작할 때', () => {
  it.each(['다시 부르면', '탭을 열면'])('주문서를 끈 채 열었어도 켠 뒤 %s 지켜본다', async (how) => {
    const { last } = await same({ order: 31, loaded: false, enabled: false }, async (desk) => {
      await desk.wait(12000);
      Object.assign(window, { ERP_ORDER_ENABLED: true, __erpStructuredLoadSucceeded: true });
      if (how === '탭을 열면') tell('shown.bs.tab', el('#erp-order-tab'));
      else desk.autosave.start();
      await editNotes(desk, '고침');
    });
    expect(KEY.edit in last.kept).toBe(true);
  });

  it('주문서가 아닌 화면에서 먼저 돌았으면 주문서로 옮겨도 시작하지 않는다', async () => {
    const { last } = await same({ order: 0, html: '<p>주문 목록</p>', enabled: false, draft: false }, async (desk) => {
      Object.assign(window, { ERP_ORDER_ENABLED: true });
      await desk.go(EDIT);
      Object.assign(window, { __erpStructuredLoadSucceeded: true });
      await desk.wait(300);
      await editNotes(desk, '고침');
    });
    expect(last.kept).toEqual({});
  });

  it('주문 번호가 8.5초쯤 뒤에 생겨도 지켜본다', async () => {
    const { last } = await same({ order: 0, loaded: false, draft: false }, async (desk) => {
      await desk.wait(8200);
      Object.assign(window, { ORDER_ID: 31, __erpStructuredLoadSucceeded: true });
      await desk.wait(300);
      await editNotes(desk, '고침');
    });
    expect(KEY.edit in last.kept).toBe(true);
  });

  it('화면을 아직 그리는 중이면 다 그린 뒤 시작한다', async () => {
    const { shots } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      Object.defineProperty(document, 'readyState', { configurable: true, value: 'loading' });
      await desk.reload(ADD);
      desk.shot();
      Reflect.deleteProperty(document, 'readyState');
      tell('DOMContentLoaded');
      await desk.wait(10);
      desk.shot();
    });
    expect(shots.slice(1, 3).map((one) => one.html.includes('display: none'))).toEqual([true, false]);
  });
});
