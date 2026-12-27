/** 수집 관리 · 모두 다시 읽기 · 글자 크기와 띠. */

import { expect, it } from 'vitest';
import { HOME, PAGE, REFUSALS, desk, ok, page, posts, pressEach } from './parts';
import { same, type Reply } from './twin';

const RUN = desk('', '<button id="wb-run-now">지금 수집</button><p id="wb-run-result"></p>');

it('지금 수집은 끝날 때까지 지켜본다', async () => {
  const states: Reply[][] = [
    [ok({ rev: 'a' }), ok({ rev: 'b', last_summary: '새 주문 2건' })], [ok({ rev: 'b' })], [ok({ rev: 'b', last_error: '연결 안 됨' })], ['cut'], [{ status: 500, html: '' }],
  ];
  for (const state of states) {
    const seen = await same({ html: RUN, answers: { [`POST ${HOME}run`]: ok({ rev: 'a' }), [`GET ${HOME}run-state`]: state, [PAGE]: page(RUN) } },
      async (side) => { await side.click('#wb-run-now'); await side.wait(3500); await side.wait(95000); });
    expect(posts(seen)).toEqual([`${HOME}run {}`]);
  }
  for (const reply of [ok({}), ok(null), ...REFUSALS.map(([, one]) => one)]) {
    await same({ html: RUN, answers: { [`POST ${HOME}run`]: reply } }, (side) => side.click('#wb-run-now'));
  }
});

const PAST = desk('', '<input id="wb-backfill-from"><input id="wb-backfill-to"><button id="wb-backfill-run">가져오기</button><p id="wb-backfill-note"></p>');

it('지난 기간은 두 날짜를 모두 골라야 보낸다', async () => {
  expect(posts(await same({ html: PAST }, (side) => side.click('#wb-backfill-run')))).toEqual([]);
  const states: Reply[][] = [
    [ok({ running: true }), ok({ running: true, done_through: '2026-08-02T00:00:00' }), ok({ running: false, rev: 'b', last_summary: { collected: 3, skipped: 2, pending_review: 1 } })],
    [ok({ running: false, rev: 'b', last_error: '막힘', done_through: '2026-08-02' })], [ok({ running: false, rev: 'b', last_error: '막힘' })],
    [ok({ running: false, rev: 'b' })], [ok({ running: false, rev: 'a' })], ['cut'],
  ];
  for (const state of states) {
    const seen = await same({ html: PAST, answers: { [`POST ${HOME}backfill`]: ok({ rev: 'a' }), [`GET ${HOME}backfill-state`]: state, [PAGE]: page(PAST) } }, async (side) => {
      await side.fill('#wb-backfill-from', '2026-08-01');
      await side.fill('#wb-backfill-to', '2026-08-03');
      await side.click('#wb-backfill-run');
      for (const ms of [5500, 5000, 5000]) await side.wait(ms);
    });
    expect(posts(seen)).toEqual([`${HOME}backfill {"from":"2026-08-01","to":"2026-08-03"}`]);
  }
  for (const [, reply] of REFUSALS) {
    await same({ html: PAST, answers: { [`POST ${HOME}backfill`]: reply } }, async (side) => {
      await side.fill('#wb-backfill-from', '2026-08-01');
      await side.fill('#wb-backfill-to', '2026-08-03');
      await side.click('#wb-backfill-run');
    });
  }
});

it('지난 기간이 끝내 안 끝나면 그만 묻는다', async () => {
  await same({ html: PAST, answers: { [`POST ${HOME}backfill`]: ok(null), [`GET ${HOME}backfill-state`]: ok({ running: true }) } }, async (side) => {
    await side.fill('#wb-backfill-from', '2026-08-01');
    await side.fill('#wb-backfill-to', '2026-08-03');
    await side.click('#wb-backfill-run');
    await side.wait(910000);
  });
});

it('만료일은 고르자마자 저장한다', async () => {
  const html = desk('', '<button id="wb-expiry-edit">고치기</button><input id="wb-expiry-input" class="d-none"><p id="wb-expiry-note"></p>');
  for (const reply of [ok({ expires_on: '2027-01-01', days_left: 108 }), ok({ expires_on: '2027-01-01', days_left: null }), ...REFUSALS.map(([, one]) => one)]) {
    const seen = await same({ html, answers: { [`POST ${HOME}app-expiry`]: reply, [PAGE]: page(html) } }, async (side) => {
      await side.click('#wb-expiry-edit');
      await side.fill('#wb-expiry-input', '', 'change');
      await side.fill('#wb-expiry-input', '2027-01-01', 'change');
      await side.click('#wb-expiry-edit');
    });
    expect(posts(seen)).toHaveLength(1);
  }
});

const ALL = desk('', '<button id="wb-refresh-all" data-count="58" data-eta="약 1분">모두 다시 읽기</button><button id="wb-refresh-all-phone">모두</button>');
const QUEUED = { queued: 2, link_ids: [11, 12], since: '2026-09-15T12:00:00+09:00' };

