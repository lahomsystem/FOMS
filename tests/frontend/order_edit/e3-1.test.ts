/** 주문서의 글 · 금액 · 이름 · 결제 표시가 옛 스크립트와 똑같이 도는지 견준다. */
import './company-words';
import { beforeEach, expect, it, vi } from 'vitest';
import { loadNew, clean, same, sameEach, PAY, ORDERER, reset, type Step } from './old-shared';

beforeEach(reset);

it('저장된 시각을 한국 시각으로 바꾼다', async () => {
  vi.stubEnv('TZ', 'America/New_York'); // 보는 사람의 시계가 한국이 아니어도 같아야 한다
  const times = await sameEach(['2026-01-31T18:05:09', '2026-01-31 18:05', '2026-01-31T18:05:09+09:00', '2026-01-31T18:05Z', '내일 오후T몇 시쯤에 가겠습니다', '', null, undefined], (api, v) => api.erpToKstMinute(v));
  expect(times.slice(0, 3)).toEqual(['2026-02-01 03:05', '2026-02-01 03:05', '2026-01-31 18:05']);
});

it('참 · 거짓, 화면에 넣을 글, 전화번호를 다듬는다', async () => {
  await sameEach([true, false, 1, 0, 2, null, undefined, ' TRUE ', '1', 'yes', 'on', 'no', ''], (api, v) => api.erpBoolConfirmed(v));
  await sameEach(['<b>"가" & \'나\'</b>', '', null, undefined, '그냥 글'], (api, v) => api.escapeHtml(v as string));
  await sameEach(['0212345678', '01012345678', '0311234567', '021234567', '010-1234-5678 엄마', '', null, undefined], (api, v) => api.formatPhoneAuto(v));
  await sameEach(['010-1234-5678', '+82 (10) 1234.5678', '010 엄마', '', null], (api, v) => api.erpPhoneHasMemo(v ?? ''));
});

it('알림 창 스크립트가 먼저 건 글 다듬기가 있으면 그것을 쓴다', async () => {
  clean();
  const chat = (text: string) => `채팅 ${text}`;
  Reflect.set(window, 'escapeHtml', chat);
  expect((await loadNew()).escapeHtml).toBe(chat);
});

it('금액 칸을 숫자로 읽는다', async () => {
  await sameEach([null, undefined, 1200.6, -5, NaN, Infinity, '1,000원', '없음', '', { amount: '3,000' }, { raw: 40 }, { amount: 5, raw: 6 }, {}, { amount: { raw: '7' } }], (api, v) => api.erpCoerceAmount(v));
  await sameEach(['제작: 10,000\r\n배송：5,000\r설치 3000\n\n없음', ': 700', '2층：5,000', '메모:', '제작: 1: 2', '', null], (api, v) => api.erpSumFreeInputAmountFromText(v));
});

const documents = [
  null, undefined, {}, { payment: null, payments: null, totals: null },
  { payment: { deposit: '50,000', discount: 3000, cash_receipt: ' 010 ', balance_note: ' 현장 ', free_input: ' 배송: 1 ' }, payments: { deposit: 9 }, totals: { discount_amount: 8 } },
  { payment: { deposit: 0, discount: 0 }, payments: { deposit: { amount: 70000 }, cash_receipt: { value: ' 가 ' }, free_input: { raw: ' 나 ' } }, totals: { discount_amount: '1,500' } },
  { payment: { cash_receipt: null, balance_note: null, free_input: null }, payments: { cash_receipt: '옛', free_input: '옛' } },
  { payments: { cash_receipt: { raw: '다' }, free_input: { value: '라' } } },
  { payments: { cash_receipt: ' 마 ', free_input: ' 바 ' } },
  {
    payment: {
      discounts: [{ label: '할인', amount: 1 }], deposit_confirmed: 'true', deposit_confirmed_at: '가', deposit_confirmed_by: '홍길동', deposit_confirmed_by_user_id: 3,
      balance_confirmed: 1, balance_confirmed_at: '나', balance_confirmed_by: '김철수', balance_confirmed_by_user_id: 4, balance_method: 'custom', balance_method_text: '수표',
    },
  },
];

it('저장된 주문에서 결제 값을 읽는다', async () => {
  await sameEach(documents, (api, sd) => api.erpResolveDepositAmount(sd));
  await sameEach(documents, (api, sd) => api.erpResolveDiscountAmount(sd));
  await sameEach(documents, (api, sd) => api.erpResolveCashReceipt(sd));
  await sameEach(documents, (api, sd) => api.erpResolveBalanceNote(sd));
  await sameEach(documents, (api, sd) => api.erpResolveFreeInputText(sd));
  await sameEach(documents, (api, sd) => api.erpNormalizePaymentData(sd));
});

it('합계와 직접 입력 금액을 셈한다', async () => {
  const rows = [[100000, 30000, 5000, 2000], ['1,000', 5000, 0, null], [0, 0, 700, 0]] as const;
  const totals = await sameEach([...rows], (api, [items, deposit, discount, free]) => api.erpBuildTotals(items, deposit, discount, free));
  expect(totals[0]).toMatchObject({ contract_total: 102000, balance_amount: 67000, shipping_price: 97000 });
  const { result } = await same('<input id="erp-free-input-amount" value="12,000원">', (api) => api.erpParseFreeInputAmount());
  expect(result).toBe(12000);
});

