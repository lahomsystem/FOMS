/** 새 화면 전체를 서버가 주는 화면 위에서 켜고, 언제 칸에 놓는지 · 무엇을 저장하는지 · 무엇을 그리는지가 옛 스크립트와 같은지 본다. */

import { describe, expect, test, vi } from 'vitest';
import type { ImageObject, Sheet, SheetForm, SheetObject, WizardConfig } from '../../../frontend/drawing_wizard/core/types';
import { calm } from '../drawing_detail/document';
import { exact } from './mixed-values';
import { wizardPage } from './page-html';
import { dice, picture } from './part-kit';
import { fakeCore } from './v2-fake-core';
import { anySheet, sameV2, sheetWith, textOf, type Kit } from './v2-kit';

const PAGE = wizardPage({ wizard_ui: 'v2', can_save: true, wizard_config: { order_id: 7 } as WizardConfig }).html;
const LAID = { v2_layout: 'band' };
const front = (id: string, more: Partial<ImageObject> = {}): ImageObject => (
  picture(id, { x: 100, y: 200, w: 300, h: 240, natural_w: 1200, natural_h: 960, part: { label: '정면·내부', src: 'ai', conf: 0.9 }, ...more }));
const PICTURES = (): SheetObject[] => [front('a'), front('b', { x: 500, part: { label: '정면·도어', src: 'user' } }),
  front('c', { x: 40, y: 600, w: 120, h: 90, natural_w: 500, natural_h: 400, part: { label: '부품 상세', src: 'ai', conf: 0.7 } }), textOf('b-1', '[SR]\n60*2440=2', { x: 900, y: 50 })];
const sheetOf = (form: Partial<SheetForm> = {}, objects = PICTURES()): Sheet => sheetWith(objects, form);
const photo = (key: string, item_index: number | null = null) => ({ key, filename: `${key}.jpg`, item_index, thumb_url: `/t/${key}` });

/** 화면을 켜고 만지는 도구를 준다. 다시 그리면 마법사 본체처럼 'render' 를 알린다. */
function open(kit: Kit, sheet: Sheet | null, set: (fake: ReturnType<typeof fakeCore>) => void = () => undefined) {
  document.body.innerHTML = PAGE;
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  const fake = fakeCore(sheet), { core, log, now, tell } = fake, seen: unknown[] = [];
  core.redraw = () => { log.push(['다시 그림']); tell('render'); };
  set(fake);
  kit.shell.init(core);
  const wait = (ms = 60): void => { vi.advanceTimersByTime(ms); };
  const note = (): void => { seen.push([document.body.innerHTML, log.length, exact(now.sheets), JSON.stringify(window.localStorage)]); };
  const press = (what: string): void => { document.querySelector<HTMLElement>(what)!.click(); };
  const find = (id: string): ImageObject => now.sheets.flatMap(({ objects }) => objects).find((o) => o.id === id) as ImageObject;
  /** 고정으로 치지 않을 만큼 그림을 밀고, 다시 놓였는지 묻는 것을 준다. */
  const nudge = (id: string): (() => boolean) => { const o = find(id), was = o.x; o.x += 3; return () => o.x === was; };
  const undoCount = (): number => log.filter((one) => (one as unknown[])[0] === '되돌리기 남김').length;
  const toasts = (): unknown[] => log.filter((one) => (one as unknown[])[0] === '알림').map((one) => (one as unknown[])[1]);
  return { ...fake, seen, wait, note, press, find, nudge, undoCount, toasts };
}
type Page = ReturnType<typeof open>;
interface Setup { sheet?: () => Sheet | null; set?: Parameters<typeof open>[2]; stored?: Record<string, string> }

