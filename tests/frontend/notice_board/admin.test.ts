/** 관리자 공지 목록과 확인 현황. 옛 파일과 새 파일에 같은 일을 시키고 화면 · 보낸 요청 · 물어본 글이 같은지 본다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import listText from '../../../static/js/admin/notices-list.js?raw';
import statusText from '../../../static/js/admin/notices-status.js?raw';
import listPage from '../../../templates/notice_board/admin_list.html?raw';
import statusPage from '../../../templates/notice_board/admin_status.html?raw';
import { plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

type Reply = () => Response;
type Which = 'old' | 'new';

const FLASH = 'foms-notice-flash';
const NOW = new Date('2026-12-10T12:00:00');

const json = (body: unknown, status = 200): Reply => () => new Response(JSON.stringify(body), { status });
const good = (data: unknown): Reply => json({ success: true, data });
const cut: Reply = () => { throw new TypeError('Failed to fetch'); };

/** 두 화면이 함께 겪는 나쁜 답. */
const BAD: [string, Reply][] = [
  ['끊김', cut],
  ['JSON 아님', () => new Response('<b>점검 중</b>', { status: 502 })],
  ['null', json(null)],
  ['글자', json('글')],
  ['까닭 있음', json({ success: false, error: '권한이 없어요 <b>' }, 403)],
  ['까닭 없음', json({}, 500)],
  ['200 인데 실패', json({ success: false })],
  ['500 인데 성공', json({ success: true, data: [] }, 500)],
  ['까닭이 묶음', json({ success: false, error: { code: 'X', message: '막힘' } }, 400)],
];

const NOTICES = [
  { id: 1, title: '배송 <안내>', pinned: true, display_mode: 'POPUP', audience_label: '본사 전체 + 협력사: 가나', created_by_name: '홍길동',
    created_at: '2026-12-01 09:30:00', starts_at: null, ends_at: null, ack: { total: 7, acked: 3 } },
  { id: 2, title: '', display_mode: 'LIST', audience_label: '', created_at: '모름', starts_at: '2026-12-11T09:00', ack: null },
  { id: 3, title: '끝난 글', display_mode: 'NEW', audience_label: ' + 본사', ends_at: '2026-12-10T12:00:00', ack: { total: 0, acked: 0 } },
  { id: 4, title: '지금', starts_at: '2026-12-10 12:00:00', ends_at: '2026-12-10T12:00:01', ack: { total: '5', acked: '글' } },
  { id: 5, title: '이상한 날짜', starts_at: '언젠가', ends_at: '글' },
];

const people = (side: string) => [
  { user_id: 11, name: '홍길동', team_label: 'CS', org_name: '가나', acked_at: '2026-12-02T10:11:12', read_at: '2026-12-02T10:00:00' },
  { user_id: 12, name: `<i>${side}</i>`, read_at: '2026-12-03 08:00' },
  { user_id: 13, team_label: '영업', org_name: '다라' },
];
const FULL = { total: 6, acked: 2, staff: { total: 3, acked: 1, people: people('본사') }, partner: { total: 3, acked: 1, people: people('협력사') } };

/** 화면 하나를 옛것이나 새것으로 연다. 한 일마다 화면을 적는다. */
class Player {
  readonly log: unknown[] = [];
  readonly replies: Reply[] = [];
  agree = true;
  /** 여는 동안의 화면도 적을 수 있게, 첫 답은 이 문이 열려야 온다. */
  private openGate: () => void = () => undefined;
  private readonly gate = new Promise<void>((resolve) => { this.openGate = resolve; });

