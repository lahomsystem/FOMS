/** 사람마다 남긴 생산 기록을 고르고 수정 요청에 붙이는 일을 옛 `pen-owners` 와 견준다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { type Step, click, ok, sentOf } from './home-screen';
import {
  CLOSE, MINE, type More, NOTE_REQUEST, REQUEST, SEND, WITH_CALLERS, type Written, box, card, mark, pick, reason, request, setConfig, view,
  windowOpen, writeNotes,
} from './request-scene';

const MATE = 15;
const FIRST = { pen: { can_write: true, first: true, on: true } };

const picture = (): string | null => need(document, '[data-pp-v-img]').getAttribute('src');
const original = (spot: string): string => card(spot).getAttribute('data-view-url') ?? '';
const names = (): string[] => Array.from(document.querySelectorAll('[data-pp-show]'), (node) => (
  `${node.getAttribute('aria-pressed') === 'true' ? '*' : ''}${node.textContent}`));
const writer = (): string | null => (need(document, '[data-pp-pmeta]').hidden ? null : need(document, '[data-pp-pmeta]').textContent);
const askHidden = (): boolean => !!need(document, '[data-pp-note-req]').hidden;
const show = (who: number | string): Step => click(`[data-pp-show="${who}"]`);
const caption = (): string | null => (box('pen').hidden ? null : box('pen-cap').textContent);
const lastBody = (seen: Awaited<ReturnType<typeof request>>) => (sentOf(seen).pop() as [string, string, { pen_note?: unknown }])[2];

/** 화면을 띄우기 전에 카드 1/3 에 기록을 적는다. */
const notes = (settings: Record<string, unknown>, ...list: Written[]) => (): void => {
  setConfig(settings);
  writeNotes('1/3', ...list);
};
const both: Written[] = [{ owner: MATE }, { owner: MINE }];

