/** 끊긴 동안 넣어 둔 저장은 차례대로 한 번씩만 나간다. 옛것과 새것에 같은 일을 시켜 견준다. */
import { describe, expect, it } from 'vitest';
import { page, put, same } from './head_old_and_new';
import {
  asNewTab, badges, DAY, draft, last, NOW, openNow, openOld, pairOf, queue, reconnect, scripts, sentBodies, settle, show, site, wait, type Answer,
} from './write_site';

const body = (text: string): unknown => draft(text).body;
const alerts = (log: unknown[][]): unknown[] => log.filter(([what]) => what === 'alert').map(([, text]) => text);

/** 옛 화면이 사람 표시 없이 넣은 초안. */
const nameless = (key: string, text: string, createdAt = NOW): object => ({
  url: '/api/erp/order-draft', method: 'PUT', headers: { 'x-if-match': '처음' }, createdAt,
  body: JSON.stringify({ draft_key: key, text }),
});

describe('차례대로 한 번씩', () => {
  it('다시 이어지면 넣은 차례대로 하나씩 보내고 지운다', async () => {
    const log = await same(scripts, async ({ note }) => {
      for (const name of ['홍길동', '김철수', '이영희']) await queue(draft(name));
      await reconnect();
      note('남은 것', site.device.all(), badges());
      await reconnect();
      await wait(120_000);
    });
    expect(sentBodies(log)).toEqual(['홍길동', '김철수', '이영희'].map(body));
    expect(log).toContainEqual(['toast', '인터넷이 끊긴 동안 적은 내용 3건을 저장했습니다.']);
    expect(log).toContainEqual(['남은 것', [], expect.anything()]);
  });

  it('앞의 답이 오기 전에는 다음 것을 보내지 않는다', async () => {
    await same(scripts, async ({ log }) => {
      let answer = (): void => {};
      site.answers.push({ after: new Promise<void>((resolve) => { answer = resolve; }) });
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      await reconnect();
      expect(sentBodies(log)).toEqual([body('홍길동')]);
      answer();
      await settle();
      expect(sentBodies(log)).toEqual([body('홍길동'), body('김철수')]);
    });
  });

  it('두 번 누르면 나중 것 하나만 남아 한 번 나간다', async () => {
    const log = await same(scripts, async ({ note }) => {
      await Promise.all([queue(draft('홍길동', { body: '먼저' })), queue(draft('홍길동', { body: '나중' }))]);
      note('넣은 것', site.device.all());
      await reconnect();
    });
    expect(sentBodies(log)).toEqual(['나중']);
  });

  it('보내는 사이에 여러 번 다시 이어져도 한 번만 나간다', async () => {
    const log = await same(scripts, async () => {
      let answer = (): void => {};
      site.answers.push({ after: new Promise<void>((resolve) => { answer = resolve; }) });
      await queue(draft('홍길동'));
      await reconnect();
      await reconnect();
      await show(true);
      answer();
      await settle();
      await wait(120_000);
    });
    expect(sentBodies(log)).toEqual([body('홍길동')]);
  });

  it('보내는 사이에 지운 것은 보내지 않는다', async () => {
    const log = await same(scripts, async () => {
      let answer = (): void => {};
      site.answers.push({ after: new Promise<void>((resolve) => { answer = resolve; }) });
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      await reconnect();
      await page.fomsOfflineForget('order-draft:김철수');
      answer();
      await settle();
    });
    expect(sentBodies(log)).toEqual([body('홍길동')]);
  });
});

