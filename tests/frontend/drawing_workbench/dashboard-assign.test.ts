/** 도면 담당을 정하는 창 둘. 목록을 받고, 고르고, 저장한다. */
import { describe, expect, it } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { answered, same, type Tab, USERS } from './dashboard-screen';

const USER_URL = 'GET /erp/api/users';
const OPEN_BATCH = '[onclick="openBatchAssignModal()"]';
const BATCH_LIST = '#batch-draftsman-list';
const SINGLE_LIST = '#single-draftsman-list';
const JSON_HEAD = '{"Content-Type":"application/json"}';
const PICK_ONE = '알림 최소 한 명 이상의 담당자를 선택해주세요.';
const BROKEN = '알림 저장 중 오류가 발생했습니다.';

const openSingle = (id: number): string => `.erp-workbench-row[data-href*="/${id}?"] [title="담당자 변경"]`;

/** 창에 뜬 사람. 이름 뒤의 별은 골라 둔 것이다. */
function people({ main }: Tab, list: string): string[] {
  return Array.from(need(main, list).querySelectorAll('label'), (label) => `${label.textContent}${label.querySelector('input')!.checked ? '*' : ''}`);
}

function assigned(tab: Tab, id: number, ids: unknown): void {
  tab.server.on(`GET /api/orders/${id}/structured`, () => json({ success: true, structured_data: { assignments: { drawing_assignee_user_ids: ids } } }));
}

const user = (kind: 'batch' | 'single', id: number): string => `input[name="${kind}_draftsman_user"][value="${id}"]`;

describe('여러 주문', () => {
  const SAVE = '#btn-save-batch-assign';
  const POST = 'POST /api/orders/batch-assign-draftsman';
  const ASK = '물음 선택한 2건의 주문에 담당자를 일괄 지정하시겠습니까?';
  const SENT = `${POST} {"order_ids":[1,3],"user_ids":[12]} ${JSON_HEAD}`;

  /** 주문 둘을 고르고 창을 열어 이영희를 고른다. */
  async function ready(tab: Tab): Promise<void> {
    tab.check('.order-checkbox[value="1"]');
    tab.check('.order-checkbox[value="3"]');
    await tab.press(OPEN_BATCH);
    tab.check(user('batch', 12));
    tab.take();
  }

  it('아무것도 고르지 않고 누르면 고르라고 알린다', async () => {
    const { log } = await same(async (tab) => {
      await tab.press(OPEN_BATCH);
      await tab.press(SAVE);
    });
    expect(log).toEqual(['알림 주문을 선택해주세요.', '알림 주문을 선택해주세요.']);
  });

  it('창을 먼저 열고 도면팀을 받아 채운다. 다시 열면 받아 둔 것을 쓴다', async () => {
    const { log } = await same(async (tab) => {
      tab.click('#select-all');
      await tab.press(OPEN_BATCH);
      expect(people(tab, BATCH_LIST)).toEqual(['김철수 (DRAWING)', '<b>이영희</b> (DRAWING)']);
      tab.check(user('batch', 11));
      await tab.press(OPEN_BATCH);
      expect(people(tab, BATCH_LIST)).toEqual(['김철수 (DRAWING)', '<b>이영희</b> (DRAWING)']);
    });
    expect(log).toEqual(['창 열림 batchAssignModal', 'GET /erp/api/users?team=DRAWING {}', '창 열림 batchAssignModal']);
  });

  it('이름이나 팀이 비었으면 빈 채로 두고, 번호가 정수가 아닌 사람은 뺀다', async () => {
    const users = [{ id: 11, name: null, team: null }, { id: 'x', name: '홍길동' }, { id: 1.5, name: '홍길동' }, { name: '홍길동' }, { id: '12', name: '이영희', team: '도면' }];
    await same(async (tab) => {
      tab.server.on(USER_URL, () => json({ success: true, users }));
      tab.click('#select-all');
      await tab.press(OPEN_BATCH);
      expect(people(tab, BATCH_LIST)).toEqual([' ()', '이영희 (도면)']);
    });
  });

  it.each<[string, () => Response, string]>([
    ['목록이 없는 답', json({ success: true }), '도면팀 사용자가 없습니다.'],
    ['거절', json({ success: false, users: USERS.users }, 403), '도면팀 사용자가 없습니다.'],
    ['JSON 이 아닌 답', page(500), '사용자 목록 로드 실패'],
    ['끊긴 망', cut, '사용자 목록 로드 실패'],
  ])('도면팀을 못 받으면 까닭을 적고, 다시 열면 다시 받는다: %s', async (_name, answer, text) => {
    await same(async (tab) => {
      tab.server.on(USER_URL, () => answer);
      tab.click('#select-all');
      await tab.press(OPEN_BATCH);
      expect(textOf(tab.main, BATCH_LIST)).toBe(text);
      const slow = delayed();
      tab.server.on(USER_URL, () => slow.reply);
      await tab.press(OPEN_BATCH);
      // 여러 주문의 창은 받는 동안 앞의 글을 그대로 둔다.
      expect(textOf(tab.main, BATCH_LIST)).toBe(text);
      slow.send(json(USERS));
      await answered();
      expect(people(tab, BATCH_LIST)).toHaveLength(2);
    });
  });

  it('도면팀이 비었다는 답도 받아 둔 것으로 쳐서 다시 받지 않는다', async () => {
    const { log } = await same(async (tab) => {
      tab.server.on(USER_URL, () => json({ success: true, users: [] }));
      tab.click('#select-all');
      await tab.press(OPEN_BATCH);
      await tab.press(OPEN_BATCH);
      expect(textOf(tab.main, BATCH_LIST)).toBe('도면팀 사용자가 없습니다.');
    });
    expect(log).toEqual(['창 열림 batchAssignModal', 'GET /erp/api/users?team=DRAWING {}', '창 열림 batchAssignModal']);
  });

  it.each<[string, object]>([
    ['부트스트랩이 없는 화면', { bootstrap: false }],
    ['창이 없는 화면', { before: (main: HTMLElement) => { need(main, '#batchAssignModal').id = 'gone'; } }],
    ['목록 자리가 없는 화면', { before: (main: HTMLElement) => { need(main, BATCH_LIST).removeAttribute('id'); } }],
  ])('%s에서는 눌러도 가만히 있는다', async (_name, options) => {
    const { log } = await same(async (tab) => {
      tab.click('#select-all');
      await tab.press(OPEN_BATCH);
    }, options);
    expect(log).toEqual([]);
  });

  it('담당을 고르지 않으면 고르라고 알리고, 물음에 아니라고 하면 보내지 않는다', async () => {
    const { log } = await same(async (tab) => {
      await ready(tab);
      tab.check(user('batch', 12), false);
      await tab.press(SAVE);
      tab.check(user('batch', 12));
      await tab.press(SAVE);
    }, { confirm: false });
    expect(log).toEqual([PICK_ONE, ASK]);
  });

  it('저장되면 알리고 창을 닫은 뒤 화면을 새로 읽는다', async () => {
    const { log } = await same(async (tab) => {
      tab.server.on(POST, () => json({ success: true, message: '2건의 주문에 담당자가 지정되었습니다' }));
      await ready(tab);
      await tab.press(SAVE);
    });
    expect(log).toEqual([ASK, SENT, '알림 2건의 주문에 담당자가 지정되었습니다', '창 닫힘 batchAssignModal', '새로 읽음']);
  });

  it.each<[string, () => Response, string[]]>([
    ['거절', json({ success: false, message: '도면 담당자 지정 권한이 없습니다.' }, 403), ['알림 오류: 도면 담당자 지정 권한이 없습니다.']],
    ['까닭 없는 거절', json({ success: false }, 500), ['알림 오류: undefined']],
    ['빈 까닭', json({ success: false, message: '' }, 500), ['알림 오류: ']],
    ['JSON 이 아닌 답', page(502), ['오류 SyntaxError', BROKEN]],
    ['비어 있는 답', json(null), ['오류 TypeError', BROKEN]],
    ['끊긴 망', cut, ['오류 TypeError', BROKEN]],
  ])('저장이 안 되면 창을 둔 채 까닭을 알린다: %s', async (_name, answer, said) => {
    const { log } = await same(async (tab) => {
      tab.server.on(POST, () => answer);
      await ready(tab);
      await tab.press(SAVE);
    });
    expect(log).toEqual([ASK, SENT, ...said]);
  });
});