describe('누구의 기록을 볼지', () => {
  it('기록부터 보는 사람에게는 내 기록을 먼저 띄운다', async () => {
    await request([view('1/3')], { before: notes(FIRST, ...both) });
    expect(picture()).toBe('/note/1/3/17.png');
    expect(names()).toEqual(['원본', '시험15', '*시험17']);
    expect(writer()).toBe('시험17 12.16 10:00');
    expect(need(document, '[data-pp-pen-open]').textContent).toBe('내 기록 고치기');
    expect(askHidden()).toBe(false);
  });

  it('원본도 기록도 가벼운 그림으로 띄우고, 저장할 때 쓰는 원본 주소는 그대로 둔다', async () => {
    const seen: unknown[] = [];
    const note: Step = () => { seen.push(picture()); };
    await request([view('1/3'), note, show('orig'), note], { swap: WITH_CALLERS, before: () => {
      seen.length = 0;
      notes(FIRST, { owner: MINE })();
      const list = JSON.parse(card('1/3').getAttribute('data-notes') ?? '[]') as { view_url: string }[];
      list.forEach((one) => { one.view_url = '/api/files/view/notes/가.png'; });
      card('1/3').setAttribute('data-notes', JSON.stringify(list));
      card('1/3').setAttribute('data-big-url', '/big/1/3');
    } });
    expect(seen).toEqual(['/erp/production/parts/thumb/1?note=notes%2F%EA%B0%80.png', '/big/1/3']);
    expect(original('1/3')).not.toContain('/big/');
  });

  it('내 기록이 없으면 가장 늦은 기록을 띄우고, 기록이 없는 장은 원본을 띄운다', async () => {
    await request([view('1/3')], { before: notes(FIRST, { owner: MATE }, { owner: 13 }) });
    expect(picture()).toBe('/note/1/3/15.png');
    expect(need(document, '[data-pp-pen-open]').textContent).toBe('내 기록 쓰기');
    expect(askHidden()).toBe(true);
    await request([view('1/2')], { before: notes(FIRST, ...both) });
    expect(picture()).toBe(original('1/2'));
    expect(need(document, '[data-pp-pshow]').hidden).toBe(true);
  });

  it('원본부터 보는 사람은 원본에서 시작해 이름을 눌러 바꿔 본다', async () => {
    const seen: unknown[] = [];
    const note: Step = () => { seen.push([picture(), writer(), askHidden()]); };
    await request([view('1/3'), note, show(MATE), note, show(MINE), note, show('orig'), note], {
      before: () => { seen.length = 0; notes({}, ...both)(); }, swap: WITH_CALLERS,
    });
    expect(seen).toEqual([
      [original('1/3'), null, true], ['/note/1/3/15.png', '시험15 12.16 10:00', true],
      ['/note/1/3/17.png', '시험17 12.16 10:00', false], [original('1/3'), null, true],
    ]);
  });

  it('합친 그림이 지워진 기록은 이름을 보이지 않지만 고칠 수는 있다', async () => {
    await request([view('1/3')], { before: notes(FIRST, { url: null }, { owner: MATE, by: null, at: null }) });
    expect(names()).toEqual(['원본', '*']);
    expect(writer()).toBe('');
    expect(need(document, '[data-pp-pen-open]').textContent).toBe('내 기록 고치기');
  });

  it('도면이 바뀌기 전 기록도 이름을 눌러 보고, 지금 도면이 아니라고 적는다', async () => {
    const seen: unknown[] = [];
    const note: Step = () => { seen.push([picture(), writer(), askHidden(), need(document, '[data-pp-pmeta]').classList.contains('is-old')]); };
    const old = (id: number, owner: number, at: string) => ({ id, owner_id: owner, version: 1, by: `시험${owner}`, at, view_url: `/old/${id}.png` });
    await request([view('1/3'), note, show('old:7'), note, show(MINE), note], { swap: WITH_CALLERS, before: () => {
      seen.length = 0;
      notes(FIRST, { owner: MINE })();
      card('1/3').setAttribute('data-notes-old', JSON.stringify([old(9, MINE, '12.15 9:00'), old(7, MINE, '12.14 9:00'), old(6, MATE, '12.13 9:00'),
        { ...old(5, MATE, ''), view_url: '' }]));
    } });
    expect(seen).toEqual([
      ['/note/1/3/17.png', '시험17 12.16 10:00', false, false],
      ['/old/7.png', '바뀌기 전 도면 · 시험17 12.14 9:00', true, true],
      ['/note/1/3/17.png', '시험17 12.16 10:00', false, false],
    ]);
    expect(names()).toEqual(['원본', '*시험17', '이전 시험17 12.15 9:00', '이전 시험17 12.14 9:00', '이전 시험15']);
  });

  it('새 도면에 기록이 없으면 이전 단추로 보라고 적는다', async () => {
    await request([view('1/3')], { swap: WITH_CALLERS, before: () => {
      setConfig(FIRST);
      card('1/3').setAttribute('data-note-old', '1');
      card('1/3').setAttribute('data-notes-old', JSON.stringify([{ id: 7, owner_id: MINE, version: 1, by: '홍길동', at: '12.14', view_url: '/old/7.png' }]));
    } });
    expect(picture()).toBe(original('1/3'));
    expect(names()).toEqual(['*원본', '이전 홍길동']);
    expect(writer()).toBe('도면이 바뀌었어요 · 앞 기록은 [이전] 단추로 보세요');
  });

  it('요청할 수 없는 도면에서는 요청 단추를 숨긴다', async () => {
    for (const change of [() => { mark('1/3').hidden = true; }, () => mark('1/3').remove()]) {
      await request([view('1/3')], { before: () => { notes(FIRST, ...both)(); change(); } });
      expect(askHidden()).toBe(true);
    }
  });

  it('깨진 기록과 이름 칸이 없는 머리 줄도 같다', async () => {
    await request([view('1/3')], { before: () => { setConfig(FIRST); card('1/3').setAttribute('data-notes', '[{'); } });
    expect(picture()).toBe(original('1/3'));
    const seen = await request([view('1/3')], { before: () => {
      notes(FIRST, ...both)();
      for (const name of ['pen-open', 'note-req']) need(document, `[data-pp-${name}]`).remove();
    } });
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });

  it('수정 요청을 할 수 없는 화면에서도 기록을 고른다', async () => {
    const page = 'board-viewer';
    const { 'pen-owners': owners } = WITH_CALLERS;
    let first = '';
    await request([() => document.querySelector<HTMLElement>('[data-pp-open]')?.click()], {
      page, swap: { 'pen-owners': owners }, before: () => {
        document.body.insertAdjacentHTML('beforeend', '<i data-pp-rq></i>');
        setConfig(FIRST);
        const target = need(document, '[data-pp-card]');
        target.setAttribute('data-notes', JSON.stringify([{ id: 1, owner_id: MATE, version: 1, by: '홍길동', at: '12.16', view_url: '/note/a.png' }]));
        first = names().join();
      },
    });
    expect(first).not.toBe('');
    expect(picture()).toBe('/note/a.png');
  });
});

