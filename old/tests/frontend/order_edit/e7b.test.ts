// @vitest-environment happy-dom
/** 견적서 불러오기 · 직접 넣은 줄 · 그림 뜨기 · 보내기 · 칸 너비가 옛 스크립트와 같은지 본다. */
import { expect, it } from 'vitest';
import { asked } from './old-shared';
import { el, press, put } from './e3-8-both';
import { Broken, Late, type Desk, type World, each, page, pane, same } from './e7b-both';

const company = (name: string) => ({ name, ceo: '홍길동', business_number: '000-00-00000', address: '서울 어딘가 1', phone: '02-000-0000', customer_center: '1500-0000' });
const bank = (name: string) => ({ bank: name, account: '000-000', holder: '홍길동', notice: '입금 안내' });
const item = (name: string, more: object = {}) => ({ product_name: name, spec: '2400*600', color: '흰색', quantity: 2, amount: 500000, ...more });
const row = (id: string, after: number) => ({ id, after_index: after, product_name: `줄 ${id}`, spec: '가', color: '나', quantity: '1', amount: '10', affects_total: false });
const sheet = (more: object = {}) => ({
  success: true,
  data: {
    estimate_number: 'E-1', is_lahom: true, factory2: false, customer_name: '이영희', customer_phone: '010-0000-0000', site_address: '서울 어딘가 2',
    company_info: company('가 회사'), company_info_variants: { default: company('가 회사'), factory2: company('나 회사') },
    payment_info: bank('가은행'), payment_info_variants: { default: bank('가은행'), factory2: bank('나은행') },
    items: [item('붙박이장'), item('신발장', { amount: 0, unit_price: 7000 }), item('', { spec: '', color: '', quantity: 0, amount: 0 })],
    estimate_preview: { manual_rows: [row('a', -1), row('b', 0)] },
    total_amount: 1000000, deposit_amount: 100000, balance_amount: 900000, ...more,
  },
});
const world = (more: World = {}) => () => ({ sheets: [sheet()], ...more });
const saved = { success: true, mutation_version: 3, structured_data: { parties: { customer: { name: '이영희' } }, items: [] } };

/** 주문을 다 읽은 다음 견적서 탭을 연다. */
const showTab = async (desk: Desk, ms = 100) => { el('#erp-estimate-tab').dispatchEvent(new Event('shown.bs.tab')); await desk.settle(ms); };
const open = (step: (desk: Desk) => unknown = () => undefined) => async (desk: Desk) => {
  await desk.settle(500);
  await showTab(desk);
  desk.shot('견적서 엶');
  await step(desk);
};
const fetched = (all: unknown[], part: string) => all.filter((one) => JSON.stringify(one).startsWith(`["fetch","`) && JSON.stringify(one).includes(part)).length;
const named = (all: unknown[], name: string) => all.filter((one) => (one as unknown[])[0] === name);
const last = <T>({ shots }: { shots: T[] }) => shots[shots.length - 1];
const nameCustomer = (name = '이영희') => { el('#erp-customer-name').value = name; };

it('견적서를 받아 채우고, 다시 열면 받지 않는다', async () => {
  const result = await same(page(), open(async (desk) => { await showTab(desk); desk.shot('다시 엶'); }), world());
  expect(result.text).toContain('가 회사');
  expect(result.text).toContain('₩7,000');
  expect(fetched(result.asked, '/estimate-preview')).toBe(1);
});

it('빈 견적서도 채우고 품목이 없으면 줄 더하기 단추만 둔다', async () => {
  for (const answer of [{ success: true, data: {} }, { success: true }, sheet({ items: [], estimate_preview: null, company_info: null }),
    sheet({ items: [], estimate_preview: { manual_rows: [row('a', -1)] } }), sheet({ items: [item('손', { source: 'manual', id: 'm' }), item('장')], estimate_preview: null })]) {
    await same(page(), open(), world({ sheets: [answer] }));
  }
});

