import { afterEach, describe, expect, it } from 'vitest';
import { startAsNote } from '../../../../frontend/ship_board/as-note/note';
import type { Server } from '../../support/server';
import { cut, json, page } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

useHandClock();
// 다음 출고 화면이 들어온 것처럼 알려, 앞 시험의 듣기를 떼어 낸다.
afterEach(() => {
  document.body.innerHTML = '<div class="erp-dashboard-shipment"></div>';
  document.dispatchEvent(new Event('foms:main-content-swapped'));
});

interface Row {
  id: number;
  as?: boolean;
  group?: string;
  time?: string;
  no?: string;
  note?: string;
}

const row = ({ id, as = true, group = '갑', time = '', no = '', note = '' }: Row): string => `
  <tr class="shipment-row" data-order-id="${id}" ${as ? `data-as="1" data-as-grp="${group}"` : ''} data-ship-time="${time}">
    <td><b class="shipment-card-no">${no}</b>${note}
      <button data-as-seq-move="-1">▲</button><button data-as-seq-move="1">▼</button></td></tr>`;

const opener = (more: string, text = '입력'): string => `<button data-as-note-open data-order-id="24" ${more}>${text}</button>`;

const markup = (rows: Row[], date = '2026-12-16', buttonDate = ''): string => `<div class="erp-dashboard-shipment">
  <button data-as-seq-fast data-date="${buttonDate}">AS 빠른 순</button><button data-ship-map-open data-date="${buttonDate}">지도</button>
  <table id="shipment-dashboard-table"><tbody>${rows.map(row).join('')}</tbody></table>
  <div id="shipment-dashboard-config" data-selected-date="${date}"></div></div>`;

const CHOICES = `data-as-note-choices='[{"label":"접수","text":"문 &lt;b&gt;처짐"},{"label":"빈 것","text":""},null,{"text":"손잡이"}]'`;
const noteRow = (more: string, text?: string): Row[] => [{ id: 24, note: opener(more, text) }];

function run(scene: string, act: (watch: Watch) => Promise<void>, answers?: (server: Server) => void): Promise<Seen> {
  return sameAsOld({
    markup: scene,
    oldScripts: ['static/js/shipment/ship-save-line.js', 'static/js/shipment/shipment-as-note.js'],
    start: startAsNote,
    act,
    ...(answers ? { answers } : {}),
  });
}

const save = (id = 24): string => `POST /api/erp/shipment/update/${id}`;
const OK = json({ success: true });
const named = (seen: Seen, name: string): unknown[][] => seen.calls.filter(([call]) => call === name);