const play = <T>(scene: (page: Page) => T | Promise<T>, { sheet = () => sheetOf(), set, stored = {} }: Setup = {}) => sameV2(async (kit) => {
  const page = open(kit, sheet(), set), answer = await scene(page);
  page.wait(1000);
  page.note();
  return { answer, seen: page.seen, log: page.log, undos: page.undos };
}, () => { window.localStorage.clear(); Object.entries(stored).forEach(([key, value]) => { window.localStorage.setItem(key, value); }); });
const two = (page: Page, form: Partial<SheetForm> = LAID): Sheet => {
  const other = { ...sheetOf(form, [front('z')]), id: 's2', name: '2' };
  page.now.sheets.push(other);
  return other;
};

describe('화면을 열 때', () => {
  test('자동 배치면 칸으로 정리하지 않은 시트만 놓는다', async () => {
    const fresh = await play(({ note, wait, undoCount, now }) => { note(); wait(); note(); return [undoCount(), now.sheet!.form.v2_layout]; });
    expect(fresh.answer).toEqual([1, expect.stringMatching(/band|column/)]);
    const laid = await play(({ undoCount, wait, note }) => { wait(); note(); return undoCount(); }, { sheet: () => sheetOf(LAID) });
    expect(laid.answer).toBe(0);
  });

  test('자유 배치 · 빈 시트 · 시트 없음 · 고칠 수 없음 · 예전 화면이면 놓지 않는다', async () => {
    const free = await play(({ now, log }) => [now.sheet!.form.v2_layout, log[0]], { stored: { 'foms.dws.v2.mode': 'free' } });
    expect(free.answer).toEqual([undefined, ['도구', 'select']]);
    const setups: Setup[] = [{ sheet: () => sheetOf({}, []) }, { sheet: () => null }, { set: ({ now }) => { now.canSave = false; } }, { set: ({ now }) => { now.ui = 'v1'; } }];
    for (const setup of setups) expect((await play(({ now }) => now.sheet?.form.v2_layout, setup)).answer).toBeUndefined();
  });

  test('저장해 둔 설정을 읽는다. 망가졌으면 처음 값이다', async () => {
    const text = 'foms.dws.v2.settings';
    for (const stored of ['{"photoFirst":false,"lockMoved":0,"모름":true}', '[', 'null', '{"sameScale":false}']) await play(({ wait, note }) => { wait(); note(); }, { stored: { [text]: stored } });
    const { answer } = await play(({ press, wait }) => { wait(); press('#dws-v2-toggles button'); return window.localStorage.getItem(text); }, { stored: { [text]: '{"photoFirst":false}' }, sheet: () => sheetOf(LAID) });
    expect(answer).toBe('{"lowToUnsorted":false,"photoFirst":false,"sameScale":true,"lockMoved":true}');
  });
});

test('고른 틀에 들어가지 않으면 들어가는 틀로 놓고, 어느 틀에도 들어가지 않으면 두고 본다', async () => {
  const seen: { pick: string; layout: string | undefined }[] = [];
  for (let seed = 41; seed < 65; seed += 1) {
    seen.push(await sameV2((kit) => {
      const roll = dice(seed), sheet = anySheet(roll, 6), pick = roll.pick(['band', 'column'] as const);
      sheet.objects.push({ id: 'wall', type: 'rect', x: roll.pick([40, 60, 700]), y: roll.pick([60, 400]), w: roll.pick([300, 700, 1300]), h: roll.pick([200, 500, 780]), rotation: 0, stroke: '#000000', strokeWidth: 1 });
      Object.assign(sheet.form, { v2_pick: pick, v2_layout: '' });
      const page = open(kit, sheet);
      return { pick, layout: sheet.form.v2_layout, sheet: exact(sheet), log: exact(page.log) };
    }, () => { window.localStorage.clear(); }));
  }
  expect(seen.some(({ pick, layout }) => layout && layout !== pick)).toBe(true);
  expect(seen.some(({ layout }) => !layout)).toBe(true);
});