describe('쓰기를 마친 뒤', () => {
  type Finish = (show: string | null) => void;

  /** 쓰기 화면을 흉내 낸다. 카드에 무엇을 적고 어떻게 끝냈는지만 정한다. */
  async function finish(show: string | null, write: (card: HTMLElement) => void, more: More, spot = '1/3'): Promise<void> {
    await request([view(spot), click('[data-pp-pen-open]')], { swap: WITH_CALLERS, ...more, before: (log) => {
      more.before?.(log);
      const start = ({ card: target, done }: { card: HTMLElement; done: Finish }): void => { write(target); done(show); };
      Reflect.set(window, 'FomsPen', { start, cancel: () => undefined, editing: () => false, inking: () => false });
      // 새 화면은 펜을 이미 받았는지를 이 약속으로 안다.
      Reflect.set(window, 'FomsPenLoading', Promise.resolve());
    } });
  }
  const saveMine = (target: HTMLElement): void => {
    const values = { id: '77', v: '2', by: '시험반장', at: '12.16 14:00', url: '/note/new.png' };
    for (const [name, value] of Object.entries(values)) target.setAttribute(`data-note-${name}`, value);
  };
  const eraseMine = (target: HTMLElement): void => {
    for (const name of ['id', 'v', 'by', 'at', 'url']) target.removeAttribute(`data-note-${name}`);
  };
  /** 같은 도면이 다른 칸에도 있는 화면. */
  const twin = (): HTMLElement => {
    const copy = card('1/3').cloneNode(true) as HTMLElement;
    card('1/3').after(copy);
    return copy;
  };
  const twins = (): HTMLElement[] => Array.from(document.querySelectorAll('[data-pp-card][data-order-id="1"][data-no="3"]'));

  it('저장하면 같은 도면의 카드마다 내 기록을 맨 앞에 적고 띄운다', async () => {
    await finish('note', saveMine, { before: () => { notes({}, ...both)(); twin(); } });
    expect(picture()).toBe('/note/new.png');
    expect(twins()).toHaveLength(2);
    for (const one of twins()) {
      const list = JSON.parse(one.getAttribute('data-notes') ?? '') as { owner_id: number }[];
      expect(list.map(({ owner_id: owner }) => owner)).toEqual([MINE, MATE]);
      expect(list[0]).toEqual({ id: 77, owner_id: MINE, version: 2, by: '시험반장', at: '12.16 14:00', view_url: '/note/new.png' });
    }
  });

  it('다 지웠는데 다른 사람의 기록이 남았으면 딱지를 되살린다', async () => {
    await finish('orig', eraseMine, { before: () => { notes(FIRST, { owner: MATE, at: null }, {})(); twin(); } });
    expect(picture()).toBe(original('1/3'));
    for (const one of twins()) {
      expect(one.getAttribute('data-note-by')).toBe('시험15');
      expect(one.getAttribute('data-note-at')).toBe('');
      expect(one.querySelectorAll('[data-pp-ptag]')).toHaveLength(1);
      expect(need(one, '[data-pp-open]').getAttribute('aria-label')).toMatch(/ · 생산 기록$/);
    }
  });

  it('딱지가 이미 있거나 남은 기록이 없으면 더 달지 않는다', async () => {
    const tag = (): void => { need(card('1/3'), '[data-pp-open]').insertAdjacentHTML('beforeend', '<span class="pp-ptag" data-pp-ptag="">생산 기록</span>'); };
    await finish('orig', eraseMine, { before: () => { notes({}, ...both)(); tag(); } });
    expect(card('1/3').querySelectorAll('[data-pp-ptag]')).toHaveLength(1);
    await finish('orig', eraseMine, { before: notes({}, {}) });
    expect(card('1/3').getAttribute('data-notes')).toBe('[]');
    expect(card('1/3').querySelector('[data-pp-ptag]')).toBeNull();
  });

  it('취소하면 내 기록이 있으면 그것을, 없으면 보던 것을 띄운다', async () => {
    await finish(null, () => undefined, { before: notes({}, ...both) });
    expect(picture()).toBe('/note/1/3/17.png');
    await finish(null, () => undefined, { before: notes(FIRST, { owner: MATE }) });
    expect(picture()).toBe('/note/1/3/15.png');
    await finish(null, () => undefined, { before: notes({}, { url: '' }) });
    expect(picture()).toBe(original('1/3'));
  });

  it('저장했다는데 카드에 적힌 것이 없으면 카드를 그대로 둔다', async () => {
    await finish('note', () => undefined, { before: notes({}, { owner: MATE }) });
    expect(JSON.parse(card('1/3').getAttribute('data-notes') ?? '')).toHaveLength(1);
  });
});

