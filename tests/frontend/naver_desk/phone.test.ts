/** 휴대폰의 상세 · 더 보기 · 묻는 창. 막대의 이름과 실제로 열린 집이 어긋나면 다른 집에 일을 보낸다. */

import { expect, it } from 'vitest';
import { HOME, PAGE, REFUSALS, STATE, desk, ok, page, posts } from './parts';
import { same, type Reply, type Setup, type Side } from './twin';

const PANE = `GET ${HOME}triage/pane`;
const PHONE: Partial<Setup> = { isPhone: true };
const BADGES = '[{&quot;text&quot;:&quot;취소 요청&quot;},null,{&quot;text&quot;:&quot;발송기한 9/17&quot;}]';

const ACTS = `<div class="wb-acts"><button id="wb-dispatch" data-bs-toggle="modal" title="지금은 못 보냅니다" disabled>발송</button>
  <button id="wb-cancel" class="btn btn-outline-danger" title="환불까지 갑니다">취소</button><button id="wb-refresh" data-link-id="12" data-phone-label="네이버에서 다시 읽기"
  title="네이버에 아무것도 보내지 않습니다(조회만) — 최신 상태만 봅니다">다시  읽기</button>
  <button id="wb-review-done" data-link-ids="12">확인 완료</button><button id="wb-confirm" data-link-id="12" data-bs-toggle="modal">발주확인</button>
  <button id="wb-return" disabled title="지금은 못 보냅니다">반품</button><button id="wb-create" disabled title="이미 만들었습니다">주문 만들기</button></div>`;

function pane(id: number, name: string, acts = ACTS): string {
  return `<section id="wb-pane" tabindex="-1" data-row-kind="ship" data-row-can="발송하기" data-row-link-ids="${id}" data-amount-total="1250000" data-row-badges="${BADGES}">
    <p id="wb-pane-ack"></p><header class="wb-detail__head" data-link-id="${id}"><h2 class="wb-detail__title"><span class="fw-semibold"> ${name} </span></h2></header>
    <details class="wb-mno" open>번호</details>${acts}</section>`;
}

const QUEUE = desk('').replace(/<section[\s\S]*<\/section>/, '');
const SHEETS = `<dialog id="wb-more"><h3 id="wb-more-title" tabindex="-1"></h3><ul id="wb-more-list"></ul><button id="wb-more-close" class="wb-hsheet__close">닫기</button></dialog>
  <dialog id="wb-ask" class="wb-ask"><h3 id="wb-ask-title" tabindex="-1"></h3><p id="wb-ask-who"></p><ul id="wb-ask-facts"></ul><button id="wb-ask-go"></button>
  <button id="wb-ask-cancel" class="wb-hsheet__dismiss"></button></dialog>`;

function phone(inside: string): string {
  return `<header class="wb-bar--head" inert>머리</header>${QUEUE}<style></style><div class="wb-side"><div id="wb-layer"><button id="wb-pane-back">‹ 목록</button><b id="wb-layer-name" tabindex="-1"></b>
    <i id="wb-layer-state"></i><i id="wb-layer-meta"></i><i id="wb-layer-pos"></i><button id="wb-layer-prev">앞</button><button id="wb-layer-next">뒤</button>${inside}
    <button id="wb-layer-primary"></button><button id="wb-more-open">더 보기</button></div><p>옆</p></div>${SHEETS}<div class="modal" id="m"></div>`;
}

const HTML = phone(pane(11, '홍길동'));
const ANSWERS: Setup['answers'] = { [PANE]: [pane(12, '김철수'), pane(13, '이영희'), pane(12, '김철수')], [PAGE]: page(HTML) };
const open = (side: Side): Promise<void> => side.click('a[data-link-id="12"]');

it('줄을 누르면 상세가 열리고 목록으로 돌아온다', async () => {
  for (const rects of [[], [['a.wb-row', { top: -50, bottom: -10 }]], [['a.wb-row', { top: 10, bottom: 9000 }]]] as Setup['rects'][]) {
    await same({ html: HTML, ...PHONE, answers: ANSWERS, rects }, async (side) => {
      await open(side);
      await side.back({ wbLinkId: '11' }, `${HOME}triage`);
      await side.back({ wbLinkId: '11' }, `${HOME}triage`);
      await side.back({ wbLinkId: '12', wbLayer: true }, `${HOME}triage?link_id=12`);
      await side.click('#wb-pane-back');
      await side.wait(100);
    });
  }
});

it.each<[string, unknown]>([['남의 기록', { other: 1 }], ['기록 없음', null], ['목록에 없는 집', { wbLinkId: '77', wbLayer: true }], ['번호 없는 상세', { wbLinkId: '', wbLayer: true }]])(
  '휴대폰 뒤로가기: %s', async (_name, state) => {
    await same({ html: HTML, ...PHONE, answers: ANSWERS }, (side) => side.back(state, `${HOME}triage?link_id=12`));
  },
);

