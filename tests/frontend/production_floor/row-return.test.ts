import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { click, play, same, type Scene, type Seen, type Step, wait } from './home-screen';
import { layOut, send } from './touch-scene';

const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/common/row-return')).startRowReturn(); };
const KEY = 'foms-prod-row-return';
const HOME = '/erp/production/home?day=2026-12-24';
/** 링크와 같은 사이트의 주소라야 시트를 여는 것으로 본다. */
const SITE = window.location.origin;
const SHEET = '/erp/production/sheet/901';

/** 같은 주문이 두 줄에 있고, 재시공 카드의 링크는 제 상자가 없다. 접힌 묶음도 하나 있다. */
const ROWS = `<a class="fph-dr" data-name="첫 줄" href="${SHEET}" data-box="0,100,800,187"><button data-name="바뀐 것" data-box="300,157,350,178"><i data-name="바뀐 수" data-box="310,160,330,170"></i></button></a>
  <a class="fph-dr" data-name="둘째 줄" href="${SHEET}/" data-box="0,190,800,277"></a>
  <a class="fph-dr" data-name="셋째 줄" href="${SHEET}" data-box="0,280,800,367"></a>
  <div class="fph-wi" data-name="카드" data-box="0,400,800,500"><a class="fph-rv__go" data-name="카드 링크" href="/erp/production/sheet/902"></a><button data-name="끝냄" data-box="600,440,700,480"></button></div>
  <div class="fph-wi" data-name="링크 없는 카드" data-box="0,510,800,600"><button data-name="도면" data-box="600,540,700,580"></button></div>
  <div data-foms-home-grp class="is-closed"><button data-foms-home-tog></button><a href="/erp/production/sheet/903" data-name="묶음 안" data-box="0,700,800,780"></a></div>
  <a data-name="새 창" target="_blank" href="${SHEET}"></a><a data-name="다른 곳" href="https://other.test/erp/production/sheet/901"></a>
  <a data-name="시트 아님" href="/erp/production/sheet/901/print"></a><a data-name="묶음 밖" href="/erp/production/sheet/904"></a>`;
const named = (name: string): string => `[data-name="${name}"]`;

let notes: Log = [];
const setUp = (visit?: string) => (log: Log): void => {
  notes = log;
  layOut(visit);
  // happy-dom 은 링크 안의 단추를 누르면 정말 주소를 옮긴다. 다음 화면의 링크가 달라지지 않게 되돌린다.
  (window as unknown as { happyDOM: { setURL: (url: string) => void } }).happyDOM.setURL(`${SITE}/`);
  need(document, '[data-foms-prod-home], [data-foms-prod-sheet-page]').insertAdjacentHTML('beforeend', ROWS);
  need(document, '[data-foms-home-tog]').addEventListener('click', () => { log.push(['폈다']); });
  vi.stubGlobal('scrollBy', (how: unknown) => { log.push(['굴림', how]); });
};
/** 적어 둔 줄과 여는 중으로 보이는 줄. */
const look: Step = () => {
  notes.push(['적은 것', JSON.parse(sessionStorage.getItem(KEY) ?? 'null')], ['여는 줄', Array.from(document.querySelectorAll('.is-opening'), (row) => row.getAttribute('data-name'))]);
};
const looked = (seen: Seen, kind: string): unknown[] => seen.log.filter(([name]) => name === kind).map(([, value]) => value);

const home = (steps: Step[], extra: Partial<Scene> = {}): Scene => (
  { page: 'date-lead', url: SITE + HOME, scripts: ['row-return'], swap: { 'row-return': start }, before: setUp(), steps: [...steps, look], ...extra });
const press = (steps: Step[], extra?: Partial<Scene>): Promise<Seen> => same(home(steps, extra));
const touch = (x: number, y: number, fingers = 1): Step => () => {
  send(document.body, 'touchstart', { touches: Array.from({ length: fingers }, () => ({ clientX: x, clientY: y })) }, notes);
};
const revive = (persisted: boolean): Step => () => { send(window, 'pageshow', { persisted }, notes); };
const clickWith = (name: string, how: MouseEventInit): Step => () => {
  need(document, named(name)).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...how }));
};

