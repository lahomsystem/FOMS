import { afterEach, describe, expect, it, vi } from 'vitest';
import { asked, bodies, detailWith, drawingScreen as screen, type Page, Reply, same, type Server, settle } from './d3b-both';

const ID = 7;
const PAYLOAD = `/api/orders/${ID}/detail-payload`;
const USERS = '/erp/api/users?team=DRAWING';
const NOW = `/api/orders/${ID}/structured`;
const ASSIGN = `/api/orders/${ID}/assign-draftsman`;

afterEach(() => { vi.restoreAllMocks(); });

describe('도면 담당자 정하기', () => {
  const users = [{ id: 1, name: '홍길동 <b>', team: 'DRAWING' }, { id: 2, name: '김철수' }, { id: '3', team: '도면' }, { id: 'x', name: '이영희' }, { name: '번호 없음' }];
  const open = (server: Server, id = ID) => same(screen(), (page) => page.call('openDraftsmanAssignModal', id), { server });
  const checked = ({ cells }: { cells: unknown[][] }) => cells.filter((one) => one[2]).map((one) => one[1]);

  it('도면팀 사람을 보이고 이미 정한 사람을 골라 둔다', async () => {
    const end = await open({ [USERS]: { success: true, users }, [NOW]: { success: true, structured_data: { assignments: { drawing_assignee_user_ids: [2, 3] } } } });
    expect(checked(end)).toEqual(['2']);
    expect(end.html).toContain('홍길동 &lt;b&gt;');
    expect(end.html).not.toContain('번호 없음');
    expect(end.seen[0]).toEqual(['창 열기', 'erpDraftsmanAssignModal']);
  });

  it('목록을 못 받거나 비었으면 글로 알린다', async () => {
    for (const given of [new Error('끊김'), new Reply('<html>')]) {
      const end = await open({ [USERS]: given });
      expect(end.html).toContain('사용자 목록 로드 실패');
      expect(asked(end)).toEqual([USERS]);
    }
    for (const given of [{ success: true, users: [] }, { success: true }, { success: false, users }]) expect((await open({ [USERS]: given })).html).toContain('도면팀 사용자가 없습니다.');
  });

  it('정한 사람을 못 받아도 목록은 보인다', async () => {
    const forms = [new Reply(JSON.stringify({ success: true, structured_data: { assignments: { drawing_assignee_user_ids: [1] } } }), 500), new Reply('{'), new Error('끊김'), { success: false, structured_data: { assignments: { drawing_assignee_user_ids: [1] } } }, { success: true }, { success: true, structured_data: {} }, { success: true, structured_data: { assignments: { drawing_assignee_user_ids: null } } }];
    for (const given of forms) {
      const end = await open({ [USERS]: { success: true, users }, [NOW]: given });
      expect(checked(end)).toEqual([]);
      expect(end.html).toContain('김철수');
    }
  });

  it('목록은 한 번만 받고, 못 받았으면 다음에 다시 받는다', async () => {
    const twice = (server: Server) => same(screen(), async (page) => {
      await page.call('openDraftsmanAssignModal', ID);
      page.swap(screen());
      await page.call('openDraftsmanAssignModal', ID);
    }, { server });
    expect(asked(await twice({ [USERS]: { success: true, users } }))).toEqual([USERS, NOW, NOW]);
    expect(asked(await twice({ [USERS]: (times: number) => (times === 1 ? new Error('끊김') : { success: true, users }) }))).toEqual([USERS, USERS, NOW]);
  });

  const save = (server: Server, act: (page: Page) => unknown = () => undefined) => same(screen(), async (page) => {
    await page.call('openDraftsmanAssignModal', ID);
    for (const one of document.querySelectorAll<HTMLInputElement>('input[name="draftsman_user"]')) one.checked = one.value !== '3';
    await act(page);
    await page.call('saveDraftsmanAssignment');
    await settle();
  }, { server: { [USERS]: { success: true, users }, [PAYLOAD]: detailWith([]), ...server } });

  it('고른 사람을 저장하고 창을 닫은 뒤 상세를 불러온다', async () => {
    const end = await save({ [ASSIGN]: { success: true, message: '정했습니다' } });
    expect(bodies(end, ASSIGN)).toEqual([{ user_ids: [1, 2] }]);
    expect(end.seen).toContainEqual(['알림', '정했습니다']);
    expect(end.seen).toContainEqual(['창 닫기', 'erpDraftsmanAssignModal']);
    expect(asked(end)).toEqual([USERS, NOW, ASSIGN, PAYLOAD]);
  });

  it('이미 펼친 상세는 다시 불러오지 않는다', async () => {
    const end = await save({ [ASSIGN]: { success: true, message: '정했습니다' } }, (page) => page.call('loadOrderDetail', ID));
    expect(asked(end)).toEqual([USERS, NOW, PAYLOAD, ASSIGN]);
  });

  it('저장하지 못하면 알리고 창을 그대로 둔다', async () => {
    for (const given of [{ success: false, message: '권한 없음' }, new Error('끊김'), new Reply('<html>')]) {
      const end = await save({ [ASSIGN]: given });
      expect(end.seen).not.toContainEqual(['창 닫기', 'erpDraftsmanAssignModal']);
      expect(end.seen.filter((one) => Array.isArray(one) && one[0] === '알림')).toHaveLength(1);
    }
  });

  it('창을 열지 않았거나 아무도 고르지 않았으면 보내지 않는다', async () => {
    const end = await same(screen(), async (page) => {
      await page.call('saveDraftsmanAssignment');
      await page.call('openDraftsmanAssignModal', ID);
      await page.call('saveDraftsmanAssignment');
    }, { server: { [USERS]: { success: true, users } } });
    expect(asked(end)).toEqual([USERS, NOW]);
    expect(end.seen).toContainEqual(['알림', '최소 한 명 이상의 담당자를 선택해주세요.']);
  });

  it('저장하는 동안 다른 주문의 창을 열면 그 주문의 상세를 불러온다', async () => {
    let finish: (value: unknown) => void = () => undefined;
    let waiting: Promise<unknown> = Promise.resolve();
    const end = await same(screen(), async (page) => {
      waiting = new Promise((resolve) => { finish = resolve; });
      await page.call('openDraftsmanAssignModal', ID);
      const first = document.querySelector<HTMLInputElement>('input[name="draftsman_user"]');
      if (first) first.checked = true;
      const going = page.call('saveDraftsmanAssignment');
      await settle();
      page.swap(screen());
      await page.call('openDraftsmanAssignModal', 8);
      finish({ success: true, message: '정했습니다' });
      await going;
      await settle();
    }, { server: { [USERS]: { success: true, users }, [ASSIGN]: () => waiting, '/api/orders/8/detail-payload': detailWith([]) } });
    expect(asked(end).slice(-1)).toEqual(['/api/orders/8/detail-payload']);
  });
});
