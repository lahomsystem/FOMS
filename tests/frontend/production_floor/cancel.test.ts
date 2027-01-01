/** 취소하면 제작 시작도 취소되는지 미리 알리는 일이 옛것과 같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import type { Pending } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { close, modalHidden, no, press, run, saved } from './board-parts-scene';
import { type Answer, type Step, click, ok, refuse, sentOf, wait } from './home-screen';
import { offered, play, win } from './modal-scene';

const YES = ok({ run_cancelled: true });
const NO = ok({ run_cancelled: false });
const STALE = no('그사이 다른 도면이 바뀌었어요.', { code: 'CANCEL_NOTICE_STALE' });
/** 거절되면 화면이 새 소식부터 받아 온다. 그 답이다. */
const REFRESH = refuse();
const START_ONLY = '이 주문에서 시작한 도면이 이것뿐이라 제작 시작도 같이 취소돼요.';
const WORK_ONLY = '이 주문에서 작업한 도면이 이것뿐이라 제작 시작도 같이 취소돼요.';
const body = (): string => need(document, '[data-pp-modal-body]').textContent ?? '';
const error = (): string => need(document, '[data-pp-modal-err]').textContent ?? '';
const locked = (): boolean => need(document, '.foms-prod-change-modal__foot [data-pp-modal-run]').hasAttribute('aria-disabled');
const undo = press('1/1', 'undo');
const posts = (seen: Parameters<typeof sentOf>[0]): Record<string, unknown>[] => (
  (sentOf(seen) as [string, string, Record<string, unknown>][]).filter(([method]) => method === 'POST').map(([, , sent]) => sent));

/** 시험하는 때에 답하는 서버. */
const late = (replies: ((answer: unknown) => void)[]) => (log: unknown[][]): void => {
  replies.length = 0;
  vi.stubGlobal('fetch', (url: string, { method, body: sent }: RequestInit = {}) => {
    log.push(['fetch', url, { method, body: sent }]);
    return new Promise((resolve) => { if (method !== 'POST') replies.push((data) => { resolve(new Response(JSON.stringify({ success: true, data }))); }); });
  });
};
const replyNow = (replies: ((answer: unknown) => void)[], cancelled = true): Step => () => { replies.shift()?.({ run_cancelled: cancelled }); };

/** 창과 카드까지 모두 새것으로 바꾼다. */
const allNew = {
  'parts-modal': async () => { (await import('../../../frontend/production_floor/board/modal')).startModal(); },
  'parts-cancel': async () => { (await import('../../../frontend/production_floor/board/cancel')).startCancel(); },
  parts: async () => { (await import('../../../frontend/production_floor/board/parts')).startParts(); },
};
const READ = '안내가 바뀌었어요. 읽어 보고 다시 눌러 주세요.';