it('받지 못하면 까닭을 보이고 다시 열면 다시 받는다', async () => {
  for (const [bad, words] of [[new Broken(500), '비었다'], [{ success: false, error: '권한이 없습니다.' }, '권한이 없습니다.'],
    [{ success: false }, '견적서 데이터를 불러올 수 없습니다.'], [new Error('끊김'), 'fetch error']] as const) {
    const result = await same(page(), open(async (desk) => { await showTab(desk); desk.shot('다시 엶'); }), world({ sheets: [bad, sheet()] }));
    expect(result.text).toContain(words);
    expect(fetched(result.asked, '/estimate-preview')).toBe(2);
  }
});

it('받는 동안에는 기다리는 표시만 보인다', async () => {
  const late: Late[] = [];
  await same(page(), open(async (desk) => {
    Reflect.get(window, 'erpInvalidateEstimateCache')();
    await showTab(desk);
    desk.shot('받는 중');
    late[late.length - 1]!.give();
    await desk.settle();
  }), () => {
    late.push(new Late(sheet()));
    return { sheets: [sheet(), late[late.length - 1]] };
  });
});

it('저장을 기다리는 사이에 앞서 부탁한 견적서가 오면 또 받지 않는다', async () => {
  let late: Late[] = [];
  const result = await same(page(), async (desk) => {
    await desk.settle(500);
    await showTab(desk);
    nameCustomer();
    await showTab(desk);
    late[0]!.give();
    await desk.settle();
    desk.shot('견적서 옴');
    late[1]!.give();
    await desk.settle();
  }, () => {
    late = [new Late(sheet()), new Late({ success: false, error: '저장 못 함' })];
    return { sheets: [late[0]], answers: { '/structured': [late[1]] } };
  });
  expect(fetched(result.asked, '/estimate-preview')).toBe(1);
});

it('저장하는 동안 탭을 거듭 열어도 옛것과 같은 만큼 받는다', async () => {
  await same(page(), open(async (desk) => {
    nameCustomer();
    put('#erp-field', '2');
    for (let turn = 0; turn < 3; turn += 1) el('#erp-estimate-tab').dispatchEvent(new Event('shown.bs.tab'));
    await desk.settle(3000);
  }), world({ answers: { '/structured': [saved] } }));
});

it('아직 저장하지 않은 주문 · 주문서를 쓰지 않는 화면 · 탭이나 견적서가 없는 화면', async () => {
  for (const html of [page({ id: 0 }), page({ id: 0, draft: true }), page({ enabled: false })]) {
    expect(fetched((await same(html, open(), world())).asked, '/estimate-preview')).toBe(0);
  }
  await same(page({ id: 0 }), open(async (desk) => { nameCustomer(); put('#erp-field', '2'); await showTab(desk, 3000); }), world({ answers: { '/structured': [saved] } }));
  await same(page({}, '<p>견적서 없음</p>'), (desk) => desk.settle(), world());
  await same(page({}, '<button id="erp-estimate-tab"></button>'), open(), world());
});

it('문서를 아직 읽는 중이면 다 읽은 뒤에 붙는다', async () => {
  await same(page(), async (desk) => { await showTab(desk); desk.shot('읽는 중'); desk.ready(); await open()(desk); }, world({ loading: true }));
});

it('주문서를 고치고 열면 먼저 저장하고, 손님 이름이 없으면 저장하지 않는다', async () => {
  for (const [name, times] of [['이영희', 1], ['  ', 0]] as const) {
    const result = await same(page(), open(async (desk) => {
      asked.length = 0;
      put('#erp-other', '1');
      await showTab(desk);
      desk.shot('상관없는 칸');
      expect(fetched(asked, '/estimate-preview')).toBe(0);
      for (const id of ['#erp-free-input-text', '#erp-free-input-amount', '#erp-field']) {
        nameCustomer(name);
        put(id, '2');
        await showTab(desk, 3000);
        desk.shot(id);
      }
    }), world({ answers: { '/structured': [saved] } }));
    expect(fetched(result.asked, '/estimate-preview')).toBe(3);
    expect(result.asked.filter((one) => /structured","(PUT|POST|PATCH)/.test(JSON.stringify(one))).length > 0).toBe(times > 0);
  }
});

