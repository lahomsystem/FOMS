/** 저장 보내기 · 답 가르기 · 머리글의 남은 수 표시를 옛것과 견준다. */
import { describe, expect, it } from 'vitest';
import { page, put, same } from './head_old_and_new';
import { asNewTab, badges, DRAFT, draft, last, load, openNow, openOld, pairOf, queue, reconnect, scripts, sentBodies, settle, show, site, wait, type Answer } from './write_site';

const SAVE = '/api/orders/1';
const post = (more: object = {}): object => ({ method: 'POST', body: '몸', headers: { 'X-If-Match': '처음', 'X-CSRF-Token': '비밀' }, ...more });

/** 끝난 모양을 글로 적는다. */
const outcome = async (work: Promise<unknown>): Promise<unknown> => work.then(
  (value) => ((value as Response).json ? ['답', (value as Response).status] : value),
  (error: Error) => ['실패', error.name, error.message],
);

describe('저장 보내기', () => {
  it.each([200, 404, 500])('서버가 %s 로 답하면 그대로 돌려준다', async (status) => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push({ status });
      note(await outcome(page.fomsWriteFetch(SAVE, post({ queue: true }))));
      note(site.device.all());
    });
    expect(log.slice(-2)).toEqual([[['답', status]], [[]]]);
  });

  it('끊겼을 때 넣겠다고 한 저장만 기기에 넣는다', async () => {
    const log = await same(scripts, async ({ note }) => {
      for (const more of [{}, { queue: 'true' }, { queue: true }]) {
        site.answers.push('offline');
        note(await outcome(page.fomsWriteFetch(DRAFT, post(more))));
        await settle();
      }
      site.answers.push('offline');
      note(await outcome(page.fomsWriteFetch(DRAFT)));
      note(site.device.all(), badges());
    });
    expect(log).toContainEqual([{ queued: true }]);
    expect(last(log)?.[0]).toEqual([expect.objectContaining({ id: 1, url: DRAFT, method: 'POST', body: '몸', subject: '7', headers: { 'x-if-match': '처음' } })]);
  });

  it('기기에 넣지 못하면 처음 실패를 알린다', async () => {
    const log = await same(scripts, async ({ note }) => {
      const attempt = async (): Promise<void> => {
        site.answers.push('offline');
        note(await outcome(page.fomsWriteFetch(DRAFT, post({ queue: true }))));
      };
      site.device.broken = true;
      await attempt();
      site.device.broken = false;
      document.querySelector('[data-offline-sw]')?.removeAttribute('data-offline-sw');
      await attempt();
      page.FOMS_OFFLINE_SW_ENABLED = true;
      await attempt();
    });
    expect(log.filter(([first]) => Array.isArray(first))).toEqual(Array(2).fill([['실패', 'TypeError', 'Failed to fetch']]));
    expect(log).toContainEqual([{ queued: true }]);
  });

  it('sync 가 없으면 기기에 넣지 않는다', async () => {
    const log = await same(pairOf(load.oldWrite, load.write), async ({ note }) => {
      site.answers.push('offline');
      note(await outcome(page.fomsWriteFetch(DRAFT, post({ queue: true }))));
    });
    expect(last(log)).toEqual([['실패', 'TypeError', 'Failed to fetch']]);
  });

  it('두 번 누른 저장은 부른 만큼만 나가고 저절로 다시 나가지 않는다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push('lost', {});
      note(await Promise.all([page.fomsMutationFetch(SAVE, post()), page.fomsMutationFetch(SAVE, post())]));
      await reconnect();
      await wait(120_000);
      note(site.device.all());
    });
    expect(sentBodies(log)).toHaveLength(2);
    expect(last(log)).toEqual([[]]);
  });
});