describe('창을 열 때 묻는다', () => {
  it('제작 시작도 취소되면 옛것처럼 한 줄로 알리고, 보였다고 함께 보낸다', async () => {
    const seen = await play({ answers: [YES, saved('1/1', 'need')], steps: [undo, run] });
    expect(seen.log.find(([kind]) => kind === 'fetch')).toMatchObject([
      'fetch', expect.stringMatching(/^\/api\/production\/part-marks\/cancel-preview\?.*drawing_key=orders%2F1%2Fdrawing%2F1\.png/),
      { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } },
    ]);
    expect(seen.shots[1]?.[0].html).toMatch(/aria-disabled="true"/);
    expect(seen.shots[1]?.[1].html).toContain(WORK_ONLY);
    expect(posts(seen)).toMatchObject([{ action: 'undo', seen_cancel: true }]);
  });

  it.each<[string, Answer]>([
    ['아니라고 하면', NO], ['거절하면', refuse('못 해요', 403)], ['끊기면', 'cut'], ['답이 JSON 이 아니면', [200, '<html>']],
    ['답이 비었으면', [200, null]], ['내용이 없으면', [200, { success: true, data: null }]],
    ['성공이라고 하지 않으면', [200, { success: 1, data: { run_cancelled: true } }]], ['참이 아닌 값이면', ok({ run_cancelled: 'true' })],
  ])('%s 옛것처럼 줄 없이 열고, 보이지 않았다고 보낸다', async (_name, answer) => {
    const seen = await play({ answers: [answer, refuse()], steps: [undo, run] });
    expect(seen.shots[1]?.[1].html).not.toContain('제작 시작도 같이 취소돼요');
    expect(posts(seen)).toMatchObject([{ action: 'undo', seen_cancel: false }]);
  });

  it('고르는 창에서는 옛것처럼 어느 단추인지 말하고, 다른 일에는 값을 싣지 않는다', async () => {
    const held = press('1/2', 'held');
    const seen = await play({ answers: [YES, refuse()], steps: [held, click('[data-pp-choice="remove"]')] });
    expect(seen.shots[1]?.[1].html).toContain('[시험보조 시작 취소]를 누르면 제작 시작도 같이 취소돼요.');
    expect(posts(seen)[0]).toMatchObject({ action: 'remove', seen_cancel: true });
    const done = await play({ answers: [YES, refuse()], steps: [held, click('[data-pp-choice="check"]')] });
    expect(posts(done)).toHaveLength(1);
    expect(posts(done)[0]).not.toHaveProperty('seen_cancel');
  });

  it('취소가 아닌 창에서는 옛것처럼 묻지 않는다', async () => {
    const seen = await play({ steps: [press('2/1', 'basic')] });
    expect(sentOf(seen)).toEqual([]);
    expect(locked()).toBe(false);
  });

  it('단추가 여럿이면 옛것처럼 하나씩 묻고, 고른 사람까지 가려서 기억한다', async () => {
    const bodies: Record<string, unknown>[] = [];
    const pending: Pending = { action: 'held', cards: [] };
    const choices = [['remove', '가 취소', '', 13], ['remove', '나 취소', '', 15], ['release', '다 취소', '', null], ['done', '완료', '']] as const;
    const open: Step = () => { win().cancelLine?.(pending, { title: '', choices }, (action, target) => ({ action, target_user_id: target })); };
    const see = (action: string, target?: number): Step => () => {
      const sent: Record<string, unknown> = { action, target_user_id: target };
      win().seenCancel?.(pending, sent);
      bodies.push(sent);
    };
    const seen = await play({ answers: [YES, NO, YES], steps: [open, see('remove', 13), see('remove', 15), see('release'), see('done')] });
    expect(sentOf(seen).map((sent) => String((sent as unknown[])[1]).split('?')[1])).toEqual([
      'action=remove&target_user_id=13', 'action=remove&target_user_id=15', 'action=release&target_user_id=']);
    expect(body()).toBe('[가 취소] · [다 취소]를 누르면 제작 시작도 같이 취소돼요.');
    expect(bodies.slice(4)).toEqual(bodies.slice(0, 4));
    expect(bodies.slice(4).map((sent) => sent.seen_cancel)).toEqual([true, false, true, undefined]);
  });

  it('바로 취소하는 창에서는 옛것처럼 시작한 도면이라고 적는다', async () => {
    const pending: Pending = { action: 'release', cards: [] };
    await play({ answers: [YES], steps: [() => { win().cancelLine?.(pending, { title: '', target: 13 }, (action) => ({ action })); }] });
    expect(body()).toBe(START_ONLY);
  });
});