it('저장이 막혀도 서버에 있던 견적서를 보인다', async () => {
  const result = await same(page(), open(async (desk) => {
    nameCustomer();
    put('#erp-field', '2');
    await showTab(desk, 5000);
  }), world({ answers: { '/structured': [saved, new Error('끊김')] } }));
  expect(fetched(result.asked, '/estimate-preview')).toBeGreaterThan(1);
});

it('제2공장으로 바꾸면 회사와 계좌만 바뀌고, 받아 둔 것을 잊으면 다시 받는다', async () => {
  const call = (name: string, ...given: unknown[]) => (Reflect.get(window, name) as (...all: unknown[]) => void)(...given);
  const step = open(async (desk) => {
    for (const [name, on] of [['erpApplyEstimateFactory2Variant', true], ['erpApplyEstimatePaymentVariant', false], ['erpApplyEstimateFactory2Variant', 1]] as const) {
      call(name, on);
      desk.shot(`${name} ${on}`);
    }
    call('erpInvalidateEstimateCache');
    call('erpApplyEstimateFactory2Variant', false);
    desk.shot('잊음');
    await showTab(desk);
  });
  const result = await same(page(), step, world());
  expect(result.text).toContain('나은행');
  expect(fetched(result.asked, '/estimate-preview')).toBe(2);
  await same(page(), step, world({ sheets: [sheet({ is_lahom: false, factory2: true, company_info_variants: null, payment_info_variants: null })] }));
});

it('끼워 넣은 견적서는 탭을 열지 않아도 한 번 받고 넓은 견적서를 보인다', async () => {
  const alone = await same(page(), (desk) => desk.settle(500), world({ embedded: true, phone: true }));
  expect(fetched(alone.asked, '/estimate-preview')).toBe(1);
  await same(page(), async (desk) => { await showTab(desk, 10); await desk.settle(500); }, world({ embedded: true }));
});

it('줄을 더하고 고치고 지우면 잠깐 뒤 한 번 저장한다', async () => {
  const result = await same(page(), open(async (desk) => {
    nameCustomer();
    asked.length = 0;
    press('[data-est-add-after-index="1"] i');
    await desk.settle(100);
    desk.shot('더함');
    put('.erp-est-manual-row[data-est-manual-id^="mr_"] [data-est-manual-field="product_name"]', '새 줄');
    put('[data-est-manual-id="a"] [data-est-manual-field="spec"]', '3000');
    desk.shot('고침');
    await desk.settle(550);
    desk.shot('아직');
    expect(fetched(asked, '/structured')).toBe(0);
    await desk.settle(3000);
    desk.shot('저장');
    press('[data-est-delete-manual-id="b"]');
    desk.shot('지움');
    press('#est-items-empty');
    await desk.settle(3000);
    await showTab(desk, 3000);
  }), world({ answers: { '/structured': [saved] } }));
  expect(result.text).toContain('새 줄');
  expect(result.shots.find((shot) => shot.name === '지움')?.html).not.toContain('data-est-manual-id="b"');
});

it('줄을 고치고 저장되기 전에 탭을 다시 열면 새로 받는다', async () => {
  const result = await same(page(), open(async (desk) => {
    put('[data-est-manual-id="a"] [data-est-manual-field="spec"]', '3000');
    desk.shot('고침');
    await showTab(desk);
  }), world({ phone: true }));
  expect(fetched(result.asked, '/estimate-preview')).toBe(2);
  expect(named(result.shots.find((shot) => shot.name === '고침')!.asked, '놓아줌')).toHaveLength(1);
});

it('맨 위 더하기 단추 · 저장이 안 될 때', async () => {
  await same(page(), open(async (desk) => {
    nameCustomer();
    press('[data-est-add-after-index="-1"]');
    await desk.settle(5000);
  }), world({ sheets: [sheet({ items: [], estimate_preview: null })], answers: { '/structured': [saved, new Error('끊김')] } }));
});