it('상세를 못 받으면 열지 않는다', async () => {
  for (const [, reply] of REFUSALS) await same({ html: HTML, ...PHONE, answers: { [PANE]: reply } }, open);
  await same({ html: phone('<section id="wb-pane"></section>'), ...PHONE }, (side) => side.click('#wb-pane-back'));
});

it.each<[string, unknown]>([['새로 들어옴', null], ['새로고침', { wbLinkId: '11', wbLayer: true }]])('상세 주소로 바로 들어온다: %s', async (_name, state) => {
  await same({ html: HTML, ...PHONE, url: `${HOME}triage?link_id=11&tab=all`, state, answers: ANSWERS }, async (side) => {
    await side.click('#wb-layer-next');
    await side.width(false);
    await side.width(true);
  });
  await same({ html: phone('<section id="wb-pane"></section>'), ...PHONE, url: `${HOME}triage?link_id=11` }, (side) => side.width(false));
});

it('앞뒤 집으로 넘어가고, 끝에서는 멈춘다', async () => {
  const seen = await same({ html: HTML, ...PHONE, answers: ANSWERS }, async (side) => {
    await open(side);
    for (const way of ['next', 'next', 'prev', 'prev', 'prev']) await side.click(`#wb-layer-${way}`);
  });
  expect(seen.filter((line) => line.startsWith('요청')).length).toBeGreaterThan(3);
});

it('넘어가려던 집이 목록에서 사라졌으면 막대만 다시 그린다', async () => {
  await same({ html: HTML, ...PHONE, answers: ANSWERS }, async (side) => {
    await open(side);
    document.querySelector('a[data-link-id="13"]')?.remove();
    await side.click('#wb-layer-next');
  });
});

it('막대의 단추는 본래 단추를 대신 누른다', async () => {
  await same({ html: HTML, ...PHONE, answers: ANSWERS }, async (side) => {
    await open(side);
    await side.click('#wb-layer-primary');
    await side.fire('#m', 'hidden.bs.modal');
    document.querySelector<HTMLButtonElement>('#wb-confirm')?.setAttribute('disabled', '');
    await side.click('#wb-layer-primary');
  });
});

const MORE_KEYS = ['wb-refresh', 'wb-review-done', 'wb-cancel', 'wb-dispatch'];

it.each(MORE_KEYS)('더 보기에서 %s 을 누른다', async (id) => {
  for (const wait of [100, 400]) {
    const seen = await same({ html: HTML, ...PHONE, answers: { ...ANSWERS, [`POST ${HOME}12/refresh`]: ok({ rev: 'a' }), [`POST ${HOME}12/review`]: ok({}), [STATE]: ok({ rev: 'b', sync_at: '2' }) } }, async (side) => {
      await open(side);
      await side.click('#wb-more-open');
      await side.wait(wait);
      await side.click(`#wb-more-list [data-proxy-for="${id}"]`);
      if (wait < 350 || !id.startsWith('wb-re')) return;
      await side.click('#wb-ask-go');
      await side.wait(1100);
      await side.click('#wb-ask-go');
      await side.wait(4000);
    });
    expect(posts(seen)).toHaveLength(wait > 350 && id.startsWith('wb-re') ? 1 : 0);
  }
});

it('묻는 동안 다른 집으로 넘어갔거나 그만두면 보내지 않는다', async () => {
  const ask = async (side: Side): Promise<void> => {
    await open(side);
    await side.click('#wb-more-open');
    await side.wait(400);
    await side.click('#wb-more-list [data-proxy-for="wb-refresh"]');
    await side.wait(1100);
  };
  const ways: ((side: Side) => Promise<void>)[] = [
    async (side) => { await side.click('#wb-ask-cancel'); await side.click('#wb-ask-go'); },
    async (side) => { await side.click('a[data-link-id="13"]'); await side.click('#wb-ask-go'); },
    async (side) => { await side.back({ wbLinkId: '11' }, `${HOME}triage`); await side.click('#wb-ask-go'); },
    async (side) => { document.querySelector('.wb-detail__head')?.setAttribute('data-link-id', '99'); document.querySelector('#wb-pane')?.setAttribute('data-row-link-ids', '99'); await side.wait(1); },
    async (side) => { await side.click('#wb-ask', { clientX: 500, clientY: 500 }); await side.click('#wb-ask-go'); },
  ];
  for (const way of ways) {
    const seen = await same({ html: HTML, ...PHONE, answers: ANSWERS }, async (side) => { await ask(side); await way(side); });
    expect(posts(seen)).toEqual([]);
  }
});

