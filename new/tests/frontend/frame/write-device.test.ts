/** 기기에 넣고 지우는 도구와 서비스 워커 등록을 옛것과 견준다. */
import { describe, expect, it } from 'vitest';
import { page, put, same, type Note } from './head_old_and_new';
import { asNewTab, draft, load, NOW, openOld, pairOf, queue, scripts, settle, site, wait } from './write_site';

const store = (): Record<string, any> => page.fomsOfflineStore as Record<string, any>;
const sync = pairOf(load.oldSync, load.sync);
const KEY = 'order-draft:홍길동';

describe('기기에 넣고 지우기', () => {
  it('같은 key 의 옛것은 갈아 끼우고, since 앞의 것과 남의 것은 남긴다', async () => {
    const log = await same(sync, async ({ note }) => {
      site.device.put({ ...draft('홍길동'), subject: '8', createdAt: NOW });
      await queue(draft('홍길동', { createdAt: NOW - 10, body: '앞' }));
      await queue(draft('홍길동', { body: '둘' }));
      note(await queue(draft('홍길동', { body: '셋', since: NOW })));
      await queue(draft('김철수'));
      note(site.device.all());
      site.now += 5;
      note(await page.fomsOfflineEnqueueRequest('/api/other', { key: KEY, since: NOW + 1, earlier: ['앞'] }));
      note(await page.fomsOfflineEnqueueRequest('/api/other'));
      note(site.device.all());
    });
    expect((log[1]?.[0] as { id: number }[]).map(({ id }) => id)).toEqual([1, 4, 5]);
  });

  const FORGETS: [string, unknown[], number[]][] = [
    ['모두', [KEY], [1, 5]], ['그 번호까지', [KEY, 3], [1, 4, 5]], ['그 시각부터', [KEY, undefined, NOW + 1], [1, 2, 5]], ['없는 key', ['없음'], [1, 2, 3, 4, 5]],
  ];
  it.each(FORGETS)('지우기 — %s', async (_name, given, left) => {
    await same(sync, async ({ note }) => {
      site.device.put({ ...draft('홍길동'), subject: '8', createdAt: NOW });
      for (const createdAt of [NOW, undefined, NOW + 9]) site.device.put({ ...draft('홍길동'), subject: '7', createdAt });
      site.device.put({ ...draft('김철수'), subject: '7', createdAt: NOW });
      note(await page.fomsOfflineForget(...given));
      note(site.device.all());
      expect(site.device.all().map(({ id }) => id)).toEqual(left);
    });
  });

  it('지우지 못하면 적어 두고 넘어간다', async () => {
    const log = await same(sync, async ({ note }) => {
      site.device.broken = true;
      note(await page.fomsOfflineForget(KEY));
    });
    expect(log).toEqual([['warn', '[foms-sync] forget failed', 'Error'], [undefined]]);
  });

  it('꺼져 있으면 넣지 않는다', async () => {
    const log = await same(sync, async ({ note }) => {
      document.querySelector('[data-offline-sw]')?.removeAttribute('data-offline-sw');
      note(page.fomsOfflineEnabled());
      await page.fomsOfflineEnqueueRequest('/api/other', {}).catch((error: Error) => note(error.message));
      page.FOMS_OFFLINE_SW_ENABLED = true;
      note(page.fomsOfflineEnabled(), site.device.all());
    });
    expect(log).toEqual([[false], ['offline queue disabled'], [true, []]]);
  });

  it('아직 있는 것에만 표시하고, 내 것 가운데 가장 나중 것을 준다', async () => {
    await same(sync, async ({ note }) => {
      await queue(draft('홍길동', { since: NOW + 1, body: '앞' }));
      await queue(draft('홍길동', { since: NOW + 1, body: '뒤' }));
      note(await store().mark(1, { state: 'conflict' }), await store().mark(9, { told: true }), await store().remove(9));
      note(await store().newest(KEY), await store().newest('없음'), await store().all());
      note(await store().run('readonly', (rows: { get: (id: number) => unknown }) => rows.get(2)), store().subject());
    });
  });

  it('열어 둔 저장소를 쓰고, 끊기면 새로 연다', async () => {
    const log = await same(sync, async ({ note }) => {
      await store().keepOpen();
      await queue(draft('홍길동'));
      await store().all();
      note(site.device.openCount);
      await store().keepOpen();
      await store().all();
      note(site.device.openCount);
      site.device.closeAll();
      await store().all();
      await store().all();
      note(site.device.openCount);
      site.device.broken = true;
      note(await store().keepOpen());
    });
    expect(log).toEqual([[1], [2], [4], [undefined]]);
  });

  it.each(['onversionchange', 'onclose'])('저장소가 %s 를 알리면 놓아준다', async (signal) => {
    const log = await same(sync, async ({ note }) => {
      await store().keepOpen();
      site.device.tell(signal);
      await store().all();
      note(site.device.openCount);
    });
    expect(log).toEqual([[2]]);
  });

  it('답하지 않는 저장소는 1초 뒤에 실패로 친다', async () => {
    const log = await same(sync, async ({ note }) => {
      site.device.silent = true;
      const done = store().all().catch((error: Error) => note(error.message));
      await wait(999);
      note('아직');
      await wait(1);
      await done;
    });
    expect(log).toEqual([['아직'], ['no answer in 1000ms']]);
  });

  it('맡은 key 는 다른 탭에서도 맡은 것으로 보인다', async () => {
    const log = await same(sync, async ({ note }) => {
      page.fomsOfflineHold(KEY);
      page.fomsOfflineHold(KEY);
      await settle();
      note(site.locks?.held, await store().isHeld(KEY), await store().isHeld('없음'), await store().isHeld(null));
      asNewTab();
      load.oldSync();
      note(await store().isHeld(KEY));
    });
    expect(log[0]?.[0]).toEqual([{ name: `foms-offline-hold:${KEY}`, mode: 'shared' }]);
    expect(log[1]).toEqual([true]);
  });

  it('옛 sync 뒤에 실려도 먼저 만든 도구 묶음을 그대로 쓴다', async () => {
    const twice = (second: () => unknown) => async (): Promise<void> => {
      load.oldSync();
      const before = page.fomsOfflineStore as Record<string, unknown>;
      before.onAdded = '보내는 쪽이 채운 것';
      await second();
      expect(page.fomsOfflineStore).toBe(before);
    };
    await same(pairOf(twice(load.oldSync), twice(load.sync)), ({ note }) => { note(Object.keys(store()).sort(), store().onAdded); });
  });

  it('마법사가 옛 sync 를 한 번 더 실어도 맡은 것이 이어진다', async () => {
    const again = async (): Promise<void> => {
      const before = page.fomsOfflineStore as unknown;
      page.fomsOfflineHold(KEY);
      load.oldSync();
      expect(page.fomsOfflineStore).toBe(before);
    };
    const log = await same(pairOf(async () => { openOld(); await again(); }, async () => { await scripts.now(); await again(); }), async ({ note }) => {
      await settle();
      note(await store().isHeld(KEY));
      page.fomsOfflineHold('order-draft:김철수');
      note(await store().isHeld('order-draft:김철수'));
    });
    expect(log).toEqual([[true], [true]]);
  });
});