describe('마법사가 알리는 일', () => {
  test('올리면 0.45초 뒤 한 번 놓고, 같이 올린 것은 다 올라온 뒤에 놓는다', async () => {
    const { answer } = await play(({ tell, wait, nudge }) => {
      wait();
      const at: boolean[] = [];
      let isBack = nudge('a');
      const step = (act: () => void, ms: number): void => { act(); wait(ms); at.push(isBack()); };
      ['a', 'b'].forEach((id) => { step(() => { tell('added', { id }); }, 449); });
      step(() => undefined, 1);
      isBack = nudge('a');
      step(() => { tell('added', { id: 'c', batch: true }); }, 900);
      step(() => { tell('batch', { ids: ['a', 'c'] }); }, 0);
      isBack = nudge('a');
      step(() => { tell('batch'); }, 0);
      return at;
    });
    expect(answer).toEqual([false, false, true, false, true, true]);
  });

  test('쓰거나 끄는 중이거나 그림이 뜨기 전이면 기다린다', async () => {
    const { answer } = await play(({ tell, wait, nudge, now }) => {
      wait();
      const isBack = nudge('a'), at: boolean[] = [], mark = (): void => { at.push(isBack()); };
      now.editing = true;
      tell('trimmed');
      wait(450);
      mark();
      Object.assign(now, { editing: false, dragging: true });
      wait(450);
      mark();
      Object.assign(now, { dragging: false, unloaded: ['b'] });
      wait(450 * 17);
      mark();
      wait(450 * 2);
      mark();
      return at;
    });
    expect(answer).toEqual([false, false, false, true]);
  });

  test('기다리는 사이 시트를 옮기면 놓지 않는다', async () => {
    const { answer } = await play((page) => {
      page.wait();
      const isBack = page.nudge('a');
      page.tell('orderbox');
      page.now.sheet = two(page);
      page.wait(900);
      page.note();
      return isBack();
    });
    expect(answer).toBe(false);
  });

  test('시트를 바꾸자마자 찍어도 그 시트의 칸 머리가 나오고, 미룬 그리기가 없으면 아무것도 안 한다', async () => {
    const { answer } = await play((page) => {
      const drawn = (): string => document.body.innerHTML;
      page.wait();
      const first = drawn();
      page.tell('export');
      const idle = drawn();
      page.now.sheet = two(page);
      page.tell('sheet');
      const late = drawn();
      page.tell('export');
      const told = drawn();
      page.wait();
      return { idle: idle === first, late: late === first, told: told !== late, after: drawn() === told };
    });
    expect(answer).toEqual({ idle: true, late: true, told: true, after: true });
  });

  test('다른 시트에 올린 묶음은 그 시트를 열 때 놓는다', async () => {
    const { answer } = await play((page) => {
      const other = two(page, {}), first = page.now.sheet;
      page.tell('batch', { ids: ['z'] });
      const before = other.form.v2_layout;
      page.now.sheet = other;
      page.tell('sheet');
      page.now.sheet = first;
      page.tell('sheet');
      page.tell('labels', { id: 'z', by: 'ai', batch: true });
      return [before, !!other.form.v2_layout];
    });
    expect(answer).toEqual([undefined, true]);
  });

  test('지우면 남은 그림을 다시 놓고, 되돌렸으면 두고 본다', async () => {
    for (const isBack of [false, true]) {
      const { answer } = await play(({ now, tell, wait, toasts }) => {
        wait();
        const gone = now.sheet!.objects.shift()!;
        tell('removed', { images: 1, ids: ['a'] });
        if (isBack) now.sheet!.objects.unshift(gone);
        wait(450);
        ['removed'].forEach((name) => { tell(name); tell(name, { images: 0 }); });
        return toasts().some((text) => String(text).startsWith('그림 1장을 빼고'));
      });
      expect(answer).toBe(!isBack);
    }
    await play(({ now, tell, wait }) => { wait(); now.sheet!.objects = []; tell('removed', { images: 3, ids: ['a', 'b', 'c'] }); wait(450); });
  });

  test('손으로 옮긴 그림은 두고 겹친 고정 그림을 풀어 비켜 가게 한다', async () => {
    const { answer } = await play(({ tell, wait, find, note }) => {
      wait();
      find('b').x += 90;
      find('a').x = find('b').x + 20;
      find('a').y = find('b').y;
      const [x, was] = [find('b').x, exact(find('a').part!.arr)];
      tell('moved', { ids: ['b'] });
      const freed = exact(find('a').part!.arr) !== was;
      wait(450);
      wait();
      note();
      return [find('b').x === x, freed];
    });
    expect(answer).toEqual([true, true]);
    await play(({ tell, wait, find }) => { wait(); find('a').x += 3; tell('moved', { ids: ['a'] }); tell('moved', { ids: ['b-1'] }); tell('moved'); wait(450); });
    await play(({ tell, wait, find }) => { wait(); find('a').x += 90; tell('moved', { ids: ['a'] }); wait(450); }, { stored: { 'foms.dws.v2.settings': '{"lockMoved":false}' } });
  });

  test('화면을 다시 그리는 알림은 한 번으로 모은다', async () => {
    const { answer } = await play(({ log, tell, wait }) => {
      wait();
      const before = log.length;
      ['render', 'sheet', 'loaded', 'change'].forEach((name) => { tell(name); });
      wait(59);
      const early = log.length - before;
      wait(1);
      return [early, log.slice(before).filter((one) => (one as unknown[])[1] === 'drew').length];
    });
    expect(answer).toEqual([0, 1]);
  });

  test('단추로 배치 · 뒤늦게 올라온 그림', async () => {
    const { answer } = await play(({ tell, wait, nudge, undoCount }) => [undefined, {}, { fromUpload: true }].map((event) => { wait(); nudge('a'); const n = undoCount(); tell('arrange', event); return undoCount() - n; }));
    expect(answer).toEqual([1, 1, 0]);
  });
});