it('휴대폰에서는 그림을 떠서 보이고 누르면 크게 보인다', async () => {
  const result = await same(page(), open(async (desk) => {
    press('#est-mobile-preview');
    desk.shot('크게');
    for (const key of ['a', 'Enter', ' ']) {
      const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
      el('#est-mobile-preview').dispatchEvent(event);
      expect(event.defaultPrevented).toBe(key !== 'a');
    }
    desk.shot('글쇠');
    put('#erp-field', '2');
    desk.shot('고쳐서 버림');
    press('#est-mobile-preview');
    await desk.settle();
    desk.shot('새로 떠서 크게');
    await showTab(desk);
  }), world({ phone: true }));
  expect(last(result)?.html).toContain('blob:');
  expect(named(result.asked, '창 띄움')).toHaveLength(4);
});

it('그림을 뜨지 못하면 까닭을 적고 견적서를 그대로 보인다', async () => {
  for (const [more, words] of [[{ captures: ['fail', 'ok'] }, '만들 수 없어'], [{ brokenImage: true }, '표시 중 오류']] as [World, string][]) {
    const result = await same(page(), open(async (desk) => {
      press('#est-mobile-preview');
      await desk.settle();
      desk.shot('누름');
      await desk.turnTo(false);
      desk.shot('넓힘');
      await desk.turnTo(true);
    }), world({ phone: true, ...more }));
    expect(result.shots[1]?.html).toContain(words);
  }
});

it('받아 둔 것을 잊은 채 너비를 바꾸면 그림 대신 보이던 것도 옛것과 같다', async () => {
  const forget = () => { Reflect.get(window, 'erpInvalidateEstimateCache')(); };
  for (const more of [{ captures: ['fail'] }, { iphone: true }, { iphone: true, captures: ['fail'] }] as World[]) {
    for (const first of [true, false]) {
      await same(page(), open(async (desk) => {
        if (first) forget();
        press('#btn-est-export');
        await desk.settle();
        if (!first) forget();
        for (const phone of [false, true]) { await desk.turnTo(phone); desk.shot(`좁음 ${phone}`); }
      }), world({ phone: true, ...more }));
    }
  }
});

it('그림을 뜨는 사이에 받아 둔 것을 잊고 그림도 뜨지 못하면 견적서를 보인다', async () => {
  await same(page(), open(async (desk) => {
    press('#est-mobile-preview');
    Reflect.get(window, 'erpInvalidateEstimateCache')();
    await desk.settle();
    for (const phone of [false, true]) { await desk.turnTo(phone); desk.shot(`좁음 ${phone}`); }
  }), world({ phone: true, captures: ['fail', 'fail'] }));
});

it('그림을 뜨는 동안 다시 열어도 한 번만 뜬다', async () => {
  const result = await same(page(), open(async (desk) => {
    asked.length = 0;
    press('#est-mobile-preview');
    el('#erp-estimate-tab').dispatchEvent(new Event('shown.bs.tab'));
    el('#erp-estimate-tab').dispatchEvent(new Event('shown.bs.tab'));
    await desk.settle();
  }), world({ phone: true }));
  expect(named(result.asked, '그림 뜸')).toHaveLength(1);
});

it('아이폰은 견적서를 보이고 그림을 미리 뜨지 않는다', async () => {
  const result = await same(page(), open(async (desk) => { press('#est-mobile-preview'); await desk.settle(); }), world({ phone: true, iphone: true }));
  expect(named(result.asked, '그림 뜸')).toHaveLength(0);
});

it('창 너비를 바꾸면 견적서와 그림이 서로 바뀐다', async () => {
  const result = await same(page(), async (desk) => {
    await desk.settle(500);
    await desk.turnTo(true);
    desk.shot('받기 전');
    await desk.turnTo(false);
    await showTab(desk);
    for (const phone of [true, false]) { await desk.turnTo(phone); desk.shot(`좁음 ${phone}`); }
  }, world());
  expect(named(result.asked, '그림 뜸')).toHaveLength(1);
});

