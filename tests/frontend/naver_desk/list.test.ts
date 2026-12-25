/** 줄 고르기 · 옆 창 열기 · 찾기. 목록에서 고른 집과 옆 창의 집이 어긋나면 다른 집을 취소하게 된다. */

import { expect, it } from 'vitest';
import { HOME, PAGE, REFUSALS, desk, ok, page } from './parts';
import { same, type Reply, type Side } from './twin';

const PANE = `GET ${HOME}triage/pane`;
const BADGES = JSON.stringify([{ cls: 'bg-danger', text: '발송기한 9/17' }, {}]).replace(/"/g, '&quot;');

function pane(id: number, more = `data-row-badges="${BADGES}"`): string {
  return `<section id="wb-pane" data-row-kind="ship" data-row-can="발송하기" data-row-link-ids="99,${id}" ${more}><header class="wb-detail__head"></header>
    <p id="wb-offlist"></p><details class="wb-mno" open>번호</details><input data-phone-placeholder="짧은 말" placeholder="긴 말">
    <div class="modal show" id="wb-modal-confirm"></div></section>`;
}

const ROWS = desk('<p id="wb-offlist"></p><div class="modal show" id="wb-modal-cancel"></div>', '<div class="modal-backdrop"></div><p id="wb-visible"></p>').replace(/<span class="wb-row__name">([^<]*)<\/span>/g,
  '<span class="wb-row__name">$1</span><span class="wb-row__line3"><i class="badge">옛 배지</i><b class="wb-can wb-can--old">옛 말</b></span>')
  .replace(/class="wb-row"/g, 'class="wb-row wb-row--old" data-row-kind="old"')
  .replace(/data-link-id="(\d+)"/g, 'data-link-id="$1" data-find="집$1"');
const FIND = `<input id="wb-find"><p id="wb-find-note"></p><div id="wb-bulk"><input type="checkbox" id="wb-pick-all"></div>${ROWS}`;

it('줄을 누르면 옆 창만 바꾸고 주소를 남긴다', async () => {
  for (const reply of [pane(12), pane(12, ''), pane(12, 'data-row-badges="[]"'), pane(12, 'data-row-badges="x{"'), pane(12, 'data-row-badges="{}"'),
    pane(12).replace('data-row-kind="ship"', ''), pane(77), '<p>옆 창이 아님</p>', ...REFUSALS.map(([, one]) => one)]) {
    const seen = await same({ html: ROWS, answers: { [PANE]: reply } }, async (side) => {
      await side.click('a[data-link-id="12"]');
      await side.click('a[data-link-id="12"]');
    });
    expect(seen.filter((line) => line.startsWith('요청'))).toHaveLength(1);
  }
});

it('빠르게 두 줄을 누르면 나중에 누른 집만 연다', async () => {
  const seen = await same({ html: ROWS, answers: { [PANE]: [pane(12), pane(13)] } }, async (side) => {
    const first = side.click('a[data-link-id="12"]');
    const second = side.click('a[data-link-id="13"]');
    await Promise.all([first, second]);
  });
  expect(seen.filter((line) => line.startsWith('요청'))).toHaveLength(2);
});

it.each<[string, MouseEventInit]>([['가운데 단추', { button: 1 }], ['Ctrl', { ctrlKey: true }], ['⌘', { metaKey: true }], ['Shift', { shiftKey: true }], ['Alt', { altKey: true }]])(
  '%s 로 누르면 브라우저에 맡긴다', async (_name, init) => {
    expect(await same({ html: ROWS }, (side) => side.click('a[data-link-id="12"]', init))).toEqual([]);
  },
);

it('번호 없는 줄과 옆 창이 없는 화면에서는 보통 링크다', async () => {
  await same({ html: ROWS.replace(/data-link-id="12"/, '') }, (side) => side.click('a.wb-row:not([data-link-id])'));
  await same({ html: ROWS.replace('id="wb-pane"', '') }, (side) => side.click('a[data-link-id="12"]'));
});

it('고르는 칸을 눌러도 줄은 열리지 않는다', async () => {
  const seen = await same({ html: ROWS }, async (side) => { await side.click('.wb-pick[data-group-id="12"]'); await side.wait(100); });
  expect(seen).toEqual([]);
});

it('찾는 말로 줄을 좁히고 숨은 줄의 고름을 푼다', async () => {
  await same({ html: FIND }, async (side) => {
    await side.check('.wb-pick[data-group-id="12"]', true);
    await side.fill('#wb-find', ' 집13 ');
    await side.check('#wb-pick-all', true);
    await side.fill('#wb-find', '없는 말');
    await side.fill('#wb-find', '');
  });
});

it('찾던 말은 옆 창 주소와 새로 받은 화면에도 남는다', async () => {
  const seen = await same({
    html: `${FIND}<button id="wb-refresh" data-link-id="11">다시</button>`, url: `${HOME}triage?q=${encodeURIComponent('집1')}&link_id=11`,
    answers: { [PANE]: pane(12), [`POST ${HOME}11/refresh`]: ok({ rev: 'a' }), [`GET ${HOME}triage/fulfillment-state`]: ok({ rev: 'b', sync_at: '2' }), [PAGE]: page(FIND) },
  }, async (side) => {
    await side.click('a[data-link-id="12"]');
    await side.click('#wb-refresh');
    document.querySelector<HTMLInputElement>('#wb-find')?.focus();
    await side.wait(4000);
  });
  expect(seen.length).toBeGreaterThan(3);
});

it('이력 탭에서는 서버가 찾으므로 화면에서 좁히지 않는다', async () => {
  const press = async (side: Side): Promise<void> => { await side.fill('#wb-find', '집13'); await side.click('a[data-link-id="12"]'); };
  const html = `</div><div class="naver-workbench" data-active-tab="all">${FIND}`;
  await same({ html: html.replace('</div>', ''), url: `${HOME}triage?q=x`, answers: { [PANE]: pane(12) } }, press);
  await same({ html: FIND, root: 'data-active-tab="all"', url: `${HOME}triage?q=x`, answers: { [PANE]: pane(12) } }, press);
});

it.each<[string, unknown]>([['우리 기록', { wbLinkId: '12' }], ['집이 없는 기록', { wbLinkId: null }], ['남의 기록', { other: 1 }], ['기록 없음', null], ['목록에 없는 집', { wbLinkId: '77' }]])(
  '뒤로가기: %s', async (_name, state) => {
    await same({ html: ROWS, answers: { [PANE]: pane(12) } }, (side) => side.back(state, `${HOME}triage?link_id=12`));
  },
);

const HISTORY = `<a class="wb-hist-detail" href="/x" data-detail-id="31" data-customer="홍길동">원본</a><a class="wb-hist-detail two" href="/y" data-detail-id="32">원본</a>
  <div class="modal" id="wb-modal-detail"><b id="wb-detail-who"></b><div id="wb-detail-body"></div></div>`;

it('이력의 원본은 읽기만 하는 창으로 연다', async () => {
  const route = `GET ${HOME}triage/detail`;
  for (const reply of ['<p>원본</p>', ...REFUSALS.map(([, one]) => one)] as Reply[]) {
    await same({ html: HISTORY, answers: { [route]: reply } }, (side) => side.click('.wb-hist-detail'));
    await same({ html: HISTORY, answers: { [route]: [reply, '<p>둘째</p>'] } },
      async (side) => { await Promise.all([side.click('.wb-hist-detail'), side.click('.wb-hist-detail.two')]); });
  }
  await same({ html: HISTORY.replace('data-detail-id="31"', '') }, (side) => side.click('.wb-hist-detail'));
});
