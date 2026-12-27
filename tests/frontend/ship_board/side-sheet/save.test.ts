/** 옆 창에서 고친 시공시간을 저장한다. */
import { expect, it } from 'vitest';
import type { Reply } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { DRAWER, SAVE, SHEET, TIME, UPDATE, at, board, last, openRows, readOnlySheet, saving, sheets, swap, text, useSideSheetScreens, withShell } from './scenes';

const play = useSideSheetScreens();
const ERROR = `${DRAWER}__err`;
const done: Reply = () => json({ success: true });

async function writeTime(watch: Watch, time: string): Promise<void> {
  await watch.press('#row-1 .customer');
  watch.find<HTMLInputElement>(TIME).value = time;
}

const writeAndSave = (time: string) => async (watch: Watch): Promise<void> => {
  await writeTime(watch, time);
  await watch.press('#save-text');
};

const saved = ({ requests }: Seen): unknown[] => requests.filter(({ method }) => method === 'POST').map(({ path, body }) => [path, body]);
const refreshes = ({ calls }: Seen): unknown[] => calls.filter(([kind]) => kind === 'reload' || kind === 'navigate');

it.each([[' 오전 10시 ', '오전 10시'], ['   ', '']])('시공시간 "%s" 을(를) 다듬어 그것만 보내고, 닫은 뒤 화면을 다시 받는다', async (written, sent) => {
  const seen = await play(writeAndSave(written), { answers: saving(done) });
  expect(saved(seen)).toEqual([['/api/erp/shipment/update/1', { construction_time: sent }]]);
  expect(openRows(seen)).toEqual(['', 'row-1', '']);
  expect(refreshes(seen)).toEqual([['reload']]);
});

it('셸이 있으면 받아 둔 것을 쓰지 않고 본문만 다시 받는다', async () => {
  const seen = await play(async (watch) => {
    withShell(watch);
    await writeAndSave('오후 1시')(watch);
  }, { answers: saving(done) });
  expect(refreshes(seen)).toEqual([['navigate', expect.any(String), { bypassCache: true }]]);
});

it.each<[string, Reply, string]>([
  ['권한이 없으면', () => json({ success: false, message: '서버가 적은 까닭' }, 403), '고칠 권한이 없어요'],
  ['다른 사람이 먼저 고쳤으면', () => json({ success: false, message: '다른 사람이 먼저 고쳤어요' }, 409), '다른 사람이 먼저 고쳤어요'],
  ['까닭이 error 에 있으면', () => json({ success: false, error: '시간을 읽지 못했어요' }, 400), '시간을 읽지 못했어요'],
  ['둘 다 있으면 message 를', () => json({ success: false, message: '앞 까닭', error: '뒤 까닭' }), '앞 까닭'],
  ['까닭이 없으면', () => json({ success: false }), '저장하지 못했어요'],
  ['됐다면서 오류 답이면', () => json({ success: true }, 500), '저장하지 못했어요'],
  ['빈 답이면', () => json(null), '저장하지 못했어요'],
  ['JSON 이 아니면', () => page(200), '저장하지 못했어요'],
  ['끊기면', () => cut, '연결이 끊겨 저장하지 못했어요'],
])('%s 단추 위에 까닭을 적고, 창과 적은 것을 그대로 둔다', async (_, reply, why) => {
  const seen = await play(async (watch) => {
    await writeAndSave('오전 10시')(watch);
    watch.note('left', watch.find<HTMLInputElement>(TIME).value, watch.find<HTMLButtonElement>(SAVE).disabled);
  }, { answers: saving(reply) });
  const shown = at(seen, 2);
  expect(shown.querySelector(ERROR)?.textContent).toBe(why);
  expect(shown.querySelector(ERROR)?.nextElementSibling?.className).toBe('foms-ship-sheet__foot');
  expect(last(seen.calls)).toEqual(['left', '오전 10시', false]);
  expect(openRows(seen)).toEqual(['', 'row-1', 'row-1']);
  expect(refreshes(seen)).toEqual([]);
});