  constructor(private readonly which: Which, private readonly old: string, markup: string) {
    vi.resetModules();
    document.body.innerHTML = plainHtml(markup);
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      this.log.push(['요청', init.method ?? 'GET', url, init.credentials, init.headers, init.body]);
      const reply = this.replies.shift();
      await this.gate;
      if (!reply) throw new Error('답을 정하지 않은 요청');
      return reply();
    });
    vi.stubGlobal('confirm', (text: string) => { this.log.push(['물음', text]); return this.agree; });
  }

  async open(...replies: Reply[]): Promise<this> {
    this.replies.push(...replies);
    if (this.which === 'old') new Function(this.old)();
    else await import('../../../frontend/notice_board/admin/main');
    await this.wait('여는 중');
    this.openGate();
    return this.wait('열림');
  }

  find<T extends HTMLElement>(selector: string): T {
    const node = document.querySelector<T>(selector);
    if (!node) throw new Error(`${selector} 이(가) 없습니다.`);
    return node;
  }

  note(word: string): void {
    const bars = Array.from(document.querySelectorAll('progress'), (bar) => [bar.value, bar.max]);
    const off = Array.from(document.querySelectorAll('button'), (button) => button.disabled);
    this.log.push([word, document.body.innerHTML.replace(' data-started="true"', ''), bars, off]);
  }

  async wait(word: string): Promise<this> {
    for (let turn = 0; turn < 4; turn += 1) await nextTurn();
    this.note(word);
    return this;
  }

  /** 누른 바로 뒤와 답이 온 뒤를 모두 적는다. */
  async click(selector: string, ...replies: Reply[]): Promise<this> {
    this.replies.push(...replies);
    this.find(selector).click();
    this.note(`${selector} 누름`);
    return this.wait(`${selector} 뒤`);
  }
}

const LIST = plainHtml(listPage);
const STATUS = statusPage.replace('{{ api_base }}/{{ notice_id }}/status"', '/api/admin/notices/7/status"');

/** 같은 일을 옛것과 새것에 시켜 견주고, 새것이 적은 것을 돌려준다. */
async function same(play: (which: Which) => Promise<Player>): Promise<string> {
  const old = (await play('old')).log;
  const made = (await play('new')).log;
  expect(made).toEqual(old);
  return JSON.stringify(made);
}
const list = (which: Which): Player => new Player(which, listText, LIST);
const status = (which: Which): Player => new Player(which, statusText, STATUS);

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: NOW });
  window.sessionStorage.clear();
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it.each([
  ['목록 그대로', NOTICES],
  ['items 에 담긴 것', { items: NOTICES }],
  ['빈 목록', []],
  ['내용 없음', null],
  ['모르는 꼴', { rows: 1 }],
])('목록을 옛것과 같게 그린다 (%s)', async (_name, data) => {
  await same((which) => list(which).open(good(data)));
});

it('공지마다 상태 · 보이는 방식 · 받는 쪽 · 확인한 사람 수를 보인다', async () => {
  const drawn = await same((which) => list(which).open(good(NOTICES)));
  for (const text of ['맨 위 고정', '예정', '끝남', '게시 중', '확인 창', '목록에만', '확인 3 / 7명', '기간 없음(계속)', '(제목 없음)', '/admin/notices/1/edit']) {
    expect(drawn).toContain(text);
  }
  expect(drawn).toContain('배송 &lt;안내&gt;');
});

it('템플릿이 적어 준 주소를 쓰고, 없으면 정해 둔 주소를 쓴다', async () => {
  const markup = LIST.replace('data-api-url=""', 'data-api-url="/other/api"').replace('data-page-base=""', 'data-page-base="/other"');
  const drawn = await same((which) => new Player(which, listText, markup).open(good(NOTICES)));
  expect(drawn).toContain('/other/api');
  expect(drawn).toContain('/other/1/status');
});

it.each(BAD)('목록을 받지 못하면 까닭을 옛것과 같게 보인다 (%s)', async (_name, reply) => {
  expect(await same((which) => list(which).open(reply))).toContain('공지를 불러오지 못했어요.');
});

it('물어본 뒤에 지우고 목록을 다시 받는다', async () => {
  const drawn = await same(async (which) => (await list(which).open(good(NOTICES)))
    .click('[data-notice-delete="1"]', good(null), good(NOTICES.slice(1))));
  expect(drawn).toContain('["요청","DELETE","/api/admin/notices/1"');
  expect(drawn).toContain('공지를 지웠어요.');
});