describe('답을 못 받은 저장', () => {
  it('서버가 받았는지 모르면 남겼다가 앞 본문부터 새 표식으로 다시 보낸다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push('lost');
      await queue(draft('홍길동', { body: '나중', earlier: ['먼저', '나중'] }));
      await reconnect();
      note('남은 것', site.device.all(), badges());
      site.answers.push({ body: { success: true, unchanged: true, updated_at: '새 표식' } });
      await wait(60_000);
      note('끝', site.device.all(), badges());
    });
    expect(sentBodies(log)).toEqual(['먼저', '먼저', '나중']);
    const sent = log.filter(([what]) => what === 'fetch').pop();
    expect(sent?.[3]).toEqual({ 'content-type': 'application/json', 'x-foms-late': '1', 'x-if-match': '새 표식' });
  });

  const STOPS: [string, Answer][] = [
    ['끊김', 'offline'], ['로그인이 풀림', { status: 401 }], ['권한', { status: 403 }], ['늦음', { status: 408 }], ['몰림', { status: 429 }],
    ['서버 고장', { status: 502 }], ['로그인 화면으로 넘어감', { redirected: true }], ['읽을 수 없는 답', { text: '<html>' }],
  ];
  it.each(STOPS)('%s — 남기고 멈추며 뒤의 것도 보내지 않는다', async (_name, answer) => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push(answer);
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      await reconnect();
      note('남은 것', site.device.all(), badges());
    });
    expect(sentBodies(log)).toEqual([body('홍길동')]);
    expect(log).toContainEqual(['changed', { source: 'flush', failed: true }]);
    expect(site.device.all()).toHaveLength(2);
  });

  it('15초 안에 답이 없으면 그만두고 1분 뒤에 다시 보낸다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push('silent');
      await queue(draft('홍길동'));
      await reconnect();
      await wait(14_999);
      note('아직', site.device.all().length);
      await wait(1);
      note('그만둠');
      await wait(59_000);
      await wait(1_000);
      note('끝', site.device.all());
    });
    expect(sentBodies(log)).toHaveLength(2);
    expect(last(log)).toEqual(['끝', []]);
  });

  it('안 보이는 탭은 1분 뒤에 다시 보내지 않고, 다시 보면 보낸다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.online = false;
      await queue(draft('홍길동'));
      await show(false);
      site.online = true;
      await wait(60_000);
      note('안 보임');
      await show(true);
    });
    expect(log.findIndex(([what]) => what === 'fetch')).toBeGreaterThan(log.findIndex(([what]) => what === '안 보임'));
  });

  it('보내는 사이에 가린 탭은 저장했다는 글을 다시 볼 때 띄운다', async () => {
    await same(scripts, async ({ note }) => {
      await queue(draft('홍길동'));
      site.visible = false;
      await reconnect();
      note('가림');
      await show(true);
    });
  });
});

describe('탭 둘', () => {
  const MIXES = [
    ['새것 둘', openNow, openNow], ['옛것과 새것', openOld, openNow], ['새것과 옛것', openNow, openOld],
  ] as const;
  const twoTabs = (first: () => Promise<void>, second: () => Promise<void>) => async (): Promise<void> => {
    await first();
    asNewTab();
    await second();
  };
  it.each(MIXES)('%s 이 함께 이어져도 한 번씩만 나간다', async (_name, first, second) => {
    const log = await same(pairOf(twoTabs(openOld, openOld), twoTabs(first, second)), async () => {
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      await reconnect();
      await wait(120_000);
    });
    expect(sentBodies(log)).toEqual([body('홍길동'), body('김철수')]);
  });

  it.each(MIXES)('%s 가운데 하나가 적고 있는 초안은 다른 탭이 보내지 않는다', async (_name, first, second) => {
    const pair = (one: () => Promise<void>, two: () => Promise<void>) => async (): Promise<void> => {
      await one();
      page.fomsOfflineHold('order-draft:홍길동');
      asNewTab();
      await two();
    };
    const log = await same(pairOf(pair(openOld, openOld), pair(first, second)), async ({ note }) => {
      await settle();
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      await reconnect();
      await page.fomsOfflineSendKey('order-draft:홍길동', 500).catch((error: Error) => note(error.message));
    });
    expect(sentBodies(log)).toEqual([body('김철수')]);
    expect(last(log)).toEqual(['open in another tab']);
  });

  it('한 문서에 두 번 실려도 한 번만 묶인다', async () => {
    const both = async (): Promise<void> => { await openNow(); await openOld(); };
    const other = async (): Promise<void> => { await openOld(); await openNow(); };
    const script = async (): Promise<void> => {
      await queue(draft('홍길동'));
      site.answers.push('offline');
      await reconnect();
      await reconnect();
      await page.fomsOfflineSendKey('order-draft:홍길동', 500);
    };
    const log = await same(pairOf(openOld, both), script);
    expect(sentBodies(log)).toHaveLength(2);
    expect(await same(pairOf(openOld, other), script)).toEqual(log);
  });
});