describe('답이 늦다', () => {
  it('3초가 지나면 옛것처럼 줄 없이 쓰게 하고, 그 뒤에 온 답은 버린다', async () => {
    const replies: ((answer: unknown) => void)[] = [];
    const seen = await play({ before: late(replies), steps: [undo, wait(2999), wait(1), replyNow(replies)] });
    expect(seen.shots[2]?.[1].html).toMatch(/aria-disabled="true"/);
    expect(seen.shots[3]?.[1].html).not.toMatch(/data-pp-modal-run[^>]*aria-disabled="true"/);
    expect(locked()).toBe(false);
    expect(body()).toBe('');
  });

  it('창을 닫은 뒤에 온 답은 옛것처럼 버린다', async () => {
    const replies: ((answer: unknown) => void)[] = [];
    await play({ before: late(replies), steps: [undo, close, replyNow(replies), wait(3000)] });
    expect(modalHidden()).toBe(true);
    expect(body()).toBe('');
  });

  describe.each([['새 창 · 옛 카드', {}], ['모두 새것', { swap: allNew }]])('기다리는 동안 누르면 (%s)', (_name, more) => {
    it('바로 저장하는 중이라고 보이고, 알릴 것이 없으면 이어서 한 번만 저장한다', async () => {
      const replies: ((answer: unknown) => void)[] = [];
      const seen = await play({ ...more, before: late(replies), steps: [undo, run, run, close, replyNow(replies, false)] });
      expect(seen.shots[2]?.[0].html).toContain('저장하는 중…');
      expect(seen.shots[4]?.[1].html).toContain('저장하는 중…');
      expect(posts(seen)).toMatchObject([{ action: 'undo', seen_cancel: false }]);
    });

    it('새로 알릴 것이 생기면 저장하지 않고, 읽고 다시 누르게 한다', async () => {
      const replies: ((answer: unknown) => void)[] = [];
      const seen = await play({ ...more, before: late(replies), steps: [undo, run, replyNow(replies), run] });
      expect(seen.shots[3]?.[1].html).toContain(WORK_ONLY);
      expect(seen.shots[3]?.[1].html).toContain(READ);
      expect(seen.shots[3]?.[1].html).not.toContain('저장하는 중…');
      expect(posts(seen)).toMatchObject([{ action: 'undo', seen_cancel: true }]);
    });

    it('답이 없으면 3초 뒤에 이어서 저장한다', async () => {
      const seen = await play({ ...more, before: late([]), steps: [undo, run, wait(3000)] });
      expect(seen.shots[3]?.[1].html).toContain('저장하는 중…');
      expect(posts(seen)).toMatchObject([{ action: 'undo', seen_cancel: false }]);
    });

    it('고르는 창이면 누른 단추대로 저장한다', async () => {
      const replies: ((answer: unknown) => void)[] = [];
      const steps = [press('1/2', 'held'), click('[data-pp-choice="check"]'), replyNow(replies, false)];
      expect(posts(await play({ ...more, before: late(replies), steps }))).toMatchObject([{ action: 'check' }]);
    });
  });
});

describe('창에 보인 것과 실제가 다르다고 거절한다', () => {
  it.each<[string, Answer, Answer, string, boolean]>([
    ['없던 줄이 생기면', NO, YES, WORK_ONLY, true], ['있던 줄이 없어지면', YES, NO, '', false],
  ])('%s 옛것처럼 다시 물어 고치고, 한 번 더 눌러야 보낸다', async (_name, first, second, line, shown) => {
    const seen = await play({ answers: [first, STALE, REFRESH, second, saved('1/1', 'need')], steps: [undo, run, run] });
    expect(seen.shots[2]?.[1].html).toContain('그사이 다른 도면이 바뀌었어요.');
    expect(posts(seen).map((sent) => sent.seen_cancel)).toEqual([!shown, shown]);
    expect(seen.shots[2]?.[1].html.includes(WORK_ONLY)).toBe(line !== '');
    expect(modalHidden()).toBe(true);
  });

  it('다른 까닭의 거절이나 묻지 않은 창이면 옛것처럼 맡지 않는다', async () => {
    const taken: unknown[] = [];
    const steps = [() => {
      const pending: Pending = { action: 'take', cards: [] };
      taken.push(win().staleCancel?.(pending, 'CANCEL_NOTICE_STALE', '글'));
      win().cancelLine?.({ ...pending, action: 'undo' }, { title: '' }, () => ({}));
      taken.push(win().staleCancel?.({ ...pending, cancel: {} }, 'OTHER', '글'));
    }];
    await play({ answers: [NO], steps });
    expect(taken).toEqual([false, false, false, false]);
    expect(error()).toBe('');
  });
});

it('확인 창이 없는 읽기 전용 화면에서는 옛것처럼 시작하지 않는다', async () => {
  const seen: boolean[] = [];
  await play({ page: 'board-viewer', steps: [() => { seen.push(offered()); }] });
  expect(seen).toEqual([false, false]);
});