describe('수정 요청에 내 기록 붙이기', () => {
  const steps = [view('1/3'), NOTE_REQUEST];

  it('위쪽 단추로 열면 기록이 붙었다고 적고 번호를 함께 보낸다', async () => {
    for (const swap of [undefined, WITH_CALLERS]) {
      const seen = await request([...steps, reason('여기요'), SEND], { before: notes(FIRST, ...both), answers: [ok({})], ...swap && { swap } });
      expect(lastBody(seen)).toEqual({ targets: [{ sheet_id: 's1-3' }], note: '여기요', photos: [], pen_note: { note_id: 67 } });
      expect(box('pen-cap').textContent).toBe('펜 기록 붙음 · 도면 3 · 시험17 12.16 10:00');
      expect(document.activeElement).toBe(need(document, '[data-pp-note-req]'));
    }
  });

  it('내 기록이 없는 도면으로 바꾸면 붙이지 않고, 되돌리면 다시 붙인다', async () => {
    const lines: unknown[] = [];
    const note: Step = () => { lines.push(caption(), need(document, '[data-pp-rq-big-img]').getAttribute('src')); };
    await request([...steps, pick(2), note, pick(1), note, pick(3), note], {
      swap: WITH_CALLERS, before: () => { lines.length = 0; notes(FIRST, ...both)(); writeNotes('1/1', { owner: MATE }); },
    });
    expect(lines).toEqual([
      null, original('1/2'), null, original('1/1'), '펜 기록 붙음 · 도면 3 · 시험17 12.16 10:00', '/note/1/3/17.png',
    ]);
  });

  it('아래 줄 단추로 열면 기록이 있어도 붙이지 않는다', async () => {
    const seen = await request([...steps, CLOSE, REQUEST, reason('여기요'), SEND], { before: notes(FIRST, ...both), answers: [ok({})] });
    expect(caption()).toBeNull();
    expect(lastBody(seen)).not.toHaveProperty('pen_note');
  });

  it('번호가 없는 기록은 붙이지 않는다', async () => {
    const seen = await request([...steps, reason('여기요'), SEND], { before: notes(FIRST, { id: null }), answers: [ok({})] });
    expect(lastBody(seen)).not.toHaveProperty('pen_note');
  });

  it('카드에 없는 도면이면 붙이지 않는다', async () => {
    const before = (): void => {
      notes(FIRST, ...both)();
      mark('1/3').setAttribute('data-pp-req-opts', '[{"no": 3, "key": "없는 열쇠"}]');
    };
    await request(steps, { before });
    expect(windowOpen()).toBe(true);
    expect(caption()).toBeNull();
  });

  it('그사이 도면이 막혔으면 열지 않고 단추를 숨긴다', async () => {
    await request([view('1/3'), () => { mark('1/3').hidden = true; }, NOTE_REQUEST], { before: notes(FIRST, ...both) });
    expect(windowOpen()).toBe(false);
    expect(askHidden()).toBe(true);
  });

  it('붙었다고 적을 자리가 없어도 연다', async () => {
    const seen = await request(steps, { before: () => { notes(FIRST, ...both)(); box('pen').remove(); } });
    expect(windowOpen()).toBe(true);
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });
});
