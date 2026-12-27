/** 새 버전이 나갔을 때 열어 둔 화면을 언제 새로 읽고 언제 기다리는지. */
import { afterAll, beforeEach, expect, test, vi } from 'vitest';
import { need } from '../support/screen';
import { clear, MINUTE, page, put, sameLog, SECOND, START, useFakeClock, watchPair, words, type Player, type Script } from './runtime_player';

beforeEach(useFakeClock);
afterAll(clear);

type Answer = () => Promise<Response>;
const release = (name: unknown): Answer => async () => new Response(JSON.stringify({ success: true, data: { release: name } }));

interface Setup {
  mine?: string | null;
  answers?: Answer[];
  html?: string;
  more?: (player: Player) => void;
}

/** 화면을 그린 버전은 `mine`, 서버가 답하는 버전은 `answers` 다. 답이 하나 남으면 계속 그것을 준다. */
function open({ mine = 'R1', answers = [release('R2')], html = '', more }: Setup = {}): Script {
  return (player) => {
    const left = [...answers];
    if (mine !== null) document.head.innerHTML = `<script type="text/plain" data-foms-release="${mine}"></script>`;
    document.body.innerHTML = html;
    put(window, 'fetch', () => baseFetch);
    function baseFetch(this: unknown, url: string, init?: RequestInit): Promise<Response> {
      player.note('물음', url, init, this === window);
      return (left.length > 1 ? left.shift()! : left[0]!)();
    }
    vi.spyOn(performance, 'getEntriesByType').mockReturnValue([]);
    more?.(player);
  };
}

const watch = (): { page: string; observe(value: unknown): void; check(): void; why(): string; sameSwitches(value: unknown): boolean } => page.FOMS_RELEASE_WATCH;
const why = (player: Player): void => player.note('까닭', watch().why());
const reasons = (log: unknown[][]): unknown[] => log.filter((line) => line[1] === '까닭').map((line) => line[2]);
const reloads = (log: unknown[][]): unknown[] => log.filter((line) => line[1] === '새로 읽음').map((line) => Math.round(Number(line[0])));
const hear = (value: unknown): Script => async (player) => { watch().observe(value); await player.pass(1); };

/** 화면에 자리를 차지한 것처럼 만든다. happy-dom 은 투명도를 적지 않으면 빈 값을 주므로 그것도 적는다. */
function place(element: HTMLElement, left = 10, top = 10, width = 300, height = 200): void {
  const rect = { left, top, width, height, right: left + width, bottom: top + height } as DOMRect;
  element.style.opacity ||= '1';
  put(element, 'getBoundingClientRect', () => () => rect);
}

test('다른 버전을 들으면 표식을 남기고 새로 읽는다', async () => {
  const log = await sameLog(watchPair, open(), hear('  R2 '));
  expect(log.map((line) => line.slice(1))).toEqual([
    ['info', '[foms-release-watch] 새 배포 R2 — 지금 화면(R1)을 새로 읽는다'],
    ['새로 읽음', { foms_release_reload: `R2|${START}|1|R1` }],
    ['남은 표식', { foms_release_reload: `R2|${START}|1|R1` }],
  ]);
});

test.each([['같은 버전', 'R1'], ['빈 값', '  '], ['없는 값', null]])('%s 을 들으면 가만히 둔다', async (_name, value) => {
  expect(words(await sameLog(watchPair, open(), hear(value)))).toEqual(['남은 표식']);
});

test.each([['비어 있으면', ''], ['없으면', null]])('화면의 버전이 %s 아무것도 하지 않는다', async (_name, mine) => {
  await sameLog(watchPair, open({ mine }), async (player) => {
    player.note('내놓음', typeof page.FOMS_RELEASE_WATCH, page.__FOMS_RELEASE_WATCH_BOUND);
    await player.pass(10 * MINUTE);
  });
});

test('한 문서에서 한 번만 돌고, 옛 스크립트가 부르는 이름을 그대로 내놓는다', async () => {
  const log = await sameLog(watchPair, open({ more: () => { page.__FOMS_RELEASE_WATCH_BOUND = true; } }), (player) => {
    player.note('내놓음', typeof page.FOMS_RELEASE_WATCH);
  });
  expect(log[0]!.slice(1)).toEqual(['내놓음', 'undefined']);
  const names = await sameLog(watchPair, open(), (player) => { player.note('이름', Object.keys(watch()), watch().page); });
  expect(names[0]!.slice(1)).toEqual(['이름', ['page', 'observe', 'check', 'why', 'sameSwitches'], 'R1']);
});