const exportNow = open(async (desk) => {
  press('#btn-est-export');
  desk.shot('저장 중');
  await desk.settle();
  desk.shot('저장됨');
  await desk.settle(1500);
});

it('PC 는 그림 파일로 내려받는다', async () => {
  const result = await same(page(), exportNow, world());
  expect(named(result.asked, '내려받음')).toHaveLength(1);
  expect(named(result.asked, '놓아줌')).toHaveLength(1);
  expect((await same(page(), exportNow, world({ captures: ['fail'] }))).alerts).toEqual(['이미지 저장 중 오류가 발생했습니다.\n이미지 생성 실패']);
  const gone = open(async (desk) => { el('#est-document').remove(); press('#btn-est-export'); await desk.settle(); });
  expect((await same(page(), gone, world())).alerts).toEqual(['견적서가 로드되지 않았습니다.']);
  const numbered = open(async (desk) => { el('#est-estimate-number').textContent = '  '; press('#btn-est-export'); await desk.settle(); });
  expect(JSON.stringify((await same(page(), numbered, world())).asked)).toContain('견적서.png');
});

it('아이폰은 창에 띄우고 사진에 저장 단추로 공유한다', async () => {
  const share = open(async (desk) => {
    for (let turn = 0; turn < 2; turn += 1) {
      press('#btn-est-export');
      await desk.settle();
      desk.shot('창');
      press('#btn-est-preview-save');
      desk.shot('누름');
      await desk.settle();
      desk.shot('공유');
    }
    delete el('#btn-est-preview-save').dataset.estImageUrl;
    press('#btn-est-preview-save');
  });
  const alerts: unknown[] = [];
  for (const kind of ['ok', 'no', 'abort', 'fail', undefined] as const) {
    const result = await same(page(), share, world({ phone: true, iphone: true, ...(kind ? { share: kind } : {}) }));
    alerts.push(result.alerts.length);
    expect(result.text).toContain(kind ? '공유 시트' : '길게 눌러');
    expect(named(result.asked, '공유')).toHaveLength(kind === 'no' || !kind ? 0 : 2);
  }
  expect(alerts).toEqual([0, 2, 0, 2, 0]);
  expect((await same(page(), exportNow, world({ phone: true, iphone: true, captures: ['fail'] }))).text).toContain('캡처가 지연되어');
});

const push = open(async (desk) => {
  Reflect.set(window, '__erpLastMutationVersion', 1);
  press('#btn-est-channel-push');
  desk.shot('보내는 중');
  await desk.settle();
  desk.shot('보냄');
  await desk.settle(2700);
  desk.shot('아직 보냄');
  await desk.settle(400);
});

it('채널톡에 보내고 3초 뒤 단추를 되돌린다', async () => {
  const result = await same(page(), push, world({ answers: { '/push-estimate': [{ success: true, base_mutation_version: 1, mutation_version: 2 }] } }));
  expect(fetched(result.asked, '/push-estimate')).toBe(1);
  expect(last(result)?.seen[1]).toBe(2);
  expect(result.text).toContain('전송완료');
  for (const [answer, words] of [[{ success: false, error: '방이 없습니다.' }, '방이 없습니다.'], [{ success: false, message: '안 됨' }, '안 됨'],
    [{ success: false }, '알 수 없는 오류'], [new Error('끊김'), '끊김']] as const) {
    expect(String((await same(page(), push, world({ answers: { '/push-estimate': [answer] } }))).alerts)).toContain(words);
  }
  expect(String((await same(page(), push, world({ captures: ['fail'] }))).alerts)).toContain('견적서 이미지 생성 실패');
  const unread = await same(page(), push, world({ answers: { 'blob:': [new Error('못 읽음')] } }));
  expect(String(unread.alerts)).toContain('못 읽음');
  expect(named(unread.asked, '놓아줌')).toHaveLength(1);
  expect(String((await same(page(), push, world({ captures: ['empty'] }))).alerts)).toContain('견적서 이미지 생성 실패');
  expect(String((await same(page(), push, world({ answers: { '/push-estimate': [new Error('')] } }))).alerts)).toContain('Error');
});