describe('종류와 칸 짐작', () => {
  const unsure = (): Sheet => sheetOf({ ...LAID, v2_ai: 'b=f80' }, [front('a', { part: { label: '미분류', src: 'ai', conf: 0.3 } }), front('b', { x: 600, part: { label: '정면·도어', src: 'ai', arr: [0, 0, 9, 9] } }), front('locked', { locked: true, part: { label: '정면·도어', src: 'user', arr: [0, 0, 9, 9] } })]);

  test('확신이 충분한 짐작만 양식에 적는다', async () => {
    const { answer } = await play(({ tell, now, wait }) => {
      const at: unknown[] = [], ai = (id: string | undefined, fam?: string, famConf?: number): void => { tell('labels', { id, by: 'ai', fam, famConf }); at.push(now.sheet!.form.v2_ai); };
      ai('a', 'front', 0.59);
      ai('a', 'front', 0.6);
      ai('a', 'iso', 0.8);
      ai('a', 'plan', 0.9);
      ai('b', 'front', 0.9);
      ai('b');
      ai('없음', 'front', 0.9);
      ai(undefined);
      ai('a', 'detail');
      ai('a', 'detail', 1);
      wait(450);
      return at;
    }, { sheet: unsure });
    expect(answer[1]).toBe('b=f80 a=f60');
    expect(answer[4]).toBeUndefined();
    expect(answer[9]).toBe('a=d100');
  });

  test('사람이 고르면 짐작을 지우고, 자동 배치면 손으로 옮긴 고정도 푼다', async () => {
    for (const mode of ['auto', 'free']) {
      const { answer } = await play(({ tell, find, now, wait }) => {
        tell('labels', { id: 'b', by: 'user' });
        const at = [exact(find('b').part!.arr), now.sheet!.form.v2_ai];
        tell('labels', { ids: ['a', 'b', 'locked', '없음'], by: 'user' });
        tell('labels', { by: 'user' });
        tell('labels');
        wait(450);
        return [...at, exact(find('locked').part!.arr)];
      }, { sheet: unsure, stored: { 'foms.dws.v2.mode': mode } });
      expect(answer).toEqual([mode === 'auto' ? '[600,200,300,240]' : '[0,0,9,9]', undefined, '[0,0,9,9]']);
    }
  });

  test('묶음의 이름표는 묶음 배치가 끝난 뒤에 온 것만 다시 놓는다', async () => {
    const { answer } = await play((page) => {
      const { tell, wait, nudge } = page, at: boolean[] = [];
      const ai = (id: string): void => { const isBack = nudge('a'); tell('labels', { id, by: 'ai', batch: true }); wait(450); at.push(isBack()); if (!isBack()) page.find('a').x -= 3; };
      two(page);
      wait();
      ai('a');
      tell('batch', { ids: ['a'] });
      ai('b');
      ai('a');
      ai('z');
      return at;
    });
    expect(answer).toEqual([false, false, true, false]);
  });
});