describe('AS 메모 창', () => {
  it('고른 글을 이어 붙여 저장하면 단추의 글이 바뀐다', async () => {
    const seen = await run(markup(noteRow(`data-customer="김 하나" data-as-note-text="먼저  " ${CHOICES}`)), async (watch) => {
      await watch.press('[data-as-note-open]');
      await watch.press('.ship-as-modal__pick');
      await watch.press('.ship-as-modal__pick:nth-child(2) .ship-as-modal__pick-text');
      watch.note('글', watch.find<HTMLTextAreaElement>('textarea').value, document.activeElement?.tagName);
      await watch.press('[data-as-note-save]');
      await watch.press('[data-as-note-open]');
      watch.note('글', watch.find<HTMLTextAreaElement>('textarea').value);
    }, (server) => server.on(save(), () => OK));
    const written = '먼저\n문 <b>처짐\n손잡이';
    expect(named(seen, '글')).toEqual([['글', written, 'TEXTAREA'], ['글', written]]);
    expect(seen.requests).toMatchObject([{ body: { as_note: written } }]);
    expect(seen.steps[4]).toContain('has-text');
    expect(seen.steps[4]).toMatch(/ship-as-modal"[^>]*hidden/);
  });

  it('비워서 저장하면 [입력]으로 돌아간다', async () => {
    const seen = await run(markup(noteRow('data-as-note-text="먼저" class="has-text"', '먼저')), async (watch) => {
      await watch.press('[data-as-note-open]');
      watch.find<HTMLTextAreaElement>('textarea').value = '  \n ';
      await watch.press('[data-as-note-save]');
    }, (server) => server.on(save(), () => OK));
    expect(seen.requests).toMatchObject([{ body: { as_note: '' } }]);
    expect(seen.html).toContain('>입력</button>');
    expect(seen.html).not.toContain('has-text');
  });

  it.each([['없음', ''], ['깨진 글', 'data-as-note-choices="[{"'], ['null', 'data-as-note-choices="null"'], ['빈 목록', 'data-as-note-choices="[]"']])(
    '고를 글이 없으면 자리를 숨긴다: %s', async (_, more) => {
      const seen = await run(markup(noteRow(more)), (watch) => watch.press('[data-as-note-open]'));
      expect(seen.html).toMatch(/ship-as-modal__picks" hidden/);
      expect(seen.html).toMatch(/ship-as-modal__title">AS 내용</);
    });

  it('닫기 · 바깥 · Esc 로 닫히고, 다시 열면 적던 글은 사라진다', async () => {
    const seen = await run(markup(noteRow(CHOICES)), async (watch) => {
      for (const close of ['.ship-as-modal__x', '.ship-as-modal__back']) {
        await watch.press('[data-as-note-open]');
        watch.find<HTMLTextAreaElement>('textarea').value = '적던 글';
        await watch.press(close);
      }
      await watch.press('[data-as-note-open]');
      watch.note('글', watch.find<HTMLTextAreaElement>('textarea').value);
      await watch.step(() => document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })));
      await watch.press('[data-as-note-save]');
    });
    expect(seen.steps.slice(1).map((step) => /ship-as-modal"[^>]*hidden/.test(step))).toEqual([false, true, false, true, false, true, true]);
    expect(named(seen, '글')).toEqual([['글', '']]);
    expect(seen.requests).toEqual([]);
  });

  it.each([
    ['권한 없음', () => json({ success: false, message: '서버 글' }, 403), '고칠 권한이 없어요'],
    ['안내 글', () => json({ success: false, message: '잠겼어요', error: '딴 글' }, 400), '잠겼어요'],
    ['까닭', () => json({ success: false, error: '없는 주문이에요' }, 404), '없는 주문이에요'],
    ['200 거절', () => json({ success: false }), '저장하지 못했어요'],
    ['성공이라 적힌 500', () => json({ success: true }, 500), '저장하지 못했어요'],
    ['오류 화면', () => page(500), '저장하지 못했어요'],
    ['끊김', () => cut, '인터넷 연결을 확인해 주세요'],
  ])('저장하지 못하면 창을 둔 채 까닭을 알린다: %s', async (_, reply, text) => {
    const seen = await run(markup(noteRow('')), async (watch) => {
      await watch.press('[data-as-note-open]');
      await watch.press('[data-as-note-save]');
    }, (server) => server.on(save(), reply));
    expect(named(seen, 'toast').map(([, said]) => said)).toEqual([text]);
    expect(seen.html).not.toMatch(/ship-as-modal"[^>]*hidden|disabled/);
  });

  it.each([
    ['다른 화면으로', '<p>다른 화면</p>'], ['새 출고 화면으로', markup(noteRow(''))],
  ])('적는 중에 %s 바뀌어도 창과 글이 남아 저장된다', async (_, next) => {
    const seen = await run(`<main>${markup(noteRow(''))}</main>`, async (watch) => {
      await watch.press('[data-as-note-open]');
      watch.find<HTMLTextAreaElement>('textarea').value = '적던 글';
      await watch.step(() => {
        watch.find('main').innerHTML = next;
        document.dispatchEvent(new Event('foms:main-content-swapped'));
        document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
      });
      watch.note('글', watch.find<HTMLTextAreaElement>('textarea').value);
      await watch.press('[data-as-note-save]');
    }, (server) => server.on(save(), () => OK));
    expect(named(seen, '글')).toEqual([['글', '적던 글']]);
    expect(seen.requests).toMatchObject([{ path: '/api/erp/shipment/update/24', body: { as_note: '적던 글' } }]);
  });
});

const MIXED: Row[] = [
  { id: 1, as: false, no: '1' }, { id: 24, no: '2', time: '오후 2시 30분' }, { id: 25, group: '을', no: '3', time: '14:05' },
  { id: 26, no: '', time: '오전 11시' }, { id: 27, no: '5', time: '미정' }, { id: 28, group: '을', no: '6', time: '9' },
  { id: 29, time: '오후 12시' }, { id: 30, time: '오전 11 : 05' },
];
const saveAll = (server: Server): void => { for (const { id } of MIXED) server.on(save(id), () => OK); };
const orderSent = (seen: Seen): unknown[] => seen.requests.map(({ path, body }) => [Number(path.split('/').pop()), (body as { as_seq: unknown }).as_seq]);

describe('AS 순서', () => {
  it.each([[24, '1', [26, 24, 27, 29, 30]], [27, '-1', [24, 27, 26, 29, 30]]])(
    '같은 시공자의 줄끼리만 자리를 바꾼다: %s', async (id, way, order) => {
      const seen = await run(markup(MIXED), async (watch) => {
        await watch.press(`tr[data-order-id="${id}"] [data-as-seq-move="${way}"]`);
        await watch.wait(50);
      }, saveAll);
      expect(orderSent(seen)).toEqual(order.map((one, index) => [one, { date: '2026-12-16', n: index + 1 }]));
      expect(seen.html.match(/disabled/g)).toHaveLength(MIXED.length * 2);
      expect(seen.calls.slice(-1)).toEqual([['reload']]);
    });

  it.each([
    ['맨 위에서 위로', markup(MIXED), 24, '-1'], ['맨 아래에서 아래로', markup(MIXED), 30, '1'], ['시공 줄', markup(MIXED), 1, '1'],
    ['날짜를 안 고름', markup(MIXED, ''), 24, '1'],
  ])('바꿀 것이 없으면 가만히 있는다: %s', async (_, scene, id, way) => {
    const seen = await run(scene, (watch) => watch.press(`tr[data-order-id="${id}"] [data-as-seq-move="${way}"]`));
    expect([seen.calls, seen.html.includes('disabled')]).toEqual([[], false]);
  });

  it.each([['고른 날', '', '2026-12-16'], ['단추의 날', '2026-12-20', '2026-12-20']])('빠른 순은 시공자마다 이른 시각부터 센다: %s', async (_, buttonDate, date) => {
    const seen = await run(markup(MIXED, '2026-12-16', buttonDate), async (watch) => { await watch.press('[data-as-seq-fast]'); await watch.wait(50); }, saveAll);
    expect(orderSent(seen)).toEqual([[26, 1], [30, 2], [29, 3], [24, 4], [27, 5], [28, 1], [25, 2]].map(([id, n]) => [id, { date, n }]));
  });

  it('AS 가 없는 날은 알리기만 한다', async () => {
    const seen = await run(markup([{ id: 1, as: false }]), (watch) => watch.press('[data-as-seq-fast]'));
    expect(seen.calls).toMatchObject([['toast', '이 날은 AS 가 없어요']]);
  });

  it('몇 건을 못 저장해도 끝까지 보내고 수를 알린다', async () => {
    const seen = await run(markup(MIXED), async (watch) => { await watch.press('[data-as-seq-fast]'); await watch.wait(50); }, (server) => {
      saveAll(server);
      server.on(save(26), () => page(500));
      server.on(save(25), () => cut);
    });
    expect(seen.requests).toHaveLength(7);
    expect(named(seen, 'toast').map(([, said]) => said)).toEqual(['AS 순서 2건을 저장하지 못했어요']);
    expect(seen.calls.slice(-1)).toEqual([['reload']]);
  });
});

describe('지도', () => {
  it.each([['줄이 있음', MIXED, ''], ['단추의 날', MIXED, '2026-12-20'], ['줄이 없음', [], '']])('보이는 차례 그대로 새 창에 넘긴다: %s', async (_, rows, buttonDate) => {
    const seen = await run(markup(rows, '2026-12-16', buttonDate), (watch) => watch.press('[data-ship-map-open]'));
    expect(seen.calls).toHaveLength(1);
    const address = new URL(String(seen.calls[0]?.[1]), 'https://foms.test');
    expect(address.searchParams.get('date')).toBe(buttonDate || '2026-12-16');
    expect(address.searchParams.get('o')).toBe(rows.length ? '1-1,24-2a,25-3a,26-4a,27-5a,28-6a,29-7a,30-8a' : null);
  });
});

