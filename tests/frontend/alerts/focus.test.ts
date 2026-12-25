import { expect, onTestFinished, test, vi } from 'vitest';
import focusText from '../../../static/js/foms/mobile-notification-focus.js?raw';

const SHEET = '<div id="erp-mobile-notification-sheet"></div>';
const START = new Date('2026-12-16T14:00:00+09:00');
const page = window as unknown as Record<string, any>;

const row = (id: number): string => `<div data-foms-notif-row data-foms-notif-id="${id}"></div>`;

type Script = (player: Player) => void;

/** 문서 하나. 가짜 시계를 돌리며, 무엇이 몇 밀리초에 일어났는지 적는다. */
class Player {
  readonly log: string[] = [];
  private seen = '';

  /** 화면이 바뀌었을 때만 그 시각과 함께 적는다. */
  look(): void {
    const marked = [...document.querySelectorAll('.is-focus-target')].map((node) => node.getAttribute('data-foms-notif-id'));
    const now = `주소 ${location.pathname}${location.search}${location.hash} · 짚은 줄 ${marked.join(',')}`;
    if (now !== this.seen) this.note(now);
    this.seen = now;
  }

  note(word: string): void {
    this.log.push(`${Date.now() - START.getTime()} ${word}`);
  }

  wait(ms: number): void {
    for (let i = 0; i < ms; i += 1) {
      vi.advanceTimersByTime(1);
      this.look();
    }
  }

  signal(name: string): void {
    document.dispatchEvent(new CustomEvent(name));
    this.look();
  }

  /** 알림 창이 목록을 그리고 다 그렸다고 알린다. */
  draw(...ids: number[]): void {
    document.getElementById('erp-mobile-notification-sheet')!.innerHTML = ids.map(row).join('');
    this.signal('foms:notif-list-rendered');
  }

  /** 셸이 화면을 갈아 끼우며 주소를 바꾼다. */
  swap(url: string): void {
    history.replaceState({ shell: 1 }, '', url);
    this.signal('foms:main-content-swapped');
  }

  bring(...names: ('sheet' | 'bootstrap' | 'center')[]): void {
    if (names.includes('sheet')) document.body.innerHTML = SHEET;
    if (names.includes('bootstrap')) page.bootstrap = { Offcanvas: {} };
    if (names.includes('center')) page.FOMSNotificationCenter = { open: () => this.note('창 열기') };
  }
}

const loadOld = async (): Promise<void> => { new Function(focusText.replace(/\r\n/g, '\n'))(); };

async function loadNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/alerts/focus_main');
}

let undo: (() => void)[] = [];

function clear(): void {
  undo.forEach((act) => act());
  undo = [];
  vi.useRealTimers();
  ['__FOMS_NOTIF_FOCUS_BOUND', 'FOMSNotificationCenter', 'bootstrap'].forEach((name) => { delete page[name]; });
  document.body.innerHTML = '';
}

function trackListeners(): void {
  const original = document.addEventListener;
  document.addEventListener = ((type: string, listener: EventListener) => {
    original.call(document, type, listener);
    undo.push(() => document.removeEventListener(type, listener));
  }) as typeof document.addEventListener;
  undo.push(() => { document.addEventListener = original; });
}

async function play(url: string, load: () => Promise<void>, script: Script, before: Script): Promise<Player> {
  clear();
  trackListeners();
  page.happyDOM.setURL(`https://foms.test${url}`);
  history.replaceState({ kept: 1 }, '', url);
  const player = new Player();
  vi.useFakeTimers({ now: START });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element, options) {
    player.note(`스크롤 ${this.getAttribute('data-foms-notif-id')} ${JSON.stringify(options)}`);
  });
  before(player);
  await load();
  player.look();
  script(player);
  player.note(`남은 시계 ${vi.getTimerCount()} · 주소 상태 ${JSON.stringify(history.state)}`);
  return player;
}

const ready: Script = (player) => player.bring('sheet', 'bootstrap', 'center');

/** 옛것과 새것에 같은 일을 시켜, 일어난 일과 시각이 모두 같은지 본다. */
async function same(url: string, script: Script, before = ready): Promise<string[]> {
  onTestFinished(() => { clear(); vi.restoreAllMocks(); });
  const old = await play(url, loadOld, script, before);
  const now = await play(url, loadNew, script, before);
  expect(now.log).toEqual(old.log);
  return now.log;
}

const timesOf = (log: string[], word: string): number[] => log.filter((line) => line.includes(word)).map((line) => parseInt(line, 10));

test('창을 열고 줄을 짚은 뒤 주소에서 알림 번호만 지운다', async () => {
  const log = await same('/erp/dashboard?mine=1&open_notif=77#top', (player) => {
    player.wait(300);
    player.draw(76, 77);
    player.wait(5000);
  });
  expect(timesOf(log, '창 열기')).toEqual([0]);
  expect(timesOf(log, '스크롤 77 {"block":"center","behavior":"smooth"}')).toEqual([300, 700]);
  expect(log).toContain('300 주소 /erp/dashboard?mine=1#top · 짚은 줄 77');
  expect(log[log.length - 1]).toBe('5300 남은 시계 0 · 주소 상태 {"kept":1}');
});