describe('기기에 넣은 꼴', () => {
  it('옛것이 넣은 것을 새것이 보내고 새것이 넣은 것을 옛것이 보낸다', async () => {
    const handOver = (first: () => Promise<void>, second: () => Promise<void>) => async (): Promise<void> => {
      await first();
      await queue(draft('홍길동', { earlier: ['먼저'], since: 5 }));
      await page.fomsOfflineEnqueueRequest('/api/other', { method: 'POST', body: '몸' });
      asNewTab();
      await second();
    };
    const script = async ({ note }: { note: (...line: unknown[]) => void }): Promise<void> => {
      note('저장소', [...site.device.opened], site.device.all());
      note('읽은 것', await page.fomsOfflineStore.newest('order-draft:홍길동'));
      await reconnect();
      note('끝', site.device.all());
    };
    const log = await same(pairOf(handOver(openOld, openOld), handOver(openOld, openNow)), script);
    expect(await same(pairOf(handOver(openOld, openOld), handOver(openNow, openOld)), script)).toEqual(log);
    expect(log[0]?.[1]).toEqual([JSON.stringify(['foms-offline-v1', 1, 'pending-writes', { keyPath: 'id', autoIncrement: true }])]);
    expect(last(log)).toEqual(['끝', []]);
  });

  it('옛 화면이 사람 표시 없이 쌓은 초안은 초안마다 하나로 묶어 앞 본문부터 보낸다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.device.put(nameless('a', '하나'));
      site.device.put(nameless('b', '다른 초안'));
      site.device.put(nameless('a', '둘'));
      site.device.put(nameless('a', '하루 지남', NOW - DAY));
      site.device.put({ ...nameless('a', '표식 없음'), headers: {} });
      site.device.put({ url: '/api/orders/erp/draft/autosave?x=1', createdAt: NOW, body: '{}' });
      await reconnect();
      note('끝', site.device.all());
    });
    expect(sentBodies(log).map((text) => (JSON.parse(text as string) as { text: string }).text)).toEqual(['다른 초안', '하나', '둘']);
    expect(alerts(log)).toEqual(['예전에 저장하지 못한 내용 2건은 누가 적었는지 알 수 없어 저장하지 않았습니다.']);
  });

  it('묶은 초안이 남의 것이면 묶은 것 모두를 알리고 지운다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push({ status: 409 }, { status: 409 });
      site.device.put(nameless('a', '하나'));
      site.device.put(nameless('a', '둘'));
      await reconnect();
      note('끝', site.device.all());
    });
    expect(alerts(log)).toEqual(['예전에 저장하지 못한 내용 2건은 누가 적었는지 알 수 없어 저장하지 않았습니다.']);
  });
});

describe('보내지 않은 것', () => {
  it('충돌한 것은 남기고, 거절된 것은 지우고, 어느 주문인지 알린다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push({ status: 409 }, { status: 400 }, { body: { success: false } }, { status: 409 });
      for (const entry of [draft('홍길동'), draft('김철수'), draft('이영희'), draft('홍길동', { key: null })]) await queue(entry);
      await reconnect();
      note('남은 것', site.device.all());
      await reconnect();
      site.now += DAY;
      await reconnect();
      note('끝', site.device.all());
    });
    expect(alerts(log)).toEqual([
      '저장하지 못한 내용이 4건 있습니다. 홍길동, 김철수, 이영희 님 주문을 확인해 주세요.',
      '하루가 지난 내용 1건은 저장하지 않았습니다. 홍길동 님 주문을 확인하고, 빠진 내용이 있으면 다시 적어 주세요.',
    ]);
  });

  it('이름을 모르거나 하루가 지난 것도 한 번에 알린다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.device.put({ ...draft('홍길동', { body: '깨진 글' }), subject: '7', createdAt: NOW - DAY });
      site.device.put({ ...draft('김철수', { body: 'null' }), subject: '7', createdAt: NOW, state: 'refused', told: false });
      site.device.put({ ...draft('김철수'), subject: '7', createdAt: NOW, state: 'conflict', told: true });
      site.device.put({ url: '/api/other', createdAt: NOW });
      site.visible = false;
      await reconnect();
      note('안 보임', site.device.all().length);
      await show(true);
      note('끝', site.device.all());
    });
    expect(String(alerts(log)[0]).split('\n')).toHaveLength(3);
  });

  it('다른 사람 것은 보내지 않고 하루가 지나면 말없이 지운다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.device.put({ ...draft('홍길동'), subject: '8', createdAt: NOW });
      site.device.put({ ...draft('김철수'), subject: '8', createdAt: NOW - DAY });
      await reconnect();
      note('남은 것', site.device.all().map(({ id }) => id));
    });
    expect(log).toEqual([['changed', { source: 'flush', failed: false }], ['남은 것', [1]]]);
  });
});