describe('단추', () => {
  test('배치 방식 · 틀 · 스타일 · 켜고 끄기 · 고정 풀기 · 다시 배치', async () => {
    const { answer } = await play(({ press, wait, note, find, now }) => {
      const act = (what: string): void => { press(what); note(); wait(); note(); };
      wait();
      find('a').x += 200;
      ['[data-v2-mode="free"]', '#dws-v2-relayout', '#dws-v2-templates .dws-v2-tpl:nth-child(2)', '#dws-v2-templates .dws-v2-tpl:nth-child(1)', '[data-v2-mode="auto"]', '#dws-v2-styles .dws-v2-tpl:nth-child(2)',
        '#dws-v2-styles .dws-v2-tpl:nth-child(1)', '#dws-v2-detail-toggle', '#dws-v2-toggles button:nth-child(3)', '#dws-v2-toggles button:nth-child(3)', '#dws-v2-rearrange', '#dws-v2-more', '[data-v2-for="dws-v2-unpin"]',
        '#dws-v2-summary button', '#dws-v2-banner button'].forEach((what) => { if (document.querySelector(what)) act(what); });
      return [now.sheet!.form.v2_pick, now.sheet!.form.v2_style];
    });
    expect(answer).toEqual(['', 'hero']);
  });

  test('추천 틀로 돌아가기 · 고정한 글자까지 풀기', async () => {
    const { answer } = await play(({ press, wait, note, now, log }) => {
      wait();
      const forms: unknown[] = [];
      [1, 2].forEach((n) => {
        press(`#dws-v2-templates .dws-v2-tpl:nth-child(${n})`);
        wait();
        document.querySelector<HTMLElement>('.dws-v2-tpl-back')?.click();
        wait();
        note();
        forms.push(now.sheet!.form.v2_pick);
      });
      now.sheet!.form.v2_pin = 'b-1';
      log.length = 0;
      press('#dws-v2-unpin');
      return [forms, 'v2_pin' in now.sheet!.form, (log[0] as unknown[])[0]];
    });
    expect((answer[0] as string[]).includes('')).toBe(true);
    expect(answer.slice(1)).toEqual([false, '되돌리기 남김']);
  });

  test('시트 나누기', async () => {
    const many = (): Sheet => sheetOf(LAID, Array.from({ length: 6 }, (_, n) => front(`p${n}`, { part: { label: n % 2 ? '정면·내부' : '부품 상세', src: 'user' } })));
    const run = (setup: Setup) => play((page) => {
      page.wait();
      page.now.context.items = (imgs) => imgs.map((o, order) => ({ id: o.id, nw: 1200, nh: 960, tx: 3, order }));
      page.tell('arrange');
      page.wait();
      page.press('#dws-v2-summary .dws-v2-split');
      return { last: page.toasts().slice(-1)[0], laid: page.now.sheets.slice(1).map(({ form }) => !!form.v2_layout) };
    }, setup);
    const done = await run({ sheet: many });
    expect(done.answer.last).toMatch(/^그림 \d장을 새 시트 "나눈 1"로 옮겨/);
    expect(done.answer.laid[0]).toBe(true);
    expect((await run({ sheet: many, set: ({ now }) => { now.isFull = true; } })).answer.last).toMatch(/^시트는 10장까지/);
    expect((await run({ sheet: () => sheetOf(LAID, [front('p')]) })).answer.last).toMatch(/^나눌 그림이 모자라요/);
  });
});

