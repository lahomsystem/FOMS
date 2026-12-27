/** 셸이 화면을 갈아 끼울 때. 옛 스크립트처럼 목록을 열 때마다 다시 돌고, 앞서 돈 것도 남아 함께 움직인다. */
import { expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { delayed, json } from '../support/server';
import { answered, HOME, OPEN_BATCH, runNew, runOld, same, Tab, USERS } from './dashboard-screen';

const BATCH_SAVE = '#btn-save-batch-assign';
const SINGLE_SAVE = '#btn-save-single-assign';
const BATCH_POST = 'POST /api/orders/batch-assign-draftsman';
const BROKEN = '알림 저장 중 오류가 발생했습니다.';
const HEAD = '{"Content-Type":"application/json"}';
const openSingle = (id: number): string => `.erp-workbench-row[data-href*="/${id}?"] [title="담당자 변경"]`;

async function readyBatch(tab: Tab): Promise<void> {
  tab.check('.order-checkbox[value="1"]');
  await tab.press(OPEN_BATCH);
  tab.check('input[name="batch_draftsman_user"][value="11"]');
  tab.take();
}

async function readySingle(tab: Tab, id: number): Promise<void> {
  tab.server.on(`GET /api/orders/${id}/structured`, () => json({ success: false }));
  await tab.press(openSingle(id));
  tab.check('input[name="single_draftsman_user"][value="11"]');
  tab.take();
}

it('목록을 두 번째 열면 일괄 지정을 두 번 묻고 두 번 보낸다', async () => {
  const { log } = await same(async (tab) => {
    tab.server.on(BATCH_POST, () => json({ success: false, message: '안 됨' }));
    tab.leaveList();
    await tab.enterList();
    await readyBatch(tab);
    await tab.press(BATCH_SAVE);
  });
  const sent = `${BATCH_POST} {"order_ids":[1],"user_ids":[11]} ${HEAD}`;
  const asked = '물음 선택한 1건의 주문에 담당자를 일괄 지정하시겠습니까?';
  expect(log).toEqual([asked, sent, asked, sent, '알림 오류: 안 됨', '알림 오류: 안 됨']);
});

it('앞서 담당 창을 열어 둔 주문이 있으면 다시 온 목록에서 저장할 때 그 주문에도 보낸다', async () => {
  const { log } = await same(async (tab) => {
    await readySingle(tab, 1);
    tab.leaveList();
    await tab.enterList();
    await readySingle(tab, 2);
    await tab.press(SINGLE_SAVE);
  });
  expect(log.filter((line) => line.startsWith('POST'))).toEqual([
    `POST /api/orders/1/assign-draftsman {"user_ids":[11]} ${HEAD}`, `POST /api/orders/2/assign-draftsman {"user_ids":[11]} ${HEAD}`,
  ]);
});

it('담당 창을 처음 연 것이면 목록을 여러 번 열었어도 한 번만 보낸다', async () => {
  const { log } = await same(async (tab) => {
    await tab.enterList();
    await tab.enterList();
    await readySingle(tab, 2);
    await tab.press(SINGLE_SAVE);
  });
  expect(log.filter((line) => line.startsWith('POST'))).toHaveLength(1);
});

it('목록을 새로 열면 도면팀을 다시 받는다', async () => {
  const { log } = await same(async (tab) => {
    await readyBatch(tab);
    await tab.enterList();
    tab.server.on('GET /erp/api/users', () => json({ ...USERS, users: [{ id: 13, name: '홍길동', team: '도면' }] }));
    tab.check('.order-checkbox[value="1"]');
    await tab.press(OPEN_BATCH);
    expect(tab.main.querySelectorAll('#batch-draftsman-list label')).toHaveLength(1);
  });
  expect(log).toContain('GET /erp/api/users?team=DRAWING {}');
});

it('같은 화면에서 신호만 거듭 와도 저장은 한 번만 보내고, 가던 저장은 조용히 거둔다', async () => {
  const { log } = await same(async (tab) => {
    const slow = delayed();
    tab.server.on(BATCH_POST, () => slow.reply);
    await readyBatch(tab);
    tab.click(BATCH_SAVE);
    tab.announce();
    await answered();
    slow.send(json({ success: true, message: '됨' }));
    await answered();
    await tab.press(BATCH_SAVE);
  });
  expect(log.filter((line) => line.startsWith('POST'))).toHaveLength(2);
  expect(log.slice(4)).toEqual(['알림 됨', '창 닫힘 batchAssignModal', '새로 읽음']);
});

it('저장이 끝나기 전에 다른 화면으로 가면 저장됐다고 알린 뒤 저장 중 오류도 알린다', async () => {
  const { log } = await same(async (tab) => {
    const slow = delayed();
    tab.server.on('POST /api/orders/2/assign-draftsman', () => slow.reply);
    await readySingle(tab, 2);
    tab.click(SINGLE_SAVE);
    tab.leaveList();
    slow.send(json({ success: true, message: '됨' }));
    await answered();
  });
  expect(log.slice(1)).toEqual(['알림 됨', '오류 TypeError', BROKEN]);
});

it('저장이 끝나기 전에 다른 화면으로 갔다가 돌아오면 아무것도 알리지 않는다', async () => {
  const { log } = await same(async (tab) => {
    const slow = delayed();
    tab.server.on('POST /api/orders/2/assign-draftsman', () => slow.reply);
    await readySingle(tab, 2);
    tab.click(SINGLE_SAVE);
    tab.leaveList();
    await tab.enterList();
    slow.send(json({ success: true, message: '됨' }));
    await answered();
  });
  expect(log).toHaveLength(1);
});

it('목록을 여러 번 열어도 줄과 단계는 한 번만 옮기고, 카드는 연 만큼 거듭 옮긴다', async () => {
  const { log } = await same(async (tab) => {
    await tab.enterList();
    await tab.enterList();
    tab.click('.erp-workbench-row .dw-cdate-cell');
    tab.click('.dw-process-map [data-status="WAITING"]');
    tab.log.push('카드');
    tab.click('.erp-drawing-mobile-card .foms-drawing-queue-card__name');
  });
  expect(log.slice(0, 3)).toEqual([`링크 ${HOME}/1?tab=timeline`, `옮김 ${HOME}?status=WAITING`, '카드']);
  expect(log.slice(3)).toEqual(Array(4).fill(`옮김 ${HOME}/1`));
});

it('신호만 거듭 오면 카드 · 스위치 · 단계 고르기도 한 번씩만 듣는다', async () => {
  const { log } = await same((tab) => {
    tab.announce();
    tab.announce();
    tab.click('.erp-drawing-mobile-card .foms-drawing-queue-card__name');
    tab.key('.erp-drawing-mobile-card', 'Enter');
    tab.main.querySelector('select[name="status"]')!.dispatchEvent(new Event('change'));
    tab.check('[name="mine"]', false);
    vi.advanceTimersByTime(300);
  });
  const went = `옮김 ${HOME}/1`;
  expect(log).toEqual([went, went, went, went, '글쇠 막음', '조회 true', '조회 true']);
});

it('0.3초가 되기 전에 다른 화면으로 가면 떨어져 나간 폼에 조회를 건다', async () => {
  const { log } = await same((tab) => {
    tab.check('[name="mine"]', false);
    tab.leaveList();
    vi.advanceTimersByTime(300);
  });
  expect(log).toEqual(['조회 false']);
});

it('다른 화면에서는 다른 스크립트가 건 같은 이름을 덮지 않는다', async () => {
  const names = window as unknown as Record<string, unknown>;
  await same((tab) => {
    const theirs = (): void => undefined;
    names.toggleSelectAll = theirs;
    tab.leaveList();
    expect(names.toggleSelectAll).toBe(theirs);
    tab.showList();
    names.toggleSelectAll = undefined;
    delete names.toggleSelectAll;
    tab.announce();
    expect(names.toggleSelectAll).toBeTypeOf('function');
  });
});

it('목록이 아닌 화면에서 스크립트가 돌면 이름을 걸지 않고, 목록이 오면 켜진다', async () => {
  const board = '<div class="b4-root" data-board-rows="[]"></div><div id="singleAssignModal"></div><div id="single-draftsman-list"></div>';
  const names = window as unknown as Record<string, unknown>;
  await same((tab) => {
    expect('openSingleAssignModal' in names).toBe(false);
    tab.fillMain('<div class="b4-root"></div>');
    tab.announce();
    expect('openSingleAssignModal' in names).toBe(false);
    tab.fillMain(board);
    tab.announce();
    expect(names.openSingleAssignModal).toBeTypeOf('function');
  }, { before: (main) => { main.innerHTML = '<p>다른 화면</p>'; } });
});

it('문서를 읽는 중이면 다 읽은 뒤에 켜진다', async () => {
  const names = window as unknown as Record<string, unknown>;
  const { log } = await same((tab) => {
    expect('toggleSelectAll' in names).toBe(false);
    vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive');
    document.dispatchEvent(new Event('DOMContentLoaded'));
    tab.click('#select-all');
    tab.click('.dw-process-map [data-status="WAITING"]');
  }, { before: () => { vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading'); } });
  expect(log).toEqual([`옮김 ${HOME}?status=WAITING`]);
});

it('목록을 두 번째 열어도 표의 단추는 한 번씩만 듣고, 새로 온 줄에서도 눌린다', async () => {
  const { log } = await same(async (tab) => {
    tab.leaveList();
    await tab.enterList([4, 5]);
    tab.server.on('GET /api/orders/5/structured', () => json({ success: false }));
    await tab.press(openSingle(5));
    tab.click('#select-all');
    await tab.press(OPEN_BATCH);
    expect(need(tab.main, '#selected-count').textContent).toBe('2');
  });
  expect(log.filter((line) => line.startsWith('창 열림'))).toEqual(['창 열림 singleAssignModal', '창 열림 batchAssignModal']);
  expect(log.filter((line) => line.startsWith('GET /api/orders'))).toHaveLength(1);
});

const OLD_TAG = '<script src="/static/js/drawing/workbench-dashboard.js?v=1"></script>';

/** 스위치를 바꾼 탭. 옛것과 견줄 수 없어 새것만 본다. */
async function mixedTab(first: typeof runOld, second: typeof runOld, tagOnSecond: string): Promise<Tab> {
  await same(() => undefined);
  const tab = new Tab(first, {});
  tab.showList();
  await first();
  tab.leaveList();
  tab.fresh = second === runNew;
  tab.showList();
  const tag = document.createElement('div');
  tag.innerHTML = tagOnSecond;
  tab.main.append(tag);
  tab.announce();
  await second();
  return tab;
}

it('옛 스크립트가 남은 탭에 새 목록이 오면 화면을 한 번 새로 읽고 아무것도 듣지 않는다', async () => {
  const tab = await mixedTab(runOld, runNew, '');
  expect(tab.take()).toEqual(['새로 읽음']);
  expect('fomsHub' in window && (window as unknown as { fomsHub: { offered: Map<string, unknown> } }).fomsHub.offered.size).toBe(0);
  tab.click('.dw-process-map [data-status="WAITING"]');
  expect(tab.take()).toEqual([`옮김 ${HOME}?status=WAITING`]);
});

it('새 스크립트가 남은 탭에 옛 목록이 오면 새것은 쉬어서 저장이 한 번만 나간다', async () => {
  const tab = await mixedTab(runNew, runOld, OLD_TAG);
  tab.server.on(BATCH_POST, () => json({ success: false, message: '안 됨' }));
  await readyBatch(tab);
  await tab.press(BATCH_SAVE);
  tab.click('.dw-process-map [data-status="WAITING"]');
  tab.click('.erp-workbench-row .dw-cdate-cell');
  expect(tab.take()).toEqual([
    '물음 선택한 1건의 주문에 담당자를 일괄 지정하시겠습니까?', expect.stringContaining(BATCH_POST), '알림 오류: 안 됨',
    `옮김 ${HOME}?status=WAITING`, `링크 ${HOME}/1?tab=timeline`,
  ]);
});

it('다시 새 목록으로 바뀌면 남은 옛 스크립트를 걷어 내려고 화면을 새로 읽는다', async () => {
  const tab = await mixedTab(runNew, runOld, OLD_TAG);
  tab.take();
  tab.leaveList();
  tab.fresh = true;
  tab.showList();
  tab.announce();
  expect(tab.take()).toEqual(['새로 읽음']);
});