test('기다리는 동안 원래 버전으로 돌아오면 새로 읽지 않는다', async () => {
  const log = await sameLog(watchPair, open({ html: '<p aria-busy="true"></p>' }), async (player) => {
    await hear('R2')(player);
    await hear('R1')(player);
    document.body.innerHTML = '';
    await player.pass(5 * MINUTE - 10);
  });
  expect(reloads(log)).toEqual([]);
});

test('새로 읽어도 그대로면 5분 뒤 한 번만 더 해 보고 멈춘다', async () => {
  const log = await sameLog(watchPair, open(), async (player) => {
    await hear('R2')(player);
    watch().observe('R2');
    await player.pass(30 * MINUTE);
    watch().observe('R2');
    await player.pass(30 * MINUTE);
  });
  expect(reloads(log)).toEqual([0, 300]);
});

test.each([
  ['방금 떠난 버전', 9 * MINUTE, 0],
  ['떠난 지 10분 된 버전', 10 * MINUTE, 1],
])('%s', async (_name, ago, count) => {
  const more = (): void => window.sessionStorage.setItem('foms_release_reload', `R1|${Date.now() - ago}|1|R0`);
  expect(reloads(await sameLog(watchPair, open({ more }), hear('R0')))).toHaveLength(count);
});

test.each(['R2|1|2', 'R2|가|나|R0', '', 'R2|1|2|R0'])('남은 표식이 %s 일 때', async (text) => {
  await sameLog(watchPair, open({ more: () => window.sessionStorage.setItem('foms_release_reload', text) }), hear('R2'));
});

test('저장소를 못 쓰면 한 번만 알리고 새로 읽지 않는다', async () => {
  const blocked = { getItem: () => { throw new Error('막힘'); }, setItem: () => {} };
  const more = (player: Player): void => { put(window, 'sessionStorage', () => blocked); player.mark = () => ''; };
  const log = await sameLog(watchPair, open({ more }), async (player) => { await hear('R2')(player); await hear('R2')(player); });
  expect(words(log)).toEqual(['warn', '남은 표식']);
  const full = { getItem: () => null, setItem: () => { throw new Error('꽉 참'); } };
  const second = await sameLog(watchPair, open({ more: (player) => { more(player); put(window, 'sessionStorage', () => full); } }), hear('R2'));
  expect(words(second)).toEqual(['warn', '남은 표식']);
});

test('들은 지 1분이 넘었으면 새로 읽기 전에 서버에 한 번 더 묻는다', async () => {
  const html = '<p aria-busy="true"></p>';
  const log = await sameLog(watchPair, open({ html }), async (player) => {
    await hear('R2')(player);
    await player.pass(70 * SECOND);
    document.body.innerHTML = '';
    await player.pass(10 * SECOND);
  });
  expect(words(log)).toEqual(['물음', 'info', '새로 읽음', '남은 표식']);
  expect(log[0]!.slice(2)).toEqual(['/api/foms/release', { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } }, true]);
});

const failures: [string, Answer][] = [
  ['오류로', async () => new Response('', { status: 502 })],
  ['다른 모양으로', async () => new Response(JSON.stringify({ success: true }))],
  ['빈 값으로', async () => new Response('null')],
  ['글로', async () => new Response('<html>')],
  ['끊겨서', () => Promise.reject(new Error('Failed to fetch'))],
  ['까닭 없이', () => Promise.reject('끊김')],
];
test.each(failures)('서버가 %s 답하면 화면을 그대로 두고 1분 뒤에 다시 본다', async (_name, answer) => {
  const log = await sameLog(watchPair, open({ html: '<p aria-busy="true"></p>', answers: [answer, answer, release('R2')] }), async (player) => {
    watch().check();
    await player.pass(1);
    await hear('R2')(player);
    await player.pass(61 * SECOND);
    document.body.innerHTML = '';
    await player.pass(3 * MINUTE);
  });
  expect(words(log)).toEqual(['물음', 'info', '물음', 'info', '물음', 'info', '새로 읽음', '남은 표식']);
});

