/** 크게 보기에서 도면을 옆으로 넘기는 일을 옛 `parts-swipe` 와 견준다. 그림 칸은 800 × 600 으로 친다. */
import { describe, expect, it, vi } from 'vitest';
import type { Swipe } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { cardOf } from './board-parts-scene';
import type { Log } from './browser';
import { type Scene, type Step, changed, click, fire, key, play, same, together, wait } from './home-screen';

const SWIPE = () => import('../../../frontend/production_floor/board/swipe').then((module) => module.startSwipe());

const stage = (): HTMLElement => need(document, '[data-pp-v-zoom]');
const picture = (): HTMLImageElement => need(document, '[data-pp-v-img]');
const viewer = (): HTMLElement => need(document, '[data-pp-viewer]');
const api = (): Swipe => (window as unknown as { FomsPartsSwipe: Swipe }).FomsPartsSwipe;

/** 첫 장(주문 2 의 도면 1)이나 `nth` 번째 장을 크게 연 뒤부터 견준다. */
const swiped = (steps: Step[], { nth = 0, before, ...more }: Partial<Scene> & { nth?: number } = {}) => same({
  page: 'board-inspector', swap: { 'parts-swipe': SWIPE }, answers: [], ...more,
  steps: [click('[data-pp-card] [data-pp-open]', nth), ...steps],
  before: (log: Log) => {
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 0, 800, 600));
    before?.(log);
  },
});

const pointer = (type: string, x: number, y = 100, more: PointerEventInit = {}): Step => fire(stage, () => (
  new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, isPrimary: true, button: 0, ...more })));
const down = pointer('pointerdown', 400);
const loaded = fire(picture, () => new Event('load'));
const next = click('[data-pp-v-step="1"]');
const back = click('[data-pp-v-step="-1"]');
const LAST = 7;

describe('손으로 밀기', () => {
  it('많이 밀면 다음 장으로 미끄러지고, 따라오는 누르기는 막는다', async () => {
    const seen = await swiped([down, pointer('pointermove', 200), pointer('pointerup', 200), click('[data-pp-v-zoom]'), wait(150), click('[data-pp-v-zoom]')]);
    expect(seen.shots[3]?.[1].html).toContain('translateX(-200px)');
    expect(seen.shots[4]?.[0].html).toContain('translateX(-800px)');
    expect(changed(seen)[5]).toBe(true);
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/2.png');
    expect(seen.log.filter(([kind, type]) => kind === 'reached' && type === 'click')).toHaveLength(2);
  });

  it('오른쪽으로 밀면 앞 장이다', async () => {
    await swiped([down, pointer('pointermove', 600), pointer('pointerup', 600), wait(150)], { nth: 2 });
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/2.png');
  });

  it.each<[string, Step[]]>([
    ['조금 밀면', [pointer('pointermove', 330), pointer('pointerup', 330)]],
    ['위아래로 밀면', [pointer('pointermove', 280, 400), pointer('pointerup', 280, 400)]],
    ['끊기면', [pointer('pointermove', 200), pointer('pointercancel', 200)]],
    ['두 번째 손가락이 닿으면', [pointer('pointermove', 200), pointer('pointerdown', 300, 100, { pointerId: 2, isPrimary: false }), pointer('pointerup', 200)]],
    ['다른 손가락이면', [pointer('pointermove', 200, 100, { pointerId: 9 }), pointer('pointerup', 200, 100, { pointerId: 9 })]],
    ['움직이지 않으면', [pointer('pointerup', 400)]],
  ])('%s 넘기지 않는다', async (_name, steps) => {
    await swiped([down, ...steps, wait(500)]);
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/1.png');
  });

  it('첫 장과 끝 장은 조금만 끌려 온다', async () => {
    const first = await swiped([down, pointer('pointermove', 600), pointer('pointerup', 600), wait(200)]);
    expect(first.shots[3]?.[1].html).toContain('translateX(50px)');
    const last = await swiped([down, pointer('pointermove', 200), pointer('pointerup', 200), wait(200)], { nth: LAST });
    expect(last.shots[3]?.[1].html).toContain('translateX(-50px)');
  });

  it('키운 그림이나 오른쪽 단추로는 밀지 못하고, 밀다가 키우면 그만둔다', async () => {
    const right = pointer('pointerdown', 400, 100, { button: 2 });
    await swiped([right, pointer('pointermove', 200), click('[data-pp-v-big]'), down, pointer('pointermove', 200), pointer('pointerup', 200)]);
    const seen = await swiped([down, click('[data-pp-v-big]'), pointer('pointermove', 200), pointer('pointercancel', 200)]);
    expect(changed(seen).slice(2)).toEqual([true, false, false]);
    await swiped([down, click('[data-pp-v-big]'), pointer('pointerup', 200)]);
    await swiped([down, click('[data-pp-v-big]'), pointer('pointercancel', 200)]);
  });

  it('그림을 끌어다 놓지 못하게 한다', async () => {
    const stopped: boolean[] = [];
    await swiped([() => { stopped.push(!stage().dispatchEvent(new Event('dragstart', { cancelable: true }))); }]);
    expect(stopped).toEqual([true, true]);
  });
});

