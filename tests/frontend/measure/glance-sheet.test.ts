/** 휴대폰 목록의 아래 창이 옛 화면과 똑같이 열리고 닫히는지, 방문 기록을 똑같이 남기는지 본다. */
import { expect, test, vi } from 'vitest';
import { $, arrive, click, press, visit, type Visit } from './glance-page';

async function same(what: Visit): Promise<string[]> {
  const old = await visit('옛', what);
  const now = await visit('새', what);
  expect(now).toEqual(old);
  return now;
}

const go = (id: number) => () => { click(`[data-meas-glance-go="${id}"] .name`); };
const step = (dir: number) => () => { click(`[data-meas-sheet-step="${dir}"]`); };
const close = () => { click('.scrim'); };
const isOpen = (open: boolean) => () => { expect($('[data-meas-sheet]').hidden).toBe(!open); };
const SHEET = { measSheet: '3', fomsShellKeep: 1 };

test('줄을 누르면 카드를 옮겨 와 보이고 닫으면 돌려놓는다', async () => {
  const log = await same({
    state: { fomsErpShell: true },
    steps: [
      go(1), isOpen(true), () => {
        expect($('[data-meas-sheet-slot] #meas-card-1').textContent).toContain('사진 2');
        expect(document.querySelectorAll('[inert]').length).toBeGreaterThan(2);
        expect($('#modal').hasAttribute('inert')).toBe(false);
      },
      close, isOpen(false), () => {
        expect(document.querySelectorAll('[inert]')).toHaveLength(0);
        expect($('#cards').firstElementChild?.id).toBe('meas-card-1');
      },
      () => arrive({ fomsErpShell: true, fomsShellKeep: 1 }),
    ],
  });
  expect(log).toContain('pushState [{"fomsErpShell":true,"measSheet":"1","fomsShellKeep":1},null]');
  expect(log).toContain('back []');
});

test('이전 · 다음은 같은 담당의 주문만 넘기고 끝에서 멈춘다', async () => {
  const log = await same({
    steps: [go(1), step(1), step(1), () => { expect($('[data-meas-sheet-pos]').textContent).toBe('3 / 3'); }, step(1), step(-1), step(-1), step(-1), step(1), step(1), close],
  });
  expect(log.filter((line) => line.startsWith('replaceState')).length).toBeGreaterThan(5);
});

test('넘기는 단추에 있던 초점은 단추가 꺼지면 닫기로 간다', async () => {
  await same({ steps: [go(1), () => { $('[data-meas-sheet-step="1"]').focus(); }, step(1), step(1)] });
});

test('다른 담당 탭이나 접힌 묶음의 주문에서 닫아도 그 줄이 보인다', async () => {
  await same({ steps: [go(3), () => { click('[data-meas-glance-tab="홍길동"]'); }, close] });
});

test('창 안의 체크는 목록의 체크를 누른 것과 같다', async () => {
  const answer = () => Promise.resolve(new Response('{"success":true,"data":{"done":true}}'));
  await same({
    answer,
    steps: [
      go(1), () => { click('[data-meas-sheet-check]'); },
      () => vi.waitFor(() => expect($('[data-meas-visit-toggle="1"]').hasAttribute('aria-busy')).toBe(false)),
      () => { expect($('[data-meas-sheet-check-state]').textContent).toBe('다녀옴'); },
      go(4), () => { click('[data-meas-sheet-check]'); },
    ],
  });
});

test('새 탭으로 여는 누름과 카드가 없는 줄은 창을 열지 않는다', async () => {
  await same({
    steps: [
      () => { expect(click('[data-meas-glance-go="1"]', { ctrlKey: true })).toBe(true); }, isOpen(false),
      () => { $('#meas-card-2').remove(); }, go(2), isOpen(false),
    ],
  });
});

const photo = (attributes: string) => () => {
  document.body.insertAdjacentHTML('beforeend', `<div id="global-image-viewer" ${attributes}></div>`);
};

test('Esc 는 맨 위에 뜬 것이 없을 때만 창을 닫는다', async () => {
  await same({
    steps: [
      go(1), photo('aria-hidden="false"'), () => { press('#main', 'Escape'); }, isOpen(true),
      () => { $('#global-image-viewer').remove(); $('#modal').classList.add('show'); }, () => { press('#main', 'Escape'); }, isOpen(true),
      () => { $('#modal').classList.remove('show'); }, photo('style="display: none"'), () => { press('#main', 'Enter'); }, isOpen(true),
      () => { press('#main', 'Escape'); }, isOpen(false),
    ],
  });
});

test('뒤로 가면 창이 닫히고 앞으로 가면 다시 열린다', async () => {
  const log = await same({
    steps: [go(1), () => arrive({ fomsShellKeep: 1 }), isOpen(false), () => arrive(SHEET), isOpen(true), () => arrive({ ...SHEET, measSheet: '5' }), () => arrive(null), isOpen(false), () => arrive(null)],
  });
  expect(log).not.toContain('back []');
});

test('크게 본 사진이 떠 있으면 뒤로 가기는 사진만 닫는다', async () => {
  const closed = vi.fn();
  (window as unknown as Record<string, unknown>).GlobalImageViewer = { close: closed };
  await same({ steps: [go(1), photo('aria-hidden="false"'), () => arrive({ fomsShellKeep: 1 }), isOpen(true)] });
  expect(closed).toHaveBeenCalledTimes(2);
});

test('방문 기록을 남기지 못해도 창은 열리고 닫힌다', async () => {
  const log = await same({
    steps: [() => {
      vi.mocked(window.history.pushState).mockImplementation(() => { throw new Error('너무 많음'); });
    }, go(1), isOpen(true), step(1), close, isOpen(false)],
  });
  expect(log).not.toContain('back []');
});

test('창을 연 채 새로 읽으면 다시 열고 그 줄이 없으면 기록만 고친다', async () => {
  await same({ state: SHEET, steps: [isOpen(true), close] });
  await same({ state: { ...SHEET, measSheet: '99' }, steps: [isOpen(false)] });
});

test.each([['3', true], ['99', false], ['3x', false]])('주소의 focus_order 로 한 번만 연다: %s', async (id, open) => {
  const log = await same({ url: `/erp/measurement?focus_order=${id}&date=1`, steps: [isOpen(open)] });
  expect(log[log.length - 1]?.includes('focus_order')).toBe(!open);
});

test('실측 완료를 누르고 돌아왔으면 focus_order 가 있어도 열지 않는다', async () => {
  const path = '/erp/measurement?focus_order=3';
  const before = () => {
    (window as unknown as Record<string, unknown>).__fomsQuestApproveRestore = { orderId: 3, path, at: Date.now() };
  };
  await same({ url: path, before, steps: [isOpen(false)] });
});

test('창을 연 채 다른 화면으로 가면 막아 둔 머리와 메뉴를 풀고 아무것도 듣지 않는다', async () => {
  await visit('새', { steps: [go(1), () => { expect($('#top').hasAttribute('inert')).toBe(true); }] });
  expect(document.querySelectorAll('[inert]')).toHaveLength(0);
  expect(document.documentElement.className).toBe('');
  const before = document.body.innerHTML;
  click('[data-meas-glance-go="3"] .name');
  click('[data-meas-visit-toggle="1"]');
  click('[data-meas-glance-tab="김철수"]');
  press('#tab-0', 'End');
  arrive(SHEET);
  expect(document.body.innerHTML).toBe(before);
});