it('모두 다시 읽기는 몇 집인지 묻고 보낸다', async () => {
  expect(posts(await same({ html: ALL, confirms: [false] }, (side) => side.click('#wb-refresh-all')))).toEqual([]);
  const progress = `GET ${HOME}triage/refresh-progress`;
  for (const states of [[ok({ pending: true, total: 2, done: 1 }), ok({ pending: false, total: 2, done: 2 })], ['cut', ok({ pending: false })], [ok({ pending: true, total: 0, done: 0 })]] as Reply[][]) {
    await same({ html: ALL, answers: { [`POST ${HOME}refresh-all`]: ok(QUEUED), [progress]: states, [PAGE]: page(ALL) } },
      async (side) => { await side.click('#wb-refresh-all-phone'); await side.wait(3500); await side.wait(3000); await side.wait(300000); });
  }
  const replies = [ok({ queued: 0 }), ok({ queued: 0, skipped_done: 3, skipped_recent: 2 }), ok({ skipped_recent: 2 }), ok(null), ok({ queued: 3 }), ok({ queued: 3, link_ids: [1] })];
  for (const reply of [...replies, ...REFUSALS.map(([, one]) => one)]) {
    await same({ html: ALL.replace(/data-count="58" data-eta="약 1분"/, ''), answers: { [`POST ${HOME}refresh-all`]: reply } },
      async (side) => { await side.click('#wb-refresh-all'); await side.wait(3500); });
  }
});

it('정리를 기다리는 옛 주문은 묻지 않고 다시 읽는다', async () => {
  const html = desk('', '<button id="wb-origin-refresh-all">다시 읽기</button>');
  const more = { answers: { [`GET ${HOME}triage/refresh-progress`]: ok({ pending: false }) } };
  await pressEach(html, `POST ${HOME}origin-cleanup/refresh`, (side) => side.click('#wb-origin-refresh-all'), ok(QUEUED), more);
  await pressEach(html, `POST ${HOME}origin-cleanup/refresh`, (side) => side.click('#wb-origin-refresh-all'), ok({ queued: 0 }));
});

it('다른 사람이 돌리는 다시 읽기도 끝까지 따라간다', async () => {
  const html = desk('', '<p id="wb-refresh-all-running" data-total="10" data-done="3"></p>');
  const lists: Reply[][] = [
    [ok({ running: true, total: 10, done: 5, actor: '김철수' }), ok({ running: true, total: 0, done: 5 }), ok({ running: false })], ['cut'], [ok({ running: true, total: 10, done: 99 })],
  ];
  for (const states of lists) {
    await same({ html, answers: { [`GET ${HOME}triage/refresh-running`]: states, [PAGE]: page(desk('')) } },
      async (side) => { for (const ms of [3500, 3000, 3000, 300000]) await side.wait(ms); });
  }
});

it.each([undefined, '1.15', '1.5', '9'])('글자 크기는 고른 것을 기억하고 끝에서 멈춘다: %s', async (saved) => {
  const html = '<button id="wb-fs-down">작게</button><b id="wb-fs-now"></b><button id="wb-fs-up">크게</button>';
  await same({ html, storage: saved ? { 'foms.naverWorkbench.fontScale': saved } : {} }, async (side) => {
    for (const one of ['up', 'up', 'up', 'up', 'down', 'down', 'down', 'down']) await side.click(`#wb-fs-${one}`);
  });
});

it('알림 띠를 펴면 안의 띠도 펴지고, 화면을 새로 받아도 펴진 채다', async () => {
  const html = desk('<button id="wb-refresh" data-link-id="11">다시</button>',
    '<button id="wb-alerts-toggle" aria-expanded="false">알림</button><div id="wb-alerts-body"><details class="wb-ghost"></details><details></details></div>');
  await same({ html, answers: { [`POST ${HOME}11/refresh`]: ok({}), [`GET ${HOME}triage/fulfillment-state`]: ok({ rev: 'b', sync_at: '2' }), [PAGE]: page(html) } }, async (side) => {
    await side.click('#wb-alerts-toggle');
    await side.click('#wb-refresh');
    await side.wait(2500);
    await side.click('#wb-alerts-toggle');
  });
});

it('화면을 새로 받지 못하면 새로고침한다', async () => {
  const html = desk('<button id="wb-refresh" data-link-id="11">다시</button>');
  for (const reply of ['<title>로그인</title>', ...REFUSALS.map(([, one]) => one)]) {
    const seen = await same({ html, answers: { [`POST ${HOME}11/refresh`]: ok({}), [`GET ${HOME}triage/fulfillment-state`]: ok({ rev: 'b', sync_at: '2' }), [PAGE]: reply } },
      async (side) => { await side.click('#wb-refresh'); await side.wait(2500); });
    expect(seen).toContain('새로고침');
  }
});