describe('실측 사진 저절로 넣기', () => {
  /** 사진마다 정한 밝기로 뜨는 그림. '느림' 은 뜨지 않고 '깨짐' 은 읽지 못한다. */
  const fakePictures = (): void => {
    const drawn = new WeakMap<object, string>();
    vi.stubGlobal('Image', class { naturalWidth = 40; naturalHeight = 30; onload = (): void => undefined; onerror = (): void => undefined;
      set src(url: string) { drawn.set(this, url); if (!url.includes('느림')) queueMicrotask(() => { if (url.includes('깨짐')) this.onerror(); else this.onload(); }); } });
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => {
      let url = '';
      return { drawImage: (img: object) => { url = drawn.get(img)!; }, getImageData: (_x: number, _y: number, w: number, h: number) => {
        if (url.includes('막힘')) throw new Error('다른 출처의 그림');
        return { data: Uint8ClampedArray.from({ length: w * h * 4 }, (_, at) => (url.includes('밝음') ? at * 37 % 256 : 80 + at % 9)) };
      } };
    }) as unknown as HTMLCanvasElement['getContext']);
  };
  const run = (photos: ReturnType<typeof photo>[], more: { imported?: boolean; index?: number; leave?: boolean; form?: Partial<SheetForm> } = {}) => play(async (page) => {
    await calm();
    page.wait(6000);
    await calm();
    page.tell('added', { id: 'a' });
    page.wait(450);
    page.wait();
    page.note();
    return [page.log.filter((one) => (one as unknown[])[0] === '사진 올림').map((one) => (one as unknown[])[1]), document.querySelectorAll('.dws-v2-pill-green').length];
  }, { sheet: () => ({ ...sheetOf(more.form ?? {}), ...(more.index === undefined ? {} : { product_index: more.index }) }), set: ({ now }) => { fakePictures(); Object.assign(now, { photos, imported: more.imported ?? true }); } });

  test('가장 잘 보일 사진 한 장을 고른다', async () => {
    expect((await run([photo('어둠'), photo('밝음'), photo('느림'), photo('깨짐'), photo('막힘'), photo('밝음-숨김', 9)])).answer[0]).toEqual(['밝음']);
    expect((await run([photo('어둠-1'), photo('어둠-2', 2)], { index: 2 })).answer[0]).toEqual(['어둠-2']);
    expect((await run([photo('깨짐'), photo('막힘')])).answer[0]).toEqual([]);
    expect((await run([photo('어둠')], { imported: false })).answer[0]).toEqual(['어둠']);
    expect((await run([photo('어둠')], { form: { v2_photo: 'done' } })).answer[0]).toEqual([]);
    expect((await run([])).answer[0]).toEqual([]);
  });

  test('앞의 열두 장만 보고, 올리지 못한 사진은 저절로 넣은 것으로 치지 않는다', async () => {
    expect((await run([...Array.from({ length: 12 }, (_, n) => photo(`어둠-${n}`)), photo('밝음')])).answer[0]).toEqual(['어둠-0']);
    const { answer } = await play(async (page) => {
      await calm();
      page.now.sheet!.objects.push(picture('p', { x: 900, y: 400, part: { label: '사진', src: 'user' } }));
      page.tell('added', { id: 'p' });
      page.wait(450);
      page.wait();
      return document.querySelectorAll('.dws-v2-pill-green').length;
    }, { set: ({ now }) => { fakePictures(); Object.assign(now, { photos: [photo('어둠')], imported: false }); } });
    expect(answer).toBe(0);
  });

  test('기다리는 사이 시트를 옮기면 넣지 않는다', async () => {
    const { answer } = await play(async (page) => {
      page.now.sheet = two(page);
      await calm();
      return page.log.some((one) => (one as unknown[])[0] === '사진 올림');
    }, { set: ({ now }) => { fakePictures(); now.photos = [photo('어둠')]; } });
    expect(answer).toBe(false);
  });
});