describe('화면을 열 때 하나만 보내기', () => {
  const send = (key: string, ms = 500): Promise<unknown> => page.fomsOfflineSendKey(`order-draft:${key}`, ms) as Promise<unknown>;

  it('그 초안만 보내고, 이 화면이 맡아 다시 보내지 않는다', async () => {
    const log = await same(scripts, async ({ note }) => {
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      note('사본', await send('김철수'));
      await queue(draft('김철수', { body: '고친 것' }));
      await reconnect();
      note('끝', site.device.all(), site.locks?.held);
    });
    expect(sentBodies(log)).toEqual([body('김철수'), body('홍길동')]);
  });

  it('충돌하면 알림 없이 남은 사본을 준다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.answers.push({ status: 409 });
      await queue(draft('홍길동'));
      note('사본', await send('홍길동'));
    });
    expect(alerts(log)).toEqual([]);
    expect(last(log)?.[1]).toMatchObject({ state: 'conflict', told: false });
  });

  it('정한 시간 안에 못 보내면 그만두고 사본을 준다', async () => {
    await same(scripts, async ({ note }) => {
      site.answers.push('silent');
      await queue(draft('홍길동'));
      const copy = send('홍길동');
      await wait(500);
      note('사본', await copy);
      await wait(60_000);
    });
  });

  it('모두 보내는 중이면 끝난 뒤에 보낸다', async () => {
    const log = await same(scripts, async ({ note }) => {
      let answer = (): void => {};
      site.answers.push({ after: new Promise<void>((resolve) => { answer = resolve; }) });
      await queue(draft('홍길동'));
      await queue(draft('김철수'));
      await reconnect();
      const copy = send('김철수');
      await settle();
      answer();
      await settle();
      note('사본', await copy);
    });
    expect(sentBodies(log)).toEqual([body('홍길동'), body('김철수')]);
  });

  it('저장소가 답하지 않으면 실패한다', async () => {
    const log = await same(scripts, async ({ note }) => {
      site.device.silent = true;
      const copy = send('홍길동').catch((error: Error) => note(error.message));
      await wait(500);
      await wait(1000);
      await copy;
    });
    expect(last(log)).toEqual(['no answer in 1000ms']);
  });
});

describe('보내지 못하는 때', () => {
  it('로그인하지 않았거나 끊겼거나 저장소가 고장 나면 보내지 않는다', async () => {
    await same(scripts, async ({ note }) => {
      await queue(draft('홍길동'));
      site.online = false;
      window.dispatchEvent(new Event('online'));
      await settle();
      site.device.broken = true;
      await reconnect();
      site.device.broken = false;
      document.getElementById('foms-sw-config')?.setAttribute('data-foms-subject', '');
      await reconnect();
      note('남은 것', site.device.all().length);
    });
  });

  it('잠금이 없는 브라우저에서도 한 번씩 보낸다', async () => {
    const log = await same(scripts, async () => {
      await queue(draft('홍길동'));
      page.fomsOfflineHold('order-draft:김철수');
      await queue(draft('김철수'));
      await reconnect();
      await reconnect();
    }, () => { site.locks = undefined; });
    expect(sentBodies(log)).toEqual([body('홍길동')]);
  });

  it('sync 를 받지 못했으면 아무것도 묶지 않는다', async () => {
    const { load } = await import('./write_site');
    await same(pairOf(load.oldQueue, load.queue), ({ note }) => {
      note(page.fomsOfflineSendKey, page.__FOMS_OFFLINE_QUEUE_BOUND);
    });
  });

  it.each([true, false])('화면을 다 읽으면 한가할 때 한 번 보낸다 — requestIdleCallback %s', async (hasIdle) => {
    const log = await same(scripts, async ({ note }) => {
      await queue(draft('홍길동'));
      document.dispatchEvent(new Event('DOMContentLoaded'));
      await settle();
      note('기다림');
      await wait(1500);
    }, () => {
      put(window, 'requestIdleCallback', () => (hasIdle ? (work: () => void, options: object) => { expect(options).toEqual({ timeout: 5000 }); setTimeout(work, 100); } : undefined));
    });
    expect(sentBodies(log)).toEqual([body('홍길동')]);
  });
});