it('지우지 않겠다고 하면 아무것도 보내지 않는다', async () => {
  const drawn = await same(async (which) => {
    const player = await list(which).open(good(NOTICES));
    player.agree = false;
    return player.click('[data-notice-delete="2"]');
  });
  expect(drawn).toContain('이 공지');
  expect(drawn).not.toContain('DELETE');
});

it.each(BAD)('지우지 못하면 단추를 다시 살린다 (%s)', async (_name, reply) => {
  await same(async (which) => (await list(which).open(good(NOTICES))).click('[data-notice-delete="1"]', reply));
});

it('저장했다는 글은 한 번만 보인다', async () => {
  const drawn = await same(async (which) => {
    window.sessionStorage.setItem(FLASH, '공지를 올렸어요.');
    const player = await list(which).open(good([]));
    expect(window.sessionStorage.getItem(FLASH)).toBeNull();
    return player;
  });
  expect(drawn).toContain('공지를 올렸어요.');
});

it('저장소가 막혀 있어도 목록은 나온다', async () => {
  const blocked = vi.spyOn(window, 'sessionStorage', 'get').mockImplementation(() => { throw new Error('막힘'); });
  expect(await same((which) => list(which).open(good(NOTICES)))).toContain('확인 3 / 7명');
  expect(blocked).toHaveBeenCalledTimes(2);
});

it.each([
  ['모두 있음', FULL],
  ['협력사만', { ...FULL, staff: { total: 0, acked: 0, people: [] } }],
  ['아무도 없음', { total: 0, acked: 0 }],
  ['내용 없음', null],
  ['숫자가 아님', { total: '글', acked: null, staff: null, partner: { total: 'x', people: '글' } }],
  ['반올림', { total: 3, acked: 2, staff: { total: 3, acked: 2, people: people('본사') } }],
])('확인 현황을 옛것과 같게 그린다 (%s)', async (_name, data) => {
  await same((which) => status(which).open(good(data)));
});

it('본사에 받는 사람이 없으면 협력사 탭을 먼저 연다', async () => {
  await same((which) => status(which).open(good({ ...FULL, staff: { total: 0 } })));
  expect(document.querySelector('[aria-selected="true"]')?.getAttribute('data-status-tab')).toBe('partner');
});

it('탭 · 안 한 사람만 · 새로 보기를 차례로 눌러도 같다', async () => {
  const all = { acked_at: '2026-12-09T01:02:03', name: '김철수' };
  const later = { total: 1, acked: 1, staff: { total: 1, acked: 1, people: [all] }, partner: { total: 0, acked: 0 } };
  const drawn = await same(async (which) => {
    const player = await status(which).open(good(FULL));
    await player.click('[data-status-tab="partner"]');
    await player.click('[data-status-only-pending]');
    await player.click('[data-status-tab="staff"]');
    await player.click('[data-status-refresh]', good(later));
    await player.click('[data-status-only-pending]');
    await player.click('[data-status-tab="partner"]');
    return player.click('[data-status-refresh]', good(FULL));
  });
  for (const text of ['확인 12-02 10:11', '읽기만 12-03 08:00', '아직 안 봄', '사용자 13', '모두 확인했어요.', '협력사 받는 사람이 없어요.']) {
    expect(drawn).toContain(text);
  }
});

it.each(BAD)('현황을 받지 못하면 까닭을 보이고, 다시 받으면 지운다 (%s)', async (_name, reply) => {
  const drawn = await same(async (which) => {
    const player = await status(which).open(reply);
    await player.click('[data-status-tab="partner"]');
    await player.click('[data-status-refresh]', good(FULL));
    return player.click('[data-status-refresh]', reply);
  });
  expect(drawn).toContain('확인 현황을 불러오지 못했어요.');
});