describe('주문 하나', () => {
  const SAVE = '#btn-save-single-assign';
  const POST = 'POST /api/orders/2/assign-draftsman';
  const SENT = `${POST} {"user_ids":[11,12]} ${JSON_HEAD}`;

  /** 2번 주문의 창을 열고 이영희를 더 고른다. */
  async function ready(tab: Tab): Promise<void> {
    assigned(tab, 2, [11]);
    await tab.press(openSingle(2));
    tab.check(user('single', 12));
    tab.take();
  }

  it('받는 동안 로딩 글을 보이고, 지금 맡은 사람을 골라 둔 채 연다', async () => {
    const { log } = await same(async (tab) => {
      const slow = delayed();
      tab.server.on('GET /api/orders/2/structured', () => slow.reply);
      await tab.press(openSingle(2));
      expect(need(tab.main, SINGLE_LIST).innerHTML).toBe('<div class="text-center text-muted">로딩 중...</div>');
      slow.send(json({ success: true, structured_data: { assignments: { drawing_assignee_user_ids: [12] } } }));
      await answered();
      expect(people(tab, SINGLE_LIST)).toEqual(['김철수 (DRAWING)', '<b>이영희</b> (DRAWING)*']);
    });
    expect(log).toEqual(['창 열림 singleAssignModal', 'GET /api/orders/2/structured {}', 'GET /erp/api/users?team=DRAWING {}']);
  });

  it('휴대폰 카드의 담당자 단추로도 열리고, 카드는 상세로 가지 않는다', async () => {
    const { log } = await same(async (tab) => {
      assigned(tab, 3, []);
      await tab.press('.erp-drawing-mobile-card[data-order-id="3"] .foms-drawing-queue-card__assignee');
    });
    expect(log).toEqual(['창 열림 singleAssignModal', 'GET /api/orders/3/structured {}', 'GET /erp/api/users?team=DRAWING {}']);
  });

  it.each<[string, () => Response]>([
    ['서버 오류', json({ success: true, structured_data: { assignments: { drawing_assignee_user_ids: [11] } } }, 500)],
    ['거절', json({ success: false, structured_data: { assignments: { drawing_assignee_user_ids: [11] } } })],
    ['빈 자료', json({ success: true })],
    ['담당 칸이 없는 자료', json({ success: true, structured_data: {} })],
    ['번호가 글자인 자료', json({ success: true, structured_data: { assignments: { drawing_assignee_user_ids: ['11'] } } })],
    ['JSON 이 아닌 답', page(200)],
    ['끊긴 망', cut],
  ])('지금 맡은 사람을 못 받아도 아무도 고르지 않은 채 연다: %s', async (_name, answer) => {
    await same(async (tab) => {
      tab.server.on('GET /api/orders/2/structured', () => answer);
      await tab.press(openSingle(2));
      expect(people(tab, SINGLE_LIST)).toEqual(['김철수 (DRAWING)', '<b>이영희</b> (DRAWING)']);
    });
  });

  it('사람 번호가 글자로 오면 지금 맡은 사람이어도 골라 두지 않는다', async () => {
    await same(async (tab) => {
      assigned(tab, 2, [12]);
      tab.server.on(USER_URL, () => json({ success: true, users: [{ id: '12', name: '이영희', team: '도면' }] }));
      await tab.press(openSingle(2));
      expect(people(tab, SINGLE_LIST)).toEqual(['이영희 (도면)']);
    });
  });

  it.each<[string, () => Response, string]>([
    ['빈 목록', json({ success: true, users: [] }), '도면팀 사용자가 없습니다.'],
    ['끊긴 망', cut, '사용자 목록 로드 실패'],
  ])('도면팀을 못 받으면 까닭을 적는다: %s', async (_name, answer, text) => {
    await same(async (tab) => {
      assigned(tab, 2, [11]);
      tab.server.on(USER_URL, () => answer);
      await tab.press(openSingle(2));
      expect(textOf(tab.main, SINGLE_LIST)).toBe(text);
    });
  });

  it.each<[string, object]>([
    ['부트스트랩이 없는 화면', { bootstrap: false }],
    ['창이 없는 화면', { before: (main: HTMLElement) => { need(main, '#singleAssignModal').id = 'gone'; } }],
    ['목록 자리가 없는 화면', { before: (main: HTMLElement) => { need(main, SINGLE_LIST).removeAttribute('id'); } }],
  ])('%s에서는 눌러도 가만히 있는다', async (_name, options) => {
    const { log } = await same((tab) => tab.press(openSingle(2)), options);
    expect(log).toEqual([]);
  });

  it('주문을 고르지 않았으면 가만히 있고, 담당을 고르지 않았으면 고르라고 알린다', async () => {
    const { log } = await same(async (tab) => {
      await tab.press(SAVE);
      expect(tab.take()).toEqual([]);
      assigned(tab, 2, []);
      await tab.press(openSingle(2));
      tab.take();
      await tab.press(SAVE);
    });
    expect(log).toEqual([PICK_ONE]);
  });

  it('저장되면 알리고 창을 닫은 뒤 화면을 새로 읽는다', async () => {
    const { log } = await same(async (tab) => {
      tab.server.on(POST, () => json({ success: true, message: '담당자가 지정되었습니다' }));
      await ready(tab);
      await tab.press(SAVE);
    });
    expect(log).toEqual([SENT, '알림 담당자가 지정되었습니다', '창 닫힘 singleAssignModal', '새로 읽음']);
  });

  it.each<[string, () => Response, string[]]>([
    ['거절', json({ success: false, message: '권한이 없습니다.' }, 403), ['알림 오류: 권한이 없습니다.']],
    ['까닭 없는 거절', json({ success: false }, 500), ['알림 오류: 저장 실패']],
    ['JSON 이 아닌 답', page(502), ['오류 SyntaxError', BROKEN]],
    ['끊긴 망', cut, ['오류 TypeError', BROKEN]],
  ])('저장이 안 되면 창을 둔 채 까닭을 알린다: %s', async (_name, answer, said) => {
    const { log } = await same(async (tab) => {
      tab.server.on(POST, () => answer);
      await ready(tab);
      await tab.press(SAVE);
    });
    expect(log).toEqual([SENT, ...said]);
  });

  it('저장을 두 번 누르면 요청도 두 번 나간다', async () => {
    const { log } = await same(async (tab) => {
      const slow = delayed();
      tab.server.on(POST, () => slow.reply);
      await ready(tab);
      tab.click(SAVE);
      await tab.press(SAVE);
      slow.send(json({ success: true, message: '됨' }));
    });
    expect(log.filter((line) => line === SENT)).toHaveLength(2);
    expect(log.slice(2)).toEqual(['알림 됨', '창 닫힘 singleAssignModal', '새로 읽음', '알림 됨', '창 닫힘 singleAssignModal', '새로 읽음']);
  });
});