describe('줄을 누를 때', () => {
  it('바로 여는 중으로 보이고 몇째 줄인지와 높이를 적는다', async () => {
    const seen = await press([click(named('첫 줄')), click(named('셋째 줄'))]);
    expect(looked(seen, '여는 줄')).toEqual([['셋째 줄']]);
    expect(looked(seen, '적은 것')).toEqual([{ sheet: SHEET, nth: 1, top: 280, home: HOME, at: Date.parse('2026-12-16T14:00:00+09:00') }]);
  });

  it('여는 중에 또 누르면 막고, 5초가 지나면 다시 누를 수 있다', async () => {
    const seen = await press([click(named('첫 줄')), click(named('첫 줄')), wait(5000), look, click(named('첫 줄'))]);
    expect(looked(seen, 'reached')).toHaveLength(3);
    expect(seen.log.filter(([kind]) => kind === 'reached').map(([, , stopped]) => stopped)).toEqual([false, true, false]);
    expect(looked(seen, '여는 줄')).toEqual([[], ['첫 줄']]);
  });

  it('새 창으로 열거나 작업 시트가 아니거나 이미 막은 누르기는 그대로 둔다', async () => {
    const stop: Step = () => { need(document, named('첫 줄')).addEventListener('click', (event) => event.preventDefault()); };
    const seen = await press([
      ...['새 창', '다른 곳', '시트 아님', '카드'].map((name) => click(named(name))),
      ...[{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { button: 1 }].map((how) => clickWith('첫 줄', how)), stop, click(named('첫 줄')),
      () => { document.body.append(need(document, named('묶음 밖'))); }, click(named('묶음 밖')),
    ]);
    expect(looked(seen, '적은 것')).toEqual([null]);
  });

  it('뒤로 가기로 되살린 화면이면 표시와 적은 것을 지운다', async () => {
    const seen = await press([click(named('첫 줄')), revive(false), look, revive(true)]);
    expect(looked(seen, '여는 줄')).toEqual([['첫 줄'], []]);
    expect(looked(seen, '적은 것')[1]).toBeNull();
  });
});

describe('손가락이 작은 단추로 끌려갈 때', () => {
  it('줄에 닿았으면 줄을 연다', async () => {
    const row = await press([touch(200, 165), click(named('바뀐 것'))]);
    expect(looked(row, '여는 줄')).toEqual([['첫 줄']]);
    const card = await press([touch(300, 450), click(named('끝냄'))]);
    expect(looked(card, '적은 것')).toMatchObject([{ sheet: '/erp/production/sheet/902', top: 400 }]);
  });

  it.each<[why: string, pressed: string, ...before: Step[]]>([
    ['단추에 닿았다', '바뀐 것', touch(320, 165)],
    ['단추를 조금 빗나갔다', '바뀐 것', touch(295, 165)],
    ['손가락이 둘이다', '바뀐 것', touch(200, 165, 2)],
    ['누른 지 오래됐다', '바뀐 것', touch(200, 165), wait(1501)],
    ['줄이 아닌 곳이다', '바뀐 것', touch(900, 900)],
    ['다른 줄이다', '바뀐 것', touch(200, 450)],
    ['열 시트가 없는 카드다', '도면', touch(200, 560)],
    ['단추가 아니다', '카드', touch(200, 450)],
  ])('%s: 누른 대로 둔다', async (_why, pressed, ...before) => {
    const hear: Step = () => { need(document, named(pressed)).addEventListener('click', () => { notes.push(['누른 것', pressed]); }); };
    expect(looked(await press([hear, ...before, click(named(pressed))]), '누른 것')).toEqual([pressed]);
  });
});

/** 적어 둔 줄. */
const opened = (more: object = {}): Record<string, string> => (
  { [KEY]: JSON.stringify({ sheet: SHEET, nth: 1, top: 200, home: HOME, at: Date.parse('2026-12-16T13:00:00+09:00'), back: 1, ...more }) });
const scrolled = (seen: Seen): unknown[] => looked(seen, '굴림').map((how) => (how as { top: number }).top);

describe('작업 시트에서 돌아올 때', () => {
  const sheet = (session: Record<string, string>, url = SHEET): Promise<Seen> => (
    press([() => { notes.push(['돌아갈 곳', need(document, '[data-foms-prod-back]').getAttribute('href')]); }, click('[data-foms-prod-back]')], { page: 'sheet-cutter-1', url: SITE + url, session }));

  it('시트의 돌아가기를 처음 화면 주소로 바꾸고, 누르면 돌아왔다고 적는다', async () => {
    const seen = await sheet(opened({ back: undefined }));
    expect(looked(seen, '돌아갈 곳')).toEqual([HOME]);
    expect(looked(seen, '적은 것')).toMatchObject([{ sheet: SHEET, back: 1 }]);
  });

  it('다른 시트이거나 다른 화면에서 열었거나 적은 것이 깨졌으면 돌아가기를 그대로 둔다', async () => {
    const others: [Record<string, string>, string?][] = [[opened(), '/erp/production/sheet/1'], [opened({ home: '/erp/orders' })], [{ [KEY]: 'null' }]];
    for (const other of others) expect(looked(await sheet(...other), '돌아갈 곳')).toEqual(['/erp/production/home']);
    const broken = await press([() => { sessionStorage.removeItem(KEY); }], { page: 'sheet-cutter-1', url: SITE + SHEET, session: { [KEY]: '{' } });
    expect(looked(broken, '적은 것')).toEqual([null]);
  });

  it('누른 줄을 같은 높이로 맞추고, 화면이 자리를 잡는 동안 다시 맞춘다', async () => {
    const settled: Step = () => { need(document, named('셋째 줄')).setAttribute('data-box', '0,200,800,287'); };
    const seen = await press([wait(40), wait(100), settled, wait(400)], { session: opened() });
    expect(looked(seen, '굴림')[0]).toEqual({ top: 80, left: 0, behavior: 'instant' });
    expect(scrolled(seen)).toEqual([80, 80, 80, 80]);
    expect(looked(seen, '적은 것')).toEqual([null]);
  });

  it('다 읽기 전에 돌아왔으면 다 읽은 뒤에 한 번 더 맞춘다', async () => {
    const load: Step = () => { window.dispatchEvent(new Event('load')); };
    const before = (log: Log): void => { setUp()(log); vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive'); };
    expect(scrolled(await press([wait(500), load, wait(1)], { session: opened(), before }))).toHaveLength(6);
  });

  it.each(['pointerdown', 'wheel', 'keydown', 'touchstart'])('그사이 %s 로 손대면 더 맞추지 않는다', async (kind) => {
    expect(scrolled(await press([() => { send(document.body, kind, { touches: [] }, notes); }, wait(500)], { session: opened() }))).toHaveLength(1);
  });

  it('줄이 하나 줄었으면 첫 줄로, 접힌 묶음이면 펴고 간다', async () => {
    expect(scrolled(await press([], { session: opened({ nth: 7 }) }))).toEqual([-100]);
    const group = await press([], { session: opened({ sheet: '/erp/production/sheet/903', nth: 0 }) });
    expect(looked(group, '폈다')).toHaveLength(1);
    expect(scrolled(group)).toEqual([500]);
  });

  it('없는 주문이거나 세 시간이 지났거나 다른 곳을 거쳐 왔으면 맨 위를 보여 준다', async () => {
    const tooOld = Date.parse('2026-12-16T11:00:00+09:00');
    for (const more of [{ sheet: '/erp/production/sheet/999' }, { at: tooOld }, { back: undefined }]) {
      const seen = await press([wait(500)], { session: opened(more) });
      expect(scrolled(seen)).toEqual([]);
      expect(looked(seen, '적은 것')).toEqual([null]);
    }
  });

  it('앞 화면이 그 시트였거나 브라우저의 뒤로 가기로 왔어도 줄로 간다', async () => {
    const from = (referrer: string, visit?: string) => (log: Log): void => { setUp(visit)(log); vi.spyOn(document, 'referrer', 'get').mockReturnValue(referrer); };
    const session = opened({ back: undefined });
    expect(scrolled(await press([], { session, before: from(`https://foms.test${SHEET}`) }))).toEqual([80]);
    expect(scrolled(await press([], { session, before: from('깨진 주소', 'back_forward') }))).toEqual([80]);
    expect(scrolled(await press([], { session, before: from('https://foms.test/erp/orders') }))).toEqual([]);
  });

  it('기억 칸을 못 쓰는 브라우저에서도 줄은 눌린다', async () => {
    const before = (log: Log): void => {
      setUp()(log);
      const refuse = (): never => { throw new Error('막힘'); };
      vi.stubGlobal('sessionStorage', { getItem: refuse, setItem: refuse, removeItem: refuse });
    };
    const seen = await same({ ...home([]), before, steps: [click(named('첫 줄')), revive(true)] });
    expect(looked(seen, 'reached')).toEqual(['click']);
  });
});

describe('화면을 옮겨 다닐 때', () => {
  const reload: Step = async () => { vi.resetModules(); await start(); };

  it('떠나면 듣기를 떼고, 다시 열면 한 번만 듣는다', async () => {
    const leave: Step = () => {
      const stay = need(document, named('첫 줄'));
      need(document, '[data-foms-prod-home]').remove();
      document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
      document.body.innerHTML = '<section data-foms-prod-home></section>';
      document.body.firstElementChild?.append(stay);
    };
    const seen = await play('new', home([leave, click(named('첫 줄')), look, reload, click(named('첫 줄'))]));
    expect(looked(seen, '여는 줄')).toEqual([[], ['첫 줄']]);
    expect(seen.log.filter(([kind]) => kind === 'reached').map(([, , stopped]) => stopped)).toEqual([false, false]);
  });

  it('옛 스크립트가 듣고 있는 탭에서는 새로 듣지 않고 줄만 찾아간다', async () => {
    const seen = await play('old', home([() => { sessionStorage.setItem(KEY, opened()[KEY] ?? ''); }, reload, click(named('첫 줄'))]));
    expect(seen.log.filter(([kind]) => kind === 'reached').map(([, , stopped]) => stopped)).toEqual([false]);
    expect(scrolled(seen)[0]).toBe(80);
  });
});