describe('답 가르기', () => {
  const ANSWERS: [string, Answer, string, string][] = [
    ['성공', { body: { success: true, data: { id: 1 } } }, 'ok', ''],
    ['성공 표시가 없는 답', { body: { id: 1 } }, 'ok', ''],
    ['빈 값', { body: false }, 'ok', ''],
    ['받지 않은 답', { body: { success: false, error: '날짜가 없습니다.' } }, 'error', '날짜가 없습니다.'],
    ['까닭이 객체', { status: 400, body: { error: { message: '칸이 비었습니다.' }, message: '다른 글' } }, 'error', '칸이 비었습니다.'],
    ['까닭이 빈 객체', { status: 400, body: { error: { code: 1 }, message: '옛 주소의 글' } }, 'error', '옛 주소의 글'],
    ['까닭이 null', { status: 400, body: { error: null } }, 'error', '처리에 실패했습니다. (HTTP 400)'],
    ['까닭이 글이 아님', { status: 400, body: { error: 5, message: { text: 1 } } }, 'error', '처리에 실패했습니다. (HTTP 400)'],
    ['권한 없음', { status: 403, body: {} }, '403', '권한이 없습니다.'],
    ['충돌', { status: 409, body: { message: '' } }, '409', '다른 요청과 충돌했습니다. 새로고침 후 다시 시도하세요.'],
    ['옛 정보', { status: 428, body: { error: '' } }, '428', '최신 정보가 아닙니다. 새로고침 후 다시 시도하세요.'],
    ['충돌에 까닭이 적힘', { status: 409, body: { error: '이미 확정했습니다.' } }, '409', '이미 확정했습니다.'],
    ['읽을 수 없는 답', { status: 502, text: '<html>' }, 'malformed', '서버 응답을 해석하지 못했습니다.'],
    ['null', { body: null }, 'malformed', '서버 응답을 해석하지 못했습니다.'],
    ['끊김', 'offline', 'network', '네트워크 오류가 발생했습니다. 다시 시도하세요.'],
  ];
  it.each(ANSWERS)('%s', async (_name, answer, kind, message) => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push(answer);
      note(await page.fomsMutationFetch(SAVE, post()));
    });
    expect(last(log)?.[0]).toMatchObject({ ok: kind === 'ok', kind, message });
  });

  it('끊겨서 기기에 넣었으면 queued 라고 답한다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push('offline');
      note(await page.fomsMutationFetch(DRAFT, post({ queue: true })));
    });
    expect(last(log)).toEqual([{ ok: true, kind: 'queued', status: 0, data: {}, message: '' }]);
  });

  const LIMITS: [string, object, number][] = [['정하지 않으면 15초', {}, 15_000], ['정한 시간', { timeoutMs: 3_000 }, 3_000]];
  it.each(LIMITS)('답이 없으면 그만둔다 — %s', async (_name, more, limit) => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push('silent');
      const done = page.fomsMutationFetch(SAVE, post(more)).then(note);
      await wait(limit - 1);
      note('아직');
      await wait(1);
      await done;
    });
    expect(last(log, 2)).toEqual(['아직']);
    expect(last(log)?.[0]).toMatchObject({ kind: 'timeout', message: '요청 시간이 초과되었습니다. 다시 시도하세요.' });
  });

  it('부르는 쪽이 그만두는 신호를 넘기면 그 신호만 따른다', async () => {
    const log = await same(scripts, async ({ note }) => {
      const mine = new AbortController();
      site.answers.push('silent');
      const done = page.fomsMutationFetch(SAVE, post({ signal: mine.signal })).then(note);
      await wait(20_000);
      note('아직');
      mine.abort();
      await done;
    });
    expect(last(log, 2)).toEqual(['아직']);
  });

  it('공용 시간을 바꾸면 그 시간을 쓴다', async () => {
    await same(scripts, async ({ note }) => {
      note(page.FOMS_MUTATION_TIMEOUT_MS);
      page.FOMS_MUTATION_TIMEOUT_MS = 1_000;
      site.answers.push('silent');
      const done = page.fomsMutationFetch(SAVE).then(note);
      await wait(1_000);
      await done;
    });
  });
});