it('못 저장한 뒤 다시 누르면 다시 보내고, 까닭은 한 줄만 둔다', async () => {
  let tries = 0;
  const replies: Reply[] = [() => cut, () => json({ success: false, message: '두 번째 까닭' }, 409), done];
  const seen = await play(async (watch) => {
    tries = 0;
    await writeAndSave('오전 10시')(watch);
    await watch.press(SAVE);
    await watch.press(SAVE);
  }, { answers: saving((sent) => { tries += 1; return (replies[tries - 1] ?? done)(sent); }) });
  expect(Array.from(at(seen, 3).querySelectorAll(ERROR), (line) => line.textContent)).toEqual(['두 번째 까닭']);
  expect(saved(seen)).toHaveLength(3);
  expect(last(openRows(seen))).toBe('');
});

it('보내는 동안 단추를 잠가 두 번 눌러도 한 번만 보내고, 거절되면 다시 켠다', async () => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    await writeAndSave('오전 10시')(watch);
    await watch.press(SAVE);
    await watch.step(() => slow.send(json({ success: false, message: '못 했어요' })));
  }, { answers: (server) => { slow = delayed(); saving(() => slow.reply)(server); } });
  expect(saved(seen)).toHaveLength(1);
  const locks = [1, 2, 3, 4].map((step) => at(seen, step).querySelector<HTMLButtonElement>(SAVE)?.disabled);
  expect(locks).toEqual([false, true, true, false]);
});

it('읽기만 되는 사람은 저장 단추가 없고 닫기만 한다', async () => {
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    await watch.press('[data-tablet-sheet-action="sheet-cancel"]');
  }, { answers: (server) => server.on(SHEET(1), () => text(readOnlySheet(1))) });
  expect(at(seen, 1).querySelector(SAVE)).toBeNull();
  expect(openRows(seen)).toEqual(['', 'row-1', '']);
  expect(saved(seen)).toEqual([]);
});

it.each<[string, Reply, string]>([['되면 창을 닫는다', done, ''], ['거절되면 지금 창에 까닭을 적는다', () => json({ success: false }), 'row-2']])(
  '보내는 동안 다른 줄을 열었을 때 저장이 %s', async (_, reply, left) => {
    let slow = delayed();
    const seen = await play(async (watch) => {
      await writeAndSave('오전 10시')(watch);
      await watch.press('#row-2 .customer');
      await watch.step(async () => slow.send(await reply({ method: 'POST', path: '', query: {}, body: null })));
      await watch.step();
    }, { answers: (server) => { slow = delayed(); saving(() => slow.reply)(server); } });
    expect(last(openRows(seen))).toBe(left);
    expect(at(seen, -1).querySelectorAll(ERROR)).toHaveLength(left ? 1 : 0);
  },
);

it('시간 칸도 아래 단추 줄도 없는 창이면 빈 시간을 보내고, 까닭은 끝에 적는다', async () => {
  const bare = '<button type="button" data-tablet-sheet-action="shipment-save" data-order-id="1/가"><span id="save-text">저장</span></button>';
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    await watch.press('#save-text');
  }, { answers: (server) => { server.on(SHEET(1), () => text(bare)); server.on(`POST /api/erp/shipment/update/${encodeURIComponent('1/가')}`, () => json({ success: false })); } });
  expect(saved(seen)).toEqual([[`/api/erp/shipment/update/${encodeURIComponent('1/가')}`, { construction_time: '' }]]);
  expect(at(seen, -1).querySelector(`${DRAWER}__body`)?.lastElementChild?.textContent).toBe('저장하지 못했어요');
});

it('화면을 두 번 갈아 끼운 뒤에도 한 번 누르면 한 번만 저장한다', async () => {
  const seen = await play(async (watch) => {
    await watch.step(() => swap(board()));
    await watch.step(() => swap(board()));
    await writeAndSave('오전 10시')(watch);
  }, { answers: saving(done) });
  expect(saved(seen)).toHaveLength(1);
  expect(refreshes(seen)).toHaveLength(1);
});

it('보내는 동안 다른 화면으로 떠나도 저장이 끝나면 지금 화면을 다시 받는다', async () => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    await writeAndSave('오전 10시')(watch);
    await watch.step(() => swap(null));
    await watch.step(() => slow.send(json({ success: true })));
  }, { answers: (server) => { slow = delayed(); sheets(server); server.on(UPDATE(1), () => slow.reply); } });
  expect(refreshes(seen)).toHaveLength(1);
});
