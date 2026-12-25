/** 승인 대기의 다른 보기 — 옛 화면과 새 화면을 통째로 켜서 켠 뒤 · 누른 뒤마다 화면과 보낸 요청을 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { draw, seen, serve, type Answer, type View } from './inbox-views-page';
import { oldFunctions } from './old-screen';

/** 누르기(선택자 · 몇 번째) · 글 적기 · 시간 보내기. */
type Step = [string, number?] | { type: string } | { wait: number };

const START = { recheck: ['recheck', 'startRecheck'], releases: ['releases', 'startReleases'], learned: ['learned', 'startLearned'] } as const;

function startOld(view: View): void {
  for (const flag of ['__FOMS_DS_RECHECK_BOUND', '__FOMS_DS_RELEASES_BOUND', '__FOMS_DS_LEARNED_BOUND']) {
    delete (window as unknown as Record<string, unknown>)[flag];
  }
  oldFunctions('FOMS_DS_INBOX_KIT', 'brain-view.js', 'brain-dom.js', 'brain-review-view.js', 'ds/ds-inbox-view.js',
    'ds/ds-inbox-plain.js', 'ds/ds-inbox-kit.js', `ds/ds-inbox-${view}.js`);
}

async function loadNew(view: View): Promise<(root: HTMLElement) => void> {
  vi.resetModules();  // kit 의 ctx() 는 한 번만 읽고 기억한다
  const [file, name] = START[view];
  const made = await import(`../../../frontend/knowledge/inbox/${file}.ts`) as Record<string, (root: HTMLElement) => void>;
  return made[name]!;
}

async function play(side: 'old' | 'new', view: View, replies: Record<string, Answer[]>, steps: Step[], isAdmin: boolean): Promise<unknown[]> {
  vi.clearAllTimers();  // 앞 화면이 걸어 둔 다시 읽기를 버린다
  const start = side === 'new' ? await loadNew(view) : null;  // 불러오는 동안에도 시계가 불린다
  let now = 1000;
  vi.spyOn(window.performance, 'now').mockImplementation(() => (now += 37));
  const root = draw(view, isAdmin);
  const sent = serve(replies);
  if (start) start(root);
  else startOld(view);
  await vi.advanceTimersByTimeAsync(0);
  const shots = [seen(sent)];
  for (const step of steps) {
    if (Array.isArray(step)) {
      const target = document.querySelectorAll<HTMLElement>(step[0])[step[1] || 0];
      expect(target, step[0]).toBeTruthy();
      target!.click();
    } else if ('type' in step) document.querySelector('textarea')!.value = step.type;
    else await vi.advanceTimersByTimeAsync(step.wait);
    await vi.advanceTimersByTimeAsync(0);
    shots.push(seen(sent));
  }
  return shots;
}