it('저장하지 않은 주문과 견적서가 없는 화면은 보내지 않는다', async () => {
  for (const html of [page({ id: 0 }), page({ id: 7, draft: true })]) {
    const result = await same(html, async (desk) => { await desk.settle(500); el<HTMLButtonElement>('#btn-est-channel-push').disabled = false; press('#btn-est-channel-push'); await desk.settle(); }, world());
    expect(fetched(result.asked, '/push-estimate')).toBe(0);
    expect(result.alerts).toHaveLength(1);
  }
  const gone = open(async (desk) => { el('#est-document').remove(); press('#btn-est-channel-push'); await desk.settle(); });
  expect((await same(page(), gone, world())).alerts).toEqual(['견적서가 로드되지 않았습니다.']);
});

const REFUSED = { success: false, error: '재전송 시 변경 내용을 적어 주세요.' };
const answerNote = async (desk: Desk, note: string) => {
  put('#erp-channel-push-resend-note', note);
  if (note) press('#erp-channel-push-resend-send-btn');
  else el('#erpChannelPushResendModal').dispatchEvent(new Event('hidden.bs.modal'));
  await desk.settle();
};

it('전에 보낸 적이 있으면 바뀐 내용을 먼저 묻는다', async () => {
  for (const note of ['색을 바꿈', '']) {
    const result = await same(page(), open(async (desk) => {
      press('#btn-est-channel-push');
      await desk.settle(3500);
      press('#btn-est-channel-push');
      await desk.settle();
      desk.shot('물음');
      await answerNote(desk, note);
    }), world({ answers: { '/push-estimate': [{ success: true }] } }));
    expect(fetched(result.asked, '/push-estimate')).toBe(note ? 2 : 1);
  }
});

it('다른 사람이 먼저 보냈으면 바뀐 내용을 묻고 한 번만 다시 보낸다', async () => {
  for (const [answers, note, times] of [[[REFUSED, { success: true }], '색을 바꿈', 2], [[REFUSED], '색을 바꿈', 2], [[REFUSED], '', 1]] as const) {
    const result = await same(page(), open(async (desk) => {
      press('#btn-est-channel-push');
      await desk.settle();
      desk.shot('거절');
      await answerNote(desk, note);
      desk.shot('답함');
      await desk.settle(3500);
    }), world({ answers: { '/push-estimate': [...answers] } }));
    expect(fetched(result.asked, '/push-estimate')).toBe(times);
  }
});

it('칸 너비를 끌어 남기고, 되돌리고, 좁은 화면에서는 손잡이를 뗀다', async () => {
  const result = await same(page(), open(async (desk) => {
    desk.shot('손잡이');
    desk.drag('spec', 300);
    desk.drag('name', 10);
    desk.shot('끌음');
    await showTab(desk);
    desk.shot('다시 엶');
    await desk.turnTo(true);
    await desk.turnTo(false);
    desk.shot('넓힘');
    press('#btn-est-reset-column-widths');
    desk.shot('되돌림');
    const page = window as unknown as Record<string, (on?: boolean) => unknown>; // noqa: FOMS1 — 옛 이름을 부른다
    for (const force of [false, true]) {
      localStorage.setItem('foms.estimatePane.columnWidths.v1', '{"spec":222}');
      asked.push(['처음부터', page.initEstimateTableColumns!(force)]);
      desk.shot(`처음부터 ${force}`);
    }
    el('#erp-estimate-items-table').style.minWidth = '900px';
    press('#btn-est-reset-column-widths');
    desk.shot('또 되돌림');
    for (let turn = 0; turn < 2; turn += 1) { window.dispatchEvent(new Event('resize')); await desk.settle(100); }
    await desk.settle(200);
    Reflect.set(window, 'innerWidth', 390);
    asked.push(['좁은 채로', page.initEstimateTableColumns!()]);
    desk.shot('좁은 채로');
    Reflect.set(window, 'innerWidth', 1400);
    asked.push(['다시 닮', page.refreshEstimateTableColumns!()]);
    page.setEstimateTableExportMode!(true);
    desk.shot('내보내기');
    page.setEstimateTableExportMode!(false);
  }), world());
  expect(result.shots.find((shot) => shot.name === '끌음')?.widths).toContain('"name":72,"spec":300');
});