test.each([[3999, 2], [4000, 1]])('짚고 %i 밀리초 뒤에 다시 그리면 모두 %i번 짚는다', async (ms, marks) => {
  const log = await same('/erp/dashboard?open_notif=77', (player) => {
    player.draw(77);
    player.wait(ms);
    player.draw(77);
    player.wait(5000);
  });
  expect(timesOf(log, '스크롤')).toHaveLength(marks * 2);
});

test.each([[7999, true], [8000, false]])('줄이 없던 목록에 %i 밀리초 뒤에 나타나면 짚는지: %s', async (ms, isMarked) => {
  const log = await same('/erp/dashboard?open_notif=77', (player) => {
    player.draw(1);
    player.wait(ms);
    player.draw(77);
    player.wait(5000);
  });
  expect(log).toContain('0 주소 /erp/dashboard · 짚은 줄 ');
  expect(timesOf(log, '스크롤').length > 0).toBe(isMarked);
});

test('목록을 끝내 못 받아도 8초 뒤에는 주소를 정리한다', async () => {
  const log = await same('/erp/dashboard?open_notif=77', (player) => player.wait(9000));
  expect(timesOf(log, '주소 /erp/dashboard ·')).toEqual([8000]);
});

test.each([
  ['창', ['bootstrap', 'center'], 'sheet'],
  ['부트스트랩', ['sheet', 'center'], 'bootstrap'],
  ['알림 창 스크립트', ['sheet', 'bootstrap'], 'center'],
] as const)('%s 이(가) 늦으면 기다렸다가 연다', async (_, first, late) => {
  const log = await same('/erp/dashboard?open_notif=77', (player) => {
    player.wait(500);
    player.bring(late);
    player.wait(9000);
  }, (player) => player.bring(...first));
  expect(timesOf(log, '창 열기')).toEqual([600]);
  expect(timesOf(log, '주소 /erp/dashboard ·')).toEqual([8600]);
});

test.each<[string, Script]>([
  ['아무것도 없음', () => undefined],
  ['열 줄 모르는 창', (player) => { player.bring('sheet', 'bootstrap'); page.FOMSNotificationCenter = { open: 1 }; }],
  ['다른 부트스트랩', (player) => { player.bring('sheet', 'center'); page.bootstrap = {}; }],
])('5초를 기다려도 열 수 없으면 주소만 정리하고 그만둔다: %s', async (_, before) => {
  const log = await same('/erp/dashboard?open_notif=77', (player) => {
    player.wait(5500);
    player.bring('sheet', 'bootstrap', 'center');
    player.wait(3000);
  }, before);
  expect(timesOf(log, '주소 /erp/dashboard ·')).toEqual([5000]);
  expect(timesOf(log, '창 열기')).toEqual([]);
});

test.each(['', '?mine=1', '?open_notif=', '?open_notif=0', '?open_notif=-5', '?open_notif=12abc', '?open_notif=1e3',
  '?open_notif=012', '?open_notif=12345678901', '?open_notif=%2277'])('알림 번호가 아니면 아무것도 하지 않는다: %s', async (search) => {
  const log = await same(`/erp/dashboard${search}`, (player) => {
    player.draw(77);
    player.wait(9000);
  });
  expect(log).toHaveLength(2);
});

test('셸이 화면을 갈아 끼워도 하고, 하던 중이면 새로 시작하지 않는다', async () => {
  const log = await same('/erp/dashboard', (player) => {
    player.swap('/erp/orders?open_notif=5');
    player.wait(100);
    player.swap('/erp/orders?open_notif=6');
    player.draw(5, 6);
    player.wait(4100);
    player.swap('/erp/orders?open_notif=6');
    player.draw(5, 6);
    player.wait(5000);
  });
  expect(timesOf(log, '창 열기')).toEqual([0, 4200]);
  expect(timesOf(log, '스크롤 5')).toEqual([100, 500]);
  expect(timesOf(log, '스크롤 6')).toEqual([4200, 4600]);
});

test('주소를 고치지 못해도 줄은 짚는다', async () => {
  const log = await same('/erp/dashboard?open_notif=77', (player) => {
    vi.spyOn(history, 'replaceState').mockImplementation(() => { throw new Error('막힘'); });
    player.draw(77);
    player.wait(5000);
    vi.mocked(history.replaceState).mockRestore();
  });
  expect(log).toContain('0 주소 /erp/dashboard?open_notif=77 · 짚은 줄 77');
});

test.each([['옛것 뒤에 새것', loadOld, loadNew], ['새것 뒤에 옛것', loadNew, loadOld]])('둘 다 실려도 한 번만 한다: %s', async (_, first, second) => {
  onTestFinished(() => { clear(); vi.restoreAllMocks(); });
  const { log } = await play('/erp/dashboard?open_notif=77', async () => { await first(); await second(); }, (player) => {
    player.draw(77);
    player.wait(5000);
  }, ready);
  expect(timesOf(log, '창 열기')).toEqual([0]);
  expect(timesOf(log, '스크롤')).toEqual([0, 400]);
});
