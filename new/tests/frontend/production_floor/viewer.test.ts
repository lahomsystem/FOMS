/** 도면 카드를 보는 쪽(칸 단추 · 크게 보기)을 옛 `parts-viewer` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { type Scene, type Step, changed, click, fire, key, same } from './home-screen';

const VIEWER = { 'parts-viewer': () => import('../../../frontend/production_floor/board/viewer').then((module) => module.startViewer()) };

const look = (steps: Step[], more: Partial<Scene> = {}) => same({ page: 'board-lead', swap: VIEWER, answers: [], steps, ...more });
const open = (nth = 0): Step => click('[data-pp-open]', nth);
const tab = (view: string): Step => click(`[data-pp-view="${view}"]`);
/** 장이 미끄러져 바뀔 때까지 기다린다. */
const turn = (by: 1 | -1): Step => async () => {
  click(`[data-pp-v-step="${by}"]`)();
  await vi.advanceTimersByTimeAsync(500);
};
const next = turn(1);
const close = click('[data-pp-v-close]');
const text = (selector: string): string => (need(document, selector).textContent ?? '').replace(/\s+/g, ' ').trim();
const card = (nth: number): HTMLElement => document.querySelectorAll<HTMLElement>('[data-pp-card]')[nth] as HTMLElement;
const picture = (): HTMLImageElement => need(document, '[data-pp-v-img]');
const viewer = (): HTMLElement => need(document, '[data-pp-viewer]');
const update = fire(() => document, () => new CustomEvent('foms:part-card-updated'));
const failed = (): Event => new Event('error');

describe('칸 단추', () => {
  it('누른 칸의 카드만 보이고 단추에 표시한다', async () => {
    expect(changed(await look([tab('need'), tab('done'), tab('all')]))).toEqual([true, true, true]);
    expect(need(document, '[data-pp-view="all"]').getAttribute('aria-pressed')).toBe('true');
  });

  const emptyOut = (): void => {
    document.querySelectorAll('[data-pp-card]').forEach((node) => { node.setAttribute('data-in-need', '0'); node.setAttribute('data-in-done', '0'); });
  };

  it.each(['board-lead', 'board-cutter'])('%s 에서 완료한 도면이 없으면 그렇다고 알린다', async (page) => {
    await look([tab('done')], { page, before: emptyOut });
    expect(text('[data-pp-empty]')).toBe('완료한 도면이 없어요.');
  });

  it('작업할 도면이 없으면 그 칸 단추의 이름으로 알린다', async () => {
    await look([tab('need')], { before: emptyOut });
    expect(text('[data-pp-empty]')).toMatch(/ 도면이 없어요\.$/);
    expect(need(document, '[data-pp-empty]').hidden).toBe(false);
  });

  it('칸 이름을 읽을 수 없으면 작업 중이라고 한다', async () => {
    await look([tab('need')], { before: () => {
      need(document, '[data-pp-view="need"]').textContent = '';
      emptyOut();
    } });
    expect(text('[data-pp-empty]')).toBe('작업 중 도면이 없어요.');
  });
});