describe('단추와 화살표 키', () => {
  it('미끄러지는 사이에 잇달아 눌러도 누른 만큼 넘어가고, 끝 장에서 멈춘다', async () => {
    await swiped([together(next, next, next), wait(500)]);
    expect(viewer().querySelector('[data-pp-v-page]')?.textContent).toBe('4 / 8');
    await swiped([next, wait(100), next, wait(100), next, wait(100), back, wait(500)]);
    expect(viewer().querySelector('[data-pp-v-page]')?.textContent).toBe('3 / 8');
    await swiped([together(next, back), wait(500)], { nth: 1 });
    expect(viewer().querySelector('[data-pp-v-page]')?.textContent).toBe('2 / 8');
    await swiped([together(...Array.from({ length: 12 }, () => next)), wait(500)]);
    expect(viewer().querySelector('[data-pp-v-page]')?.textContent).toBe('8 / 8');
    expect(picture().style.transform).toBe('');
  });

  it('미끄러지는 사이에 손을 대면 그 장을 바로 열고 이어서 민다', async () => {
    await swiped([next, down, pointer('pointermove', 200), pointer('pointerup', 200), wait(500)]);
    expect(viewer().querySelector('[data-pp-v-page]')?.textContent).toBe('3 / 8');
  });

  it('다 미끄러지면 전환 효과를 남기지 않는다', async () => {
    await swiped([next, wait(150), wait(150)]);
    expect(picture().style.transition).toBe('');
    await swiped([down, pointer('pointermove', 360), pointer('pointerdown', 300, 100, { pointerId: 2, isPrimary: false })]);
    expect([picture().style.transition, picture().style.transform]).toEqual(['', '']);
  });

  it('키운 채로는 바로 넘긴다', async () => {
    const seen = await swiped([click('[data-pp-v-big]'), next]);
    expect(changed(seen)[2]).toBe(true);
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/2.png');
    await swiped([click('[data-pp-v-big]'), key('ArrowLeft'), () => api().step(-1)]);
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/1.png');
  });

  it('화살표 키로 넘기고 끝에서는 멈춘다', async () => {
    const seen = await swiped([key('ArrowRight'), wait(150), key('ArrowLeft'), wait(150), key('ArrowLeft'), key('a')]);
    expect(seen.log).toContainEqual(['reached', 'keydown', true]);
    expect(seen.log[seen.log.length - 1]).toEqual(['reached', 'keydown', false]);
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/1.png');
  });

  it('글을 적거나 다른 창이 떠 있거나 Ctrl 과 함께 누르면 넘기지 않는다', async () => {
    const typing: Step = () => { viewer().insertAdjacentHTML('beforeend', '<input id="memo">'); key('ArrowRight', '#memo')(); };
    const withCtrl = fire(() => document.body, () => new KeyboardEvent('keydown', { key: 'ArrowRight', ctrlKey: true, bubbles: true, cancelable: true }));
    const modalOpen: Step = () => { need<HTMLElement>(document, '[data-pp-modal]').hidden = false; key('ArrowRight')(); need<HTMLElement>(document, '[data-pp-modal]').hidden = true; };
    const dialogOpen: Step = () => {
      const box = need<HTMLElement>(document, '[data-pp-insp-up]');
      Object.defineProperty(box, 'offsetParent', { value: document.body });
      box.hidden = false;
      key('ArrowRight')();
    };
    const seen = await swiped([typing, withCtrl, modalOpen, dialogOpen, wait(200)]);
    expect(seen.log.filter(([kind, type, stopped]) => kind === 'reached' && type === 'keydown' && stopped)).toEqual([]);
    expect(picture().getAttribute('src')).toContain('orders/2/drawing/1.png');
  });

  it('닫혀 있으면 아무 일도 없다', async () => {
    const seen = await swiped([click('[data-pp-v-close]'), key('ArrowRight'), () => api().step(1), wait(200)]);
    expect(changed(seen).slice(2)).toEqual([false, false, false]);
  });

  it('넘기는 사이에 닫으면 그림을 제자리에 둔다', async () => {
    await swiped([next, click('[data-pp-v-close]'), wait(200)]);
    expect(picture().style.transform).toBe('');
    expect(viewer().hidden).toBe(true);
  });
});