async function same(view: View, replies: Record<string, Answer[]>, steps: Step[] = [], isAdmin = true): Promise<void> {
  const before = await play('old', view, replies, steps, isAdmin);
  const after = await play('new', view, replies, steps, isAdmin);
  expect(after).toEqual(before);
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

const ITEM = { key: 'common/a', name: '합성 규칙', type: 'lesson', overdue: true, days: -3, checked_at: '2026-01-02', usage_count: 4,
  snippet: '합성 글', open: false, version: 2 };
const ITEMS = [ITEM, { ...ITEM, key: 'common/b', overdue: false, days: 0, checked_at: '', snippet: '', open: true },
  { ...ITEM, key: 'common/c', days: 5, type: 'none' }];
const LINK = { kind: 'applies_to', from: 'common/a', to: 'common/d', version: 1, from_name: '합성 문', to_name: '합성 문짝',
  line: '글이 바뀌었어요.', then: '옛 글', now: '새 글', close_only: false, open: false };
const LINKS = [LINK, { ...LINK, from: 'common/e', close_only: true, then: '', now: '' }, { ...LINK, from: 'common/f', open: true, then: '', now: '새' },
  { ...LINK, kind: 'x', from: 'common/g', now: '' }];
const RECHECK = 'GET /api/brain/recheck';
const CONFIRM = 'POST /api/brain/recheck/confirm';
const ANSWER = 'POST /api/brain/recheck/link';
const recheck = (items: unknown[], links?: unknown[], total = 0): Answer => ({ data: { items, links,
  counts: { line: '확인할 것 3건', total: items.length, links: { total } } } });

describe('다시 확인', () => {
  it('줄 · 연결 줄을 그리고 아직 맞음 · 연결 답을 보내는 것이 같다', () => same('recheck',
    { [RECHECK]: [recheck(ITEMS, LINKS, 4), recheck([], [], 2)], [CONFIRM]: [{ data: { message: '확인했습니다.' } }],
      [ANSWER]: [{ data: { message: '' } }] },
    [['[data-recheck-ok]'], ['[data-link-answer="keep"]'], ['[data-link-answer="close"]', 1], ['[data-ds-recheck]'],
      { wait: 600 }, { wait: 300 }, { wait: 1000 }]));

  it('보내기가 안 되거나 그사이 바뀌었을 때가 같다', () => same('recheck',
    { [RECHECK]: [recheck(ITEMS, LINKS, 4), recheck([], [], 0), { error: '읽기 실패' }], [CONFIRM]: [{ error: '확인 실패' }],
      [ANSWER]: [{ error: '연결 실패' }, { error: '바뀜', data: { code: 'BRAIN_BASE_CHANGED' } }] },
    [['[data-recheck-ok]'], ['[data-link-answer="keep"]'], ['[data-link-answer="close"]'], { wait: 1200 }]));

  it('읽기가 안 되거나 빈 목록일 때가 같다', async () => {
    await same('recheck', { [RECHECK]: [{ error: '읽지 못했습니다.' }] });
    await same('recheck', { [RECHECK]: [recheck([])] });
    await same('recheck', { [RECHECK]: [recheck([], undefined, 5)] });
  });
});

const RELEASES = 'GET /api/brain/releases?page=';
const RELEASE = { number: 7, day: '2026-02-03', import: false, layers: [{ layer: 'rules', counts: { update: 2, link_add: 1 } },
  { layer: '', counts: {}, rollback: { into: 9, at: '2026-02-04' } }] };
const pageOf = (page: number, pages: number, items: unknown[]): Answer => ({ data: { items, page, pages, total: items.length ? 40 : 0, per_page: 20 } });
const DIFF = { layers: [{ layer: 'rules', total: 5, more: 2, changes: [{ op: 'update', title: '합성 이름', key: 'a' },
  { op: 'link_add', name: 'n', key: 'b', link_kind: 'applies_to', link_to_title: '끝' }, { op: 'zz', key: 'c', link_kind: 'x', link_to_name: '이름' },
  { op: 'update', key: 'd', link_kind: 'x', link_to: 'common/z' }] }, { layer: '', total: 0, changes: [] }] };
const releases = { [RELEASES + '1']: [pageOf(1, 2, [RELEASE, { ...RELEASE, number: 6, day: '', import: true }])],
  [RELEASES + '2']: [pageOf(2, 2, [{ ...RELEASE, number: 5 }])],
  'GET /api/brain/releases/7': [{ data: DIFF }], 'GET /api/brain/releases/6': [{ error: '차이를 못 읽음' }],
  'POST /api/brain/releases/7/rollback': [{ error: '되돌리지 못함' }, { data: { message: '되돌렸습니다.' } }] };
const DIFF_BUTTON = '.fb-release > .f-row > button';

describe('판 · 기록', () => {
  it('차이 보기 · 쪽 넘기기가 같다', () => same('releases', releases,
    [[DIFF_BUTTON], [DIFF_BUTTON], [DIFF_BUTTON], [DIFF_BUTTON, 1], [DIFF_BUTTON, 1], [DIFF_BUTTON, 1],
      ['[data-ds-releases-next]'], ['[data-ds-releases-prev]']]));

  it('층 되돌리기(열기 · 취소 · 실패 · 성공)가 같다', () => same('releases', releases,
    [['.fb-release li > span > button'], ['.f-btn-minimal'], ['.fb-release li > span > button'], ['.f-btn-danger'], ['.f-btn-danger']]));

  it('사장 아닌 사람 · 빈 목록 · 읽기 실패가 같다', async () => {
    await same('releases', releases, [], false);
    await same('releases', { [RELEASES + '1']: [pageOf(1, 1, [])] });
    await same('releases', { [RELEASES + '1']: [{ error: '읽지 못함' }] });
  });
});

const LEARNED = 'GET /api/brain/learned';
const ONE = { id: 1, key: 'common/a', state: 'ok', seen: false, kind: '새 지식', type: 'lesson', title: '합성 제목', text: '합성 글',
  before: '', now: '', at: '2026-03-04', why: '합성 상담', can_fix: true, can_undo: true };
const learnedItems = [ONE, { ...ONE, id: 2, state: 'changed', seen: true, before: '앞 글', now: '지금 글', can_undo: false },
  { ...ONE, id: 3, state: 'gone', can_fix: false, can_undo: false }, { ...ONE, id: 4, state: 'changed', now: null }];
const learned = (items: unknown[]): Answer => ({ data: { items, counts: { line: '새 것 2건', new: 2 } } });
const row = (id: number, name: string): [string] => [`[data-learned-id="${id}"] [data-learned-act="${name}"]`];

describe('배운 것', () => {
  it('확인 · 수정(빈 글 · 취소 · 반영) · 삭제(두 번)가 같다', () => same('learned',
    { [LEARNED]: [learned(learnedItems)], 'POST /api/brain/learned/1/seen': [{ data: { message: '확인' } }],
      'POST /api/brain/learned/2/fix': [{ data: { message: '고쳤습니다.' } }], 'POST /api/brain/learned/4/undo': [{ data: { message: '지웠습니다.' } }] },
    [row(1, 'seen'), row(2, 'edit'), row(2, 'edit'), { type: '  ' }, row(2, 'fix'), row(2, 'cancel'), row(2, 'edit'),
      { type: ' 새 글 ' }, row(2, 'fix'), { wait: 600 }, row(4, 'undo'), row(4, 'undo-sure'), { wait: 700 }, row(4, 'undo-sure'),
      ['[data-ds-learned]'], { wait: 600 }]));

  it('보내기 · 읽기가 안 될 때와 빈 목록이 같다', async () => {
    await same('learned', { [LEARNED]: [learned(learnedItems)], 'POST /api/brain/learned/1/seen': [{ error: '실패' }] }, [row(1, 'seen')]);
    await same('learned', { [LEARNED]: [{ error: '읽지 못함' }] });
    await same('learned', { [LEARNED]: [learned([])] });
  });
});

describe('제 자리가 없으면', () => {
  it('아무 일도 하지 않는다', async () => {
    for (const view of ['recheck', 'releases', 'learned'] as const) {
      const root = draw(view);
      root.querySelector(`[data-ds-${view}]`)!.remove();
      const sent = serve({});
      (await loadNew(view))(root);
      expect(sent).toEqual([]);
    }
  });
});