describe('머리글의 표시', () => {
  const count = async (): Promise<number> => page.fomsSyncPendingCount() as Promise<number>;

  it('남은 수 · 전송 실패 · 숨김으로 바뀐다', async () => {
    const log = await same(scripts, async ({ note }) => {
      const see = async (name: string): Promise<void> => { await settle(); note(name, ...badges(), await count()); };
      await see('처음');
      site.online = false;
      await queue(draft('홍길동'));
      site.device.put({ ...draft('김철수'), subject: '8' });
      window.dispatchEvent(new Event('offline'));
      await see('끊김');
      site.answers.push('offline');
      await reconnect();
      await see('실패');
      page.fomsOfflineStore.notify(undefined);
      await see('실패가 이어짐');
      site.answers.push('offline');
      await page.fomsWriteFetch(DRAFT, post({ queue: true }));
      await see('새로 넣음');
      await reconnect();
      await see('다 보냄');
    });
    const seen = Object.fromEntries(log.map(([name, badge]) => [name, badge]));
    expect(seen).toMatchObject({
      끊김: [false, '대기 1건', 'foms-sync-badge--warn'],
      실패: [false, '전송 실패', 'foms-sync-badge--danger'],
      '새로 넣음': [false, '대기 2건', 'foms-sync-badge--warn'],
    });
  });

  it('보내는 스크립트가 없으면 이어졌을 때와 다시 볼 때 바로 센다', async () => {
    const log = await same(pairOf(load.oldWrite, load.write), async ({ note }) => {
      const steps: [string, () => Promise<void> | void][] = [
        ['이어짐', reconnect], ['가림', () => show(false)], ['다시 봄', () => show(true)],
        ['다 읽음', () => { document.dispatchEvent(new Event('DOMContentLoaded')); }],
      ];
      for (const [name, act] of steps) {
        site.device.put({ ...draft('홍길동'), id: undefined, subject: '7' });
        await act();
        await settle();
        note(name, badges()[0]);
      }
    });
    expect(log.map(([, badge]) => (badge as string[])[1])).toEqual(['대기 1건', '대기 1건', '대기 3건', '대기 4건']);
  });

  it.each(['complete', 'interactive'])('문서가 %s 일 때 실린 경우', async (state) => {
    const log = await same(pairOf(load.oldWrite, load.write), async ({ note }) => {
      await settle();
      note(badges()[0]);
    }, () => {
      put(document, 'readyState', () => state);
      site.device.put({ ...draft('홍길동'), subject: '7' });
    });
    expect(log).toEqual([[state === 'complete' ? [false, '대기 1건', 'foms-sync-badge--warn'] : [true, '', '']]]);
  });

  it('기기를 읽지 못하면 0 이다', async () => {
    await same(scripts, async ({ note }) => {
      site.device.put({ ...draft('홍길동'), subject: '7' });
      site.device.broken = true;
      note(await count());
      page.fomsOfflineStore.notify(true);
      await settle();
      note(badges());
    });
  });

  it('두 번 실려도 신호 하나에 한 번만 센다', async () => {
    const script = async ({ note }: { note: (...line: unknown[]) => void }): Promise<void> => {
      await settle();
      const before = site.device.openCount;
      page.fomsOfflineStore.notify(false);
      await settle();
      note(site.device.openCount - before);
    };
    const log = await same(pairOf(openOld, async () => { await openNow(); await openOld(); }), script);
    expect(last(log)).toEqual([1]);
    expect(await same(pairOf(openOld, async () => { await openOld(); await openNow(); }), script)).toEqual(log);
  });

  it('새것이 만든 저장소를 옛것이 읽고, 옛것이 만든 저장소를 새것이 읽는다', async () => {
    const making = (first: () => unknown, second: () => unknown) => async (): Promise<void> => {
      await first();
      await count();
      asNewTab();
      await second();
    };
    const script = async ({ note }: { note: (...line: unknown[]) => void }): Promise<void> => {
      note([...site.device.opened]);
      site.device.put({ ...draft('홍길동'), subject: '7' });
      note(await count());
    };
    const log = await same(pairOf(making(load.oldWrite, load.oldWrite), making(load.oldWrite, load.write)), script);
    expect(await same(pairOf(making(load.oldWrite, load.oldWrite), making(load.write, load.oldWrite)), script)).toEqual(log);
  });
});