describe('다음 장 그림', () => {
  it('다른 손님으로 넘어가면 이름을 띄우고, 뜰 때까지 앞 그림을 감춘다', async () => {
    const seen = await swiped([next, wait(150), loaded, next, wait(150), fire(picture, () => new Event('error'))], { nth: 1 });
    expect(seen.shots[3]?.[1].html).toContain('is-wait');
    expect(need(document, '[data-pp-v-flash]').textContent).toMatch(/#1$/);
    expect(picture().classList.contains('is-wait')).toBe(false);
  });

  it('앞뒤 장을 미리 받고, 받아 둔 것은 다시 받지 않는다', async () => {
    const asked: string[] = [];
    const before = (): void => {
      asked.push('|');
      vi.stubGlobal('Image', class {
        onload: (() => void) | null = null;
        onerror: (() => void) | null = null;
        set src(value: string) {
          asked.push(value.slice(-13));
          if (value) queueMicrotask(() => (value.includes('orders/1/drawing/2') ? this.onerror?.() : this.onload?.()));
        }
        decode(): Promise<void> { return Promise.reject(new Error('못 받음')); }
      });
    };
    await swiped([loaded, next, wait(150), loaded, next, wait(150), loaded, back, wait(150), loaded, click('[data-pp-v-close]'), loaded], { before, nth: 1 });
    const [, old, now] = asked.join(' ').split('|');
    expect(now).toBe(old?.replace(/ $/, ''));
    expect(asked.length).toBeGreaterThan(8);
  });
});

describe('넘기는 차례', () => {
  it('날짜로 거른 장은 빼고, 담아 간 장은 있던 자리에 끼운다', async () => {
    const pane = (): Element => need(document, '[data-pp-pane]');
    const seen: string[][] = [];
    const list: Step = () => { seen.push(api().list(pane()).map((card) => card.dataset.key?.replace(/\D+/g, '') ?? '')); };
    const steps: Step[] = [
      list, () => { cardOf('1/1').classList.add('fpf-off'); }, list,
      () => { seen.push([String(api().leaveTo(cardOf('2/2'), pane())), String(api().leaveTo(cardOf('3/1'), pane())), String(api().leaveTo(cardOf('29/1'), null))]); }, list,
      () => { need(document, '[data-pp-awaybox]').remove(); seen.push([String(api().leaveTo(cardOf('29/1'), pane()))]); },
    ];
    await swiped(steps);
    const half = seen.length / 2;
    expect(seen.slice(half)).toEqual(seen.slice(0, half));
    expect(seen.slice(half)).toEqual([
      ['21', '22', '11', '12', '13', '31', '291', '292'], ['21', '22', '12', '13', '31', '291', '292'], ['true', 'true', 'false'],
      ['21', '22', '12', '13', '31', '291', '292'], ['false'],
    ]);
  });

  it('같은 장이 두 번 있으면 지금 보는 손님의 장을 한 번만 센다', async () => {
    const before = (): void => { cardOf('1/3').after(cardOf('1/1').cloneNode(true)); };
    const counts: number[][] = [];
    const list = (): HTMLElement[] => api().list(need(document, '[data-pp-pane]'));
    await swiped([() => { counts.push([list().length, api().sheets(list(), 2).length, api().sheets(list(), 5).map(({ i }) => i).indexOf(5)]); }], { nth: 2, before });
    expect(counts).toEqual([[9, 3, 0], [9, 3, 0]]);
  });
});

describe('화면', () => {
  it.each(['board-english', 'board-lead', 'board-viewer', 'mine-cutter'])('%s 도 같다', async (page) => {
    const seen = await swiped([next, wait(150), loaded, back, wait(150)], { page });
    expect(changed(seen)[0]).toBe(true);
  });

  it('다른 화면으로 떠나면 화살표 키를 더 듣지 않고, 넘기던 것도 그만둔다', async () => {
    const leave: Step = () => {
      need(document, '[data-foms-prod-home]').remove();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
    };
    const seen = await play('new', {
      page: 'board-inspector', swap: { 'parts-swipe': SWIPE }, answers: [],
      steps: [click('[data-pp-card] [data-pp-open]'), next, leave, key('ArrowRight'), wait(500)],
    });
    expect(seen.log).toContainEqual(['reached', 'keydown', false]);
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
    expect(changed(seen)[4]).toBe(false);
  });
});

describe('큰 그림이 뜨기 전', () => {
  const big = (): void => {
    document.querySelectorAll('[data-pp-card]').forEach((card) => {
      const open = card.querySelector('[data-pp-open]');
      if (!open) return;
      card.setAttribute('data-big-url', `/big/${card.getAttribute('data-key')}`);
      if (!card.querySelector('img.pp-thumb')) open.innerHTML = '<img class="pp-thumb" src="/small.jpg">';
    });
  };
  const behind = (): string => stage().style.backgroundImage;

  it('그 장의 작은 그림을 먼저 보이고, 큰 그림이 뜨면 치운다', async () => {
    const seen = await swiped([next, wait(150), loaded], { before: big });
    expect(seen.shots[3]?.[0].html ?? '').toContain('background-image');
    expect(behind()).toBe('');
  });

  it('그림을 못 받으면 치운다', async () => {
    await swiped([fire(picture, () => new Event('error'))], { before: big });
    expect(behind()).toBe('');
  });
});