test('화면이 다시 보이거나 되살아나거나 인터넷이 이어지면 묻고, 답을 기다리는 동안은 또 묻지 않는다', async () => {
  const log = await sameLog(watchPair, open({ answers: [release('R1')] }), async (player) => {
    const act = async (word: string, run: () => void): Promise<void> => { player.note(word); run(); run(); await player.pass(1); };
    player.visible = 'hidden';
    await act('가려짐', () => player.fire(document, 'visibilitychange'));
    player.visible = 'visible';
    await act('보임', () => player.fire(document, 'visibilitychange'));
    await act('처음 열림', () => player.fire(window, 'pageshow', { persisted: false }));
    await act('되살아남', () => player.fire(window, 'pageshow', { persisted: true }));
    await act('이어짐', () => player.fire(window, 'online'));
    player.online = false;
    await act('끊김', () => player.fire(window, 'online'));
  });
  expect(words(log)).toEqual(['가려짐', '보임', '물음', '처음 열림', '되살아남', '물음', '이어짐', '물음', '끊김', '남은 표식']);
});

test('5분 동안 듣지 못하면 묻고, 가려진 동안에는 묻지 않는다', async () => {
  const log = await sameLog(watchPair, open({ answers: [release('R1')] }), async (player) => {
    await player.pass(4 * MINUTE);
    watch().observe('R1');
    await player.pass(16 * MINUTE);
    player.visible = 'hidden';
    await player.pass(20 * MINUTE);
  });
  expect(log.filter((line) => line[1] === '물음').map((line) => line[0])).toEqual([540, 840, 1140]);
});

test('가려진 동안 들은 것은 다시 보일 때 처리한다', async () => {
  const log = await sameLog(watchPair, open(), async (player) => {
    player.visible = 'hidden';
    await hear('R2')(player);
    await player.pass(MINUTE);
    player.visible = 'visible';
    player.fire(document, 'visibilitychange');
    await player.pass(1);
  });
  expect(words(log)).toEqual(['물음', 'info', '새로 읽음', '남은 표식']);
});

test('가려진 동안에는 되풀이해 보지 않고, 다시 보인다는 알림을 받아야 움직인다', async () => {
  const log = await sameLog(watchPair, open(), async (player) => {
    player.visible = 'hidden';
    await hear('R2')(player);
    player.visible = 'visible';
    await player.pass(30 * SECOND);
  });
  expect(words(log)).toEqual(['남은 표식']);
});

test.each([
  ['뒤로 가서 연 화면', { type: 'back_forward', transferSize: 9, decodedBodySize: 9 }, 1],
  ['캐시에서 꺼낸 화면', { type: 'navigate', transferSize: 0, decodedBodySize: 9 }, 1],
  ['크기를 모르는 화면', { type: 'navigate', transferSize: 0, decodedBodySize: 0 }, 0],
  ['서버에서 받은 화면', { type: 'reload', transferSize: 9, decodedBodySize: 9 }, 0],
])('%s', async (_name, visit, asked) => {
  const more = (): void => { vi.spyOn(performance, 'getEntriesByType').mockReturnValue([visit] as unknown as PerformanceEntryList); };
  const log = await sameLog(watchPair, open({ more }), (player) => player.pass(1));
  expect(words(log).filter((word) => word === '물음')).toHaveLength(asked);
});

test('까닭은 정해진 차례로 하나만 알린다', async () => {
  const log = await sameLog(watchPair, open({ html: '<input id="a"><p aria-busy="true"></p>', answers: [() => new Promise(() => {})] }), async (player) => {
    const field = document.querySelector('input')!;
    document.body.className = 'modal-open';
    void window.fetch('/save', { method: 'POST' });
    player.fire(field, 'input');
    field.value = '고침';
    field.focus();
    player.fire(document, 'keydown');
    player.fire(window, 'beforeprint');
    player.online = false;
    player.visible = 'hidden';
    const steps = [() => {}, () => { player.visible = 'visible'; }, () => { player.online = true; }, () => player.fire(window, 'afterprint')];
    for (const step of steps) { step(); why(player); }
    await player.pass(30 * SECOND);
    why(player);
  });
  expect(reasons(log)).toEqual(['hidden', 'offline', 'printing', 'active', 'saving']);
  const rest = await sameLog(watchPair, open({ html: '<input id="a"><p aria-busy="true"></p>' }), (player) => {
    const field = document.querySelector('input')!;
    document.body.className = 'modal-open';
    field.focus();
    field.value = '고침';
    player.fire(field, 'input');
    const steps = [() => {}, () => field.blur(), () => { field.value = ''; }, () => document.querySelector('p')!.remove(), () => { document.body.className = ''; }];
    for (const step of steps) { step(); why(player); }
  });
  expect(reasons(rest)).toEqual(['typing', 'unsaved', 'busy', 'overlay', '']);
});