it('받는 동안에는 막대와 더 보기가 눌리지 않는다', async () => {
  await same({ html: HTML, ...PHONE, answers: ANSWERS }, async (side) => {
    await open(side);
    const going = side.click('a[data-link-id="13"]');
    document.querySelector<HTMLElement>('#wb-more-open')?.click();
    document.querySelector<HTMLElement>('#wb-layer-primary')?.click();
    await going;
  });
});

it('묻는 창이 없는 화면에서는 바로 한다', async () => {
  const html = HTML.replace('id="wb-ask"', '');
  const seen = await same({ html, ...PHONE, answers: { ...ANSWERS, [`POST ${HOME}12/refresh`]: { status: 409, body: { success: false } } } }, async (side) => {
    await open(side);
    await side.click('#wb-more-open');
    await side.wait(400);
    await side.click('#wb-more-list [data-proxy-for="wb-refresh"]');
  });
  expect(posts(seen)).toHaveLength(1);
});

it('일이 끝나 화면을 새로 받아도 보던 상세가 남고, 고른 집이 없으면 목록으로 간다', async () => {
  for (const fresh of [HTML, phone('<section id="wb-pane"></section>')]) {
    await same({ html: HTML, ...PHONE, answers: { ...ANSWERS, [PAGE]: page(fresh), [`POST ${HOME}12/refresh`]: ok({ rev: 'a' }), [STATE]: ok({ rev: 'b', sync_at: '2' }) } }, async (side) => {
      await open(side);
      await side.click('#wb-refresh');
      await side.wait(3000);
    });
  }
});

const ADMIN = `<button id="wb-asheet-open">수집 관리</button><dialog id="wb-asheet"><h3 id="wb-asheet-title" tabindex="-1"></h3><div id="wb-asheet-slot"></div>
  <button id="wb-asheet-close" class="wb-hsheet__close">닫기</button></dialog><div id="wb-ingest-status"><div class="wb-ingest__cell"><b class="wb-ingest__phone"> 9분 전 </b>
  <button id="wb-run-now">지금 수집</button><p id="wb-run-result"></p></div><input id="wb-backfill-from"><input id="wb-backfill-to"><button id="wb-backfill-run">가져오기</button><p id="wb-backfill-note"></p></div>`;

it('수집 관리 카드는 창 안으로 옮겼다가 닫으면 제자리로 간다', async () => {
  for (const inSheet of [true, false]) {
    const seen = await same({ html: `${QUEUE}${ADMIN}${SHEETS}`, ...PHONE, answers: { [`POST ${HOME}run`]: { status: 409, body: { success: false } } } }, async (side) => {
      if (inSheet) await side.click('#wb-asheet-open');
      await side.click('#wb-run-now');
      await side.wait(400);
      await side.click('#wb-run-now');
      await side.wait(1100);
      await side.click('#wb-ask-go');
      if (inSheet) { await side.click('#wb-asheet-close'); await side.click('#wb-asheet-open'); }
    });
    expect(posts(seen)).toHaveLength(1);
  }
});

it.each([['2026-08-01', '2026-08-03'], ['2026-08-03', '2026-08-01'], ['2026-08-01', '']])('지난 기간은 며칠인지 묻는다: %s ~ %s', async (from, to) => {
  const seen = await same({ html: `${QUEUE}${ADMIN}${SHEETS}`, answers: { [`POST ${HOME}backfill`]: { status: 409, body: { success: false } } as Reply } }, async (side) => {
    await side.fill('#wb-backfill-from', from);
    await side.fill('#wb-backfill-to', to);
    await side.click('#wb-backfill-run');
    await side.wait(1100);
    if (to) await side.click('#wb-ask-go');
  });
  expect(posts(seen)).toHaveLength(to ? 1 : 0);
});

it('이력의 상태 창은 닫기 · 바깥 누르기로 닫고 가장자리는 닫지 않는다', async () => {
  const html = '<button id="wb-hsheet-open">상태</button><dialog id="wb-hsheet"><h3 id="wb-hsheet-title" tabindex="-1"></h3><button id="wb-hsheet-close">닫기</button></dialog>';
  await same({ html, ...PHONE, rects: [['#wb-hsheet', { top: 100, bottom: 400, left: 0, right: 300 }]] }, async (side) => {
    await side.click('#wb-hsheet-open');
    await side.click('#wb-hsheet', { clientX: 10, clientY: 110 });
    await side.click('#wb-hsheet', { clientX: 10, clientY: 90 });
    await side.click('#wb-hsheet-open');
    await side.click('#wb-hsheet-close');
    await side.click('#wb-hsheet-close');
  });
});
