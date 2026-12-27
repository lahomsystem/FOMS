/** 이전 버전을 보고 되살리는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { cut, delayed, json, page as htmlPage, type Reply } from '../support/server';
import { API } from './old-wizard';
import { done, image, look, sameSaving, settle, sheets, text } from './save-kit';

const LIST = `GET ${API}/versions`;
const ONE = `GET ${API}/version-content`;
const VERSIONS = [
  { key: 'v/1 가', v: 1, sheet_name: '거실 붙박이장', at: '2026-03-01 10:00', by_name: '홍길동' }, null, { v: 9 }, { key: 'v2' },
  { key: 'v3', v: 3, sheet_name: '아주 긴 이름의 도면 '.repeat(6), at: '2026-03-02 10:00' }, { key: 'v4', v: 4, sheet_name: '시트 1', by_name: '김철수' },
];
const SAVED = { id: 's1', name: '첫째', attachment_id: 5, product_index: 1, form: { page_no: '2', drew: 'KIM' }, objects: [image('a'), text('b'), { id: 'x', type: '없음' }] };
const list = (versions: unknown): Reply => () => json({ success: true, data: { versions } });
const content = (sheet: unknown): Reply => () => json({ success: true, data: { sheet } });
const REFUSED: Reply[] = [() => json({ success: false, message: '권한이 없습니다.' }, 403), () => json({ success: true }), () => json({ success: true, data: {} }), () => json({ success: true, data: { sheet: SAVED } }, 500), () => htmlPage(500), () => cut];
const buttons = (): HTMLButtonElement[] => [...document.querySelectorAll<HTMLButtonElement>('.dws-version-restore')];

test('목록 창이 옛것과 같다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    for (const reply of [list(VERSIONS), list([]), list(null), list([VERSIONS[0]]), ...REFUSED]) {
      const slow = delayed();
      hands.on(LIST, () => slow.reply);
      looks.push(await done(hands, 'openVersionDialog'));
      slow.send(await reply({ method: 'GET', path: '', query: {}, body: null }));
      await settle();
      looks.push([look(hands)], [hands.call('closeVersionDialog'), look(hands)]);
    }
    return looks;
  });
});

test('볼 수만 있으면 되살리는 단추가 없다', async () => {
  const options = sheets({});
  options.loaded!.can_save = false;
  await sameSaving(options, async (hands) => {
    hands.on(LIST, list(VERSIONS));
    const opened = await done(hands, 'openVersionDialog');
    expect(buttons()).toHaveLength(0);
    return [opened];
  });
});

test('창을 띄우거나 닫는 기능이 없거나 막혀도 옛것처럼 속성으로 대신한다', async () => {
  const stop = (): never => { throw new Error('막힘'); };
  for (const [showModal, close] of [[undefined, undefined], [stop, stop]]) {
    await sameSaving(sheets({}), async (hands) => {
      const dialog = document.getElementById('dws-version-dialog')!;
      Object.assign(dialog, { showModal, close });
      hands.on(LIST, list(VERSIONS));
      const opened = await done(hands, 'openVersionDialog');
      expect(dialog.hasAttribute('open')).toBe(true);
      hands.call('closeVersionDialog');
      expect(dialog.hasAttribute('open')).toBe(false);
      return [opened, look(hands)];
    });
  }
});

test('고른 버전이 새 시트로 되살아나고 되돌리기까지 옛것과 같다', async () => {
  const options = sheets({}, { name: '시트 1 (v4 복원)' });
  options.loaded!.state!.sheets![0]!.product_index = 0;
  options.loaded!.products = [{ index: 0, name: '붙박이장', spec: '', price: null }];   // 되살린 시트로 옮기면 제품 표시가 꺼진다
  const seen = await sameSaving(options, async (hands) => {
    hands.on(LIST, list(VERSIONS));
    hands.call('recordUndo');   // 앞 시트의 되돌리기가 새 시트로 넘어가면 안 된다
    const looks = [];
    for (const [index, sheet] of [SAVED, { objects: null }, { ...SAVED, name: '' }, SAVED].entries()) {
      hands.on(ONE, content(sheet));
      await done(hands, 'openVersionDialog');
      buttons()[index]!.click();
      await settle();
      looks.push(look(hands));
    }
    hands.call('undo');
    looks.push(look(hands));
    vi.advanceTimersByTime(2000);   // 이 브라우저에 남기는 때
    return [...looks, look(hands)];
  });
  expect(String(seen[0])).toContain('복원했습니다');
});

test('내용을 받지 못했거나 비어 있으면 옛것처럼 까닭을 알린다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    hands.on(LIST, list(VERSIONS));
    await done(hands, 'openVersionDialog');
    const looks = [];
    for (const reply of [...REFUSED, content(null)]) {
      hands.on(ONE, reply);
      buttons()[0]!.click();
      await settle();
      looks.push(look(hands));
    }
    return looks;
  });
});

test('시트가 열 장이면 되살리지 않는다. 받는 사이에 열 장이 되어도 같다', async () => {
  const seen = await sameSaving(sheets(...Array.from({ length: 9 }, () => ({}))), async (hands) => {
    hands.on(LIST, list(VERSIONS));
    await done(hands, 'openVersionDialog');
    const slow = delayed();
    hands.on(ONE, () => slow.reply);
    buttons()[0]!.click();
    await settle();
    hands.call('addSheet');
    slow.send(json({ success: true, data: { sheet: SAVED } }));
    await settle();
    const looks = [look(hands)];
    buttons()[0]!.click();
    await settle();
    return [...looks, look(hands), hands.state.sheets.length, hands.page.server.sentTo(ONE).length];
  });
  expect(seen.slice(2)).toEqual(['10', '1']);
});