test.each(['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll'])('%s 뒤 30초는 손대는 중으로 본다', async (type) => {
  const log = await sameLog(watchPair, open(), async (player) => {
    document.body.addEventListener(type, (event) => event.stopPropagation(), { once: true });
    player.fire(document.body, type);
    await player.pass(30 * SECOND - 1);
    why(player);
    await player.pass(1);
    why(player);
  });
  expect(reasons(log)).toEqual(['active', '']);
});

test.each([
  ['창 class', '<div class="modal show"></div>', 'overlay'],
  ['막지 않는 창', '<div role="dialog" aria-modal="false"></div>', ''],
  ['밀려 나온 칸', '<div role="dialog" aria-modal="false" class="foms-tablet-sheet is-open"></div>', 'overlay'],
  ['붙어 있는 칸', '<div role="dialog" aria-modal="false" class="foms-tablet-sheet is-open foms-tablet-sheet--docked"></div>', ''],
  ['alertdialog', '<div role="alertdialog"></div>', 'overlay'],
  ['dialog', '<dialog open></dialog>', 'overlay'],
  ['offcanvas', '<div class="offcanvas show"></div>', 'overlay'],
  ['숨긴 창', '<div role="dialog" hidden></div>', ''],
  ['숨긴 칸 속의 창', '<div aria-hidden="true"><div role="dialog"></div></div>', ''],
  ['못 쓰게 한 칸 속의 창', '<div inert><div role="dialog"></div></div>', ''],
  ['그리지 않은 창', '<div role="dialog" style="display: none"></div>', ''],
  ['안 보이는 창', '<div role="dialog" style="visibility: hidden"></div>', ''],
  ['비치는 창', '<div role="dialog" style="opacity: 0"></div>', ''],
])('열린 창 — %s', async (_name, html, expected) => {
  const log = await sameLog(watchPair, open({ html }), (player) => {
    document.body.querySelectorAll<HTMLElement>('*').forEach((element) => place(element));
    why(player);
  });
  expect(reasons(log)).toEqual([expected]);
});

test('화면 밖으로 밀어 둔 창은 닫힌 것으로 본다', async () => {
  const { innerWidth, innerHeight } = window;
  const spots = [[-300, 0], [0, -200], [innerWidth, 0], [0, innerHeight], [-299, -199], [innerWidth - 1, innerHeight - 1]] as const;
  const log = await sameLog(watchPair, open({ html: '<div role="dialog"></div>' }), (player) => {
    for (const [left, top] of spots) { place(need(document, '[role]'), left, top); why(player); }
    place(need(document, '[role]'), 0, 0, 0.5, 9);
    why(player);
    place(need(document, '[role]'), 0, 0, 9, 0.5);
    why(player);
  });
  expect(reasons(log)).toEqual(['', '', '', '', 'overlay', 'overlay', '', '']);
});

test('창이 열렸다는 class 는 html 과 body 에서 본다', async () => {
  const names = ['a foms-sheet-open', 'foms-mdel-lock', 'modal-open', 'open', 'foms-opened', 'lock', 'is-nav-loading'];
  const log = await sameLog(watchPair, open(), (player) => {
    for (const name of names) {
      for (const element of [document.documentElement, document.body]) {
        element.className = name;
        why(player);
        element.className = '';
      }
    }
  });
  expect(reasons(log)).toEqual(['overlay', 'overlay', 'overlay', 'overlay', 'overlay', 'overlay', '', '', '', '', '', '', '', 'busy']);
});

const NEW = 'R1.areas-0a1b2c3d';
test.each([
  ['R1', 'R1', true], ['R1', 'R2', true], ['R1', NEW, false], [NEW, 'R1', false], [NEW, 'R2.areas-0a1b2c3d', true],
  [NEW, 'R1.areas-99887766', false], [NEW, '', true], [NEW, null, true], [NEW, undefined, true], ['R1', 'R1.areas-', true],
  ['R1', 'R1.areas-0a1b2c3d.x', true],
])('%s 로 그린 문서에 %s 조각을 끼워도 되는지: %s', async (mine, given, expected) => {
  const log = await sameLog(watchPair, open({ mine }), (player) => { player.note('같음', watch().sameSwitches(given)); });
  expect(log[0]!.slice(1)).toEqual(['같음', expected]);
});