it('이름과 주소를 나누고 합친다', async () => {
  await sameEach(['홍길동(2번, 3번), 김철수', '홍)길동,(이영희', '', null, undefined], (api, v) => api.erpSplitNamesOutsideParens(v, ',\n'));
  const names = [' 홍길동 ,김철수\n홍길동(1, 2)', ['홍길동', ' 홍길동', null, { name: '김철수' }, { text: '이영희' }, { value: '박민수' }, {}], '', null, undefined];
  await sameEach(names, (api, v) => api.erpNormalizeConstructionWorkers(v));
  await sameEach(names, (api, v) => api.erpFormatConstructionWorkers(v));
  await sameEach([['서울 103동', '103동'], ['서울 ', ' 103동 '], ['', '2층'], ['서울', ''], [null, undefined]] as const, (api, [full, detail]) => api.erpJoinSiteAddress(full, detail));
  await sameEach([
    null, {}, { parties: null }, { parties: { manager: '홍길동/김철수' } }, { parties: { manager: { name: '김철수', names: ['홍길동', '김철수'] } } },
    { parties: { manager: { name: '이영희', names: ['홍길동'] } } }, { parties: { manager: { name: '홍길동, 김철수', names: ['홍길동'] } } },
    { parties: { manager: { name: '', names: ['홍길동'] } } }, { parties: { manager: { name: '홍길동' } } },
  ], (api, sd) => api.erpManagerNamesFromSd(sd));
});

it('결제 그림을 고른다', async () => {
  const icons = { depositConfirmed: '가', depositUnconfirmed: '나', balanceConfirmed: '다', balanceUnconfirmed: '라' };
  for (const urls of [undefined, icons, { ...icons, balanceUnconfirmed: '' }]) {
    const { result } = await same('', (api, page) => {
      page.__ERP_PAYMENT_ICON_URLS = urls;
      return (['deposit', 'balance'] as const).flatMap((type) => [true, false].map((on) => api.erpPaymentIconSrc(type, on)));
    });
    expect(new Set(result as string[]).size).toBe(4);
  }
});

it('라홈의 예약금이 표준 금액이 아닐 때만 황금 동전을 보인다', async () => {
  const gold: Step = (api) => [70000, 50000, 400000, 0, '6만'].map((amount) => api.erpShouldShowLahomDepositGold(amount));
  expect((await same(ORDERER('라홈'), gold)).result).toEqual([true, false, false, false, true]);
  expect((await same(ORDERER('다른곳'), gold)).result).toEqual([false, false, false, false, false]);
  await same('', (api) => [...api.ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS]);
});

it('예약금과 잔금의 확인 표시를 그린다', async () => {
  const confirmed = {
    deposit_confirmed: true, deposit_confirmed_by: '홍길동', deposit_confirmed_at: '2026-01-31T18:05:09',
    balance_confirmed: 'true', balance_confirmed_by: '김철수', balance_confirmed_at: null,
  };
  const screens = ['70,000', '50000'].flatMap((amount) => ['라홈', '다른곳'].map((orderer) => (
    `${PAY('deposit')}${PAY('balance')}${ORDERER(orderer)}<input id="erp-deposit-amount" value="${amount}">`)));
  for (const html of [...screens, `${PAY('deposit')}${ORDERER('라홈')}`, '<button class="erp-payment-confirm-btn" data-payment-type="deposit"></button>', '']) {
    await same(html, (api, page) => {
      const drawn: unknown[] = [];
      page.erpRenderBalanceMethodUI = (data: unknown) => { drawn.push(data); };
      const steps = [confirmed, {}, confirmed].flatMap((marks) => (['deposit', 'balance'] as const).map((type) => {
        api.erpUpdatePaymentConfirmUI(type, marks);
        return document.body.innerHTML;
      }));
      return { drawn, steps };
    });
  }
  const { html } = await same(screens[0] ?? '', (api) => api.erpUpdatePaymentConfirmUI('deposit', confirmed));
  expect(html).toContain('title="확인됨 (홍길동 / 2026-02-01 03:05) - 클릭하여 취소"');
});

it('예약금 동전만 다시 그린다', async () => {
  const html = `${PAY('deposit')}${ORDERER('라홈')}<input id="erp-deposit-amount" value="70000">`;
  const saved = { payment: { deposit_confirmed_by: '홍길동', deposit_confirmed_at: '2026-01-31T18:05:09' } };
  for (const [screen, sd] of [[html, saved], [html.replace('data-confirmed="0"', 'data-confirmed="1"'), saved], [html.replace('data-confirmed="0"', 'data-confirmed="1"'), null], ['', saved]] as const) {
    await same(screen, (api, page) => { page.__erpLastStructuredData = sd; api.erpRefreshDepositCoinVisual(); });
  }
});