/** 서비스 워커를 흉내 낸다. */
class FakeWorkers extends EventTarget {
  controller: { postMessage: (message: unknown) => void } | null;
  constructor(private readonly note: Note, public trouble: '' | 'register' | 'update' | 'blocked') {
    super();
    this.controller = { postMessage: (message) => note('message', message) };
  }
  async register(url: string, options: object): Promise<unknown> {
    this.note('register', url, options);
    if (this.trouble === 'register') throw new Error('막힘');
    if (this.trouble === 'blocked') return undefined;
    return { update: async () => { this.note('update'); if (this.trouble === 'update') throw new Error('못 봄'); } };
  }
}

describe('서비스 워커', () => {
  const withWorkers = (trouble: FakeWorkers['trouble'] = '') => {
    let workers: FakeWorkers;
    const base = pairOf(load.oldSync, load.sync);
    return {
      get workers() { return workers; },
      pair: { ...base, prepare: (note: Note) => {
        base.prepare(note);
        workers = new FakeWorkers(note, trouble);
        put(navigator, 'serviceWorker', () => workers);
      } },
    };
  };
  const loaded = async (): Promise<void> => {
    document.dispatchEvent(new Event('DOMContentLoaded'));
    await settle();
  };

  it('한 번만 등록하고, 등록하면 새 파일이 있는지 본다', async () => {
    const log = await same(withWorkers().pair, async ({ note, again }) => {
      const [first, second] = [page.fomsRegisterServiceWorker(), page.fomsRegisterServiceWorker()];
      note(first === second, first === page.__fomsSwRegistrationPromise);
      await first;
      await again();
      await page.fomsRegisterServiceWorker();
    });
    expect(log).toEqual([['register', '/static/sw.js', { scope: '/' }], [true, true], ['update']]);
  });

  it('등록하지 못하면 null 이고 다음에 다시 해 본다', async () => {
    const site_ = withWorkers('register');
    const log = await same(site_.pair, async ({ note }) => {
      note(await page.fomsRegisterServiceWorker(), page.__fomsSwRegistrationPromise);
      site_.workers.trouble = 'update';
      note(typeof await page.fomsRegisterServiceWorker());
    });
    expect(log.map(([what]) => what)).toEqual(['register', 'warn', null, 'register', 'update', 'object']);
  });

  it('서비스 워커를 막은 브라우저가 빈 값을 줘도 경고하지 않는다', async () => {
    const log = await same(withWorkers('blocked').pair, async ({ note }) => {
      note(Boolean(await page.fomsRegisterServiceWorker()));
    });
    expect(log.map(([what]) => what)).toEqual(['register', false]);
  });

  it('모바일 셸이고 켜져 있을 때만 저절로 등록한다', async () => {
    for (const shell of ['data-erp-mobile-shell data-offline-sw="true"', 'data-erp-mobile-shell data-offline-sw="false"', 'data-offline-sw="true"']) {
      const log = await same(withWorkers().pair, loaded, () => { document.body.insertAdjacentHTML('beforeend', `<div ${shell}></div>`); });
      expect(log.filter(([what]) => what === 'register')).toHaveLength(shell === 'data-erp-mobile-shell data-offline-sw="true"' ? 1 : 0);
    }
  });

  it('지금 로그인한 사람을 서비스 워커에 알린다', async () => {
    const site_ = withWorkers();
    const log = await same(site_.pair, async () => {
      await loaded();
      const config = document.getElementById('foms-sw-config') as HTMLElement;
      config.removeAttribute('data-foms-subject');
      site_.workers.dispatchEvent(new Event('controllerchange'));
      site_.workers.controller = null;
      site_.workers.dispatchEvent(new Event('controllerchange'));
      config.remove();
      await loaded();
    });
    expect(log).toEqual([['message', { type: 'foms-subject', subject: '7' }], ['message', { type: 'foms-subject', subject: '' }]]);
  });

  it('서비스 워커가 없는 브라우저에서는 null 이다', async () => {
    const log = await same(sync, async ({ note }) => { note(await page.fomsRegisterServiceWorker()); await loaded(); });
    expect(log).toEqual([[null]]);
  });
});