it('남겨 둔 너비가 깨졌거나 일부만 있거나 손잡이 스크립트가 없어도 그린다', async () => {
  for (const more of [{ widths: '{깨짐' }, { widths: '3' }, { widths: '{"spec":250,"qty":1}' }, { noResizer: true }, { phone: true, widths: '{"spec":250}' }] as World[]) {
    await same(page(), open(), world(more));
  }
});

it('견적서가 보이는 채로 화면을 열면 바로 너비를 맞춘다', async () => {
  await same(page({}, pane.replace('id="est-viewport" class="erp-est-hidden"', 'id="est-viewport"')), (desk) => desk.settle(), world());
});

it('화면을 갈아 끼우면 새 견적서를 처음부터 받고 새 단추가 듣는다', async () => {
  const result = await same(page(), open(async (desk) => {
    desk.drag('spec', 300);
    await desk.swap(page());
    desk.shot('갈아 끼움');
    await open()(desk);
    press('[data-est-add-after-index="0"]');
    press('#btn-est-reset-column-widths');
    press('#btn-est-export');
    await desk.settle();
    desk.shot('새 화면');
  }), world());
  expect(fetched(result.asked, '/estimate-preview')).toBe(2);
});

it('떠난 화면의 답은 새 화면의 견적서를 받은 것으로 치지 않는다', async () => {
  const late: Late[] = [];
  const result = await same(page(), async (desk) => {
    await desk.settle(500);
    await showTab(desk);
    await desk.swap(page());
    late[late.length - 1]!.give();
    await desk.settle();
    desk.shot('늦은 답');
    await showTab(desk);
    desk.shot('새로 받음');
  }, () => {
    late.push(new Late(sheet({ items: [item('앞 화면')] })));
    return { sheets: [late[late.length - 1], sheet()] };
  });
  expect(fetched(result.asked, '/estimate-preview')).toBe(2);
});

it('저장을 기다리다 화면을 옮겨도 고친 줄을 저장한다', async () => {
  await same(page(), open(async (desk) => {
    nameCustomer();
    put('[data-est-manual-id="a"] [data-est-manual-field="spec"]', '3000');
    await desk.swap(page());
    nameCustomer();
    await desk.settle(3000);
    desk.shot('저장');
    await open()(desk);
    put('[data-est-manual-id="a"] [data-est-manual-field="spec"]', '4000');
    await desk.settle(3000);
  }), world({ answers: { '/structured': [saved] } }));
});

it('문서와 창 듣기는 화면을 갈아 끼워도 한 번만 건다', async () => {
  const { before, after } = await each(page(), open(async (desk) => {
    await desk.swap(page());
    await open()(desk);
    asked.length = 0;
    await desk.turnTo(true);
  }), world());
  expect([before.watching, after.watching]).toEqual([2, 1]);
  expect([named(before.asked, '그림 뜸').length, named(after.asked, '그림 뜸').length]).toEqual([2, 1]);
  expect(last(after)?.html).toBe(last(before)?.html.replace('blob:2', 'blob:1'));
});

it('화면을 떠나면 떠 둔 그림을 놓아주고 앞 화면의 손잡이는 창 크기를 듣지 않는다', async () => {
  const step = open(async (desk) => {
    await desk.swap(page());
    window.dispatchEvent(new Event('resize'));
  });
  const phone = await each(page(), step, world({ phone: true }));
  expect(named(phone.after.asked, '놓아줌')).toHaveLength(1);
  const wide = await each(page(), step, world());
  const [opened, end] = [wide.after.shots[1]!, last(wide.after)!];
  expect(named(end.asked, '손잡이 맞춤').length).toBe(named(opened.asked, '손잡이 맞춤').length);
});