describe('크게 보기', () => {
  it('열고 넘기고 닫으면 연 단추로 초점이 돌아간다', async () => {
    const seen = await look([open(1), next, turn(-1), close, close]);
    expect(changed(seen)).toEqual([true, true, true, true, false]);
    expect(seen.shots[1]?.[1].focus).toContain('data-pp-v-close');
    expect(seen.shots[4]?.[1].focus).toContain('data-pp-open');
    expect(picture().hasAttribute('src')).toBe(false);
  });

  it('고객과 품목 · 출고일 · 몇째 장인지 보인다', async () => {
    await look([open(1)]);
    expect(text('[data-pp-v-sub]')).toMatch(/ 출고$/);
    expect(text('[data-pp-v-page]')).toBe('2 / 8');
  });

  it('첫 장과 끝 장에서는 더 넘기지 않는다', async () => {
    expect(changed(await look([open(0), turn(-1), open(7), next]))).toEqual([true, false, true, false]);
  });

  it('머리 줄에서 같은 고객의 다른 장으로 간다', async () => {
    const seen = await look([open(1), click('[data-pp-sheet]:not([aria-pressed="true"])')]);
    expect(changed(seen)).toEqual([true, true]);
  });

  it('여러 날을 묶은 판에는 출고를 붙이지 않는다', async () => {
    await look([open(1)], { before: () => need(document, '[data-pp-pane]').setAttribute('data-pp-pane', 'late') });
    expect(text('[data-pp-v-sub]')).not.toContain('출고');
  });

  it('판 이름이 없으면 품목만 보인다', async () => {
    await look([open(1)], { before: () => { need(document, '.pp-head .fph-pane__h').textContent = ''; } });
    expect(text('[data-pp-v-sub]')).toBe((need(card(1), '.pp-item').textContent ?? '').replace(/\s+/g, ' ').trim());
  });

  it('영어 화면에서는 이름과 품목을 옮기지 않게 표시한다', async () => {
    await look([open(1), next, close], { page: 'board-english' });
    expect(viewer().querySelector('[data-pp-v-sub] span')).not.toBeNull();
  });

  it.each(['board-cutter', 'board-assembler', 'board-inspector', 'board-viewer', 'crew-lead', 'mine-cutter'])('%s 화면의 모든 장이 같다', async (page) => {
    const count = page === 'mine-cutter' ? 2 : 6;
    const seen = await look(Array.from({ length: count }, (_, nth) => open(nth)), { page });
    expect(changed(seen).every(Boolean)).toBe(true);
  });

  it('도면 수정을 요청할 수 있는 장에서만 요청 단추가 보인다', async () => {
    const seen = await look([open(0), open(1), open(2)], { before: () => {
      document.querySelectorAll('[data-pp-req]').forEach((node) => node.remove());
      card(0).insertAdjacentHTML('beforeend', '<i data-pp-req></i>');
      card(1).insertAdjacentHTML('beforeend', '<i data-pp-req hidden></i>');
    } });
    expect(seen.shots.length).toBe(4);
    expect(need(document, '[data-pp-v-req]').hidden).toBe(true);
  });

  it('창 밖을 눌러서는 창 단추가 눌리지 않는다', async () => {
    const seen = await look([open(0), click('.pp-head'), click('[data-pp-v-title]')]);
    expect(changed(seen)).toEqual([true, false, false]);
  });
});

describe('크게 보기의 단추', () => {
  const lines = (nth: number, more: Partial<Scene> = {}) => look([open(nth)], more);

  it('완료한 장은 누가 했는지 단추 앞에 적는다', async () => {
    await lines(5);
    expect(text('[data-pp-v-act]')).toContain('시험재단');
    expect(viewer().querySelectorAll('[data-pp-v-act] [data-pp-proxy]').length).toBeGreaterThan(0);
  });

  it('작업할 도면 칸에서는 완료한 사람을 적지 않는다', async () => {
    await look([tab('need'), open(5)]);
    expect(viewer().querySelector('[data-pp-v-act] .pp-undo-row')).toBeNull();
  });

  it('기본으로 맡은 재단 장은 그 사람을 적고, 다른 파트는 적지 않는다', async () => {
    const basic = (part: string) => ({ before: () => {
      card(4).setAttribute('data-state', 'basic');
      card(4).setAttribute('data-part', part);
      need(card(4), '[data-pp-actbox]').insertAdjacentHTML('afterbegin', '<span class="pp-held">기본 시험재단</span>');
    } });
    await lines(4, basic('cut'));
    expect(text('[data-pp-v-act]')).toContain('기본 시험재단');
    await lines(4, basic('assemble'));
    expect(text('[data-pp-v-act]')).not.toContain('기본 시험재단');
  });

  it('누를 것이 없으면 딱지를 보인다', async () => {
    await lines(0, { before: () => { need(card(0), '[data-pp-actbox]').innerHTML = '<i class="fph-wi pp-only-need">가</i><i class="fph-wi">나</i>'; } });
    expect(text('[data-pp-v-act]')).toBe('나');
  });

  it('카드의 단추를 대신 누른다', async () => {
    const seen = await look([open(5), click('[data-pp-v-act] [data-pp-proxy]'), key('Escape'), key('Escape')]);
    expect(changed(seen)).toEqual([true, true, true, true]);
    expect(viewer().hidden).toBe(true);
  });
});

describe('Escape', () => {
  it('크게 보기를 닫고, 다른 글쇠에는 그대로 있는다', async () => {
    expect(changed(await look([open(0), key('a'), key('Escape'), key('Escape')]))).toEqual([true, false, true, false]);
  });

  it('확인 창이 열려 있으면 크게 보기는 남는다', async () => {
    await look([open(0), () => { need(document, '[data-pp-modal]').hidden = false; }, key('Escape')]);
    expect(viewer().hidden).toBe(false);
  });
});

describe('그림', () => {
  it('못 받으면 그 자리에 글을 보이고, 다른 장으로 넘기면 되살린다', async () => {
    const seen = await look([open(0), fire(picture, failed), fire(picture, failed), next]);
    expect(changed(seen)).toEqual([true, true, false, true]);
    expect(seen.shots[2]?.[1].html).toContain('그림을 못 불러왔어요');
    expect(viewer().querySelector('.pp-broken')).toBeNull();
  });

  it('카드의 작은 그림도 못 받으면 글을 보이고, 다른 그림은 보지 않는다', async () => {
    const seen = await look([
      fire(() => need(document, 'img.pp-thumb'), failed),
      fire(() => need(document, '.stray'), failed),
      fire(() => need(document, '[data-pp-grid]'), failed),
    ], { before: () => {
      Object.defineProperty(need(document, 'img.pp-thumb'), 'complete', { value: false });
      need(document, '[data-pp-grid]').insertAdjacentHTML('beforeend', '<img class="stray" src="/x.png">');
    } });
    expect(changed(seen)).toEqual([true, false, false]);
  });

  it('주소가 없는 그림은 그대로 둔다', async () => {
    expect(changed(await look([fire(picture, failed)]))).toEqual([false]);
  });

  it('스크립트가 돌기 전에 실패한 작은 그림에도 글을 보인다', async () => {
    await look([], { before: () => {
      const [broken, fine] = document.querySelectorAll('img.pp-thumb');
      for (const [img, width] of [[broken, 0], [fine, 90]] as const) {
        Object.defineProperty(img, 'complete', { value: true });
        Object.defineProperty(img, 'naturalWidth', { value: width });
      }
    } });
    expect(card(0).querySelector('.pp-broken')).not.toBeNull();
    expect(card(1).querySelector('.pp-broken')).toBeNull();
  });

  it('그림이 아닌 파일은 새 창으로 열고, 그림은 열지 않는다', async () => {
    const seen = await look([open(0), click('[data-pp-v-zoom]'), next, click('[data-pp-v-zoom]')], { before: (log) => {
      card(1).querySelectorAll('[data-pp-open]').forEach((node) => node.removeAttribute('data-pp-open'));
      vi.stubGlobal('open', (...all: unknown[]) => { log.push(['open', ...all]); });
    } });
    expect(seen.log.filter(([kind]) => kind === 'open')).toEqual([['open', card(1).getAttribute('data-view-url'), '_blank', 'noopener']]);
    expect(need(document, '[data-pp-v-zoom]').getAttribute('aria-label')).toBe('파일 열기');
  });
});

describe('카드가 바뀔 때', () => {
  it('화면을 떠난 뒤에는 아무 일도 하지 않는다', async () => {
    const seen = await look([open(0), () => { need(document, '[data-foms-prod-home]').remove(); }, update, key('Escape')]);
    expect(changed(seen)).toEqual([true, true, false, false]);
  });

  it('열려 있는 크게 보기를 다시 그린다', async () => {
    const seen = await look([update, open(0), () => { need(card(0), '.pp-item').textContent = '새 품목'; }, update]);
    expect(changed(seen)[0]).toBe(false);
    expect(text('[data-pp-v-sub]')).toContain('새 품목');
  });

  it('다른 스크립트가 쓰는 이름을 그대로 내놓는다', async () => {
    const report = (log: unknown[][]): void => { Object.assign(window, { tell: () => {
      const { FomsPartsBoard: board } = window as unknown as { FomsPartsBoard: import('../../../frontend/production_floor/lib/links').Board };
      const pane = board.paneOf(card(0));
      const { list, index } = board.at();
      log.push(['board', pane && board.cardsOf(pane).length, board.srcOf(card(0)), list.length, index, board.current()?.dataset.key ?? null]);
    } }); };
    const tell: Step = () => { (window as unknown as { tell: () => void }).tell(); };
    const seen = await look([tell, open(1), tell, close, tell], { before: report });
    expect(seen.log.filter(([kind]) => kind === 'board').length).toBe(3);
  });
});
