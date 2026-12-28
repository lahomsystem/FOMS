import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import oldText from '../../../static/js/foms/tablet-side-sheet.js?raw';
import { clearPage, load, page, watchListeners, type Which } from './parts_player';

let log: unknown[] = [];
let wide = true;
let marker = ' ready ';
let changes: (() => void)[] = [];

const CATALOG = JSON.stringify([{ code: 'A', label: '접수' }, { code: 'B', label: '<실측>' }, { code: 'C' }]).replace(/"/g, '&quot;');

const orders = (first: string, second: string): string => `
  <div class="erp-dashboard-orders" data-foms-stage-catalog="${CATALOG}">
    <div class="foms-tablet-workqueue-wrap"><table><tbody>
      <tr class="erp-main-row" data-order-id="${first}" data-stage="B" id="q1"><td id="q1-cell">홍길동</td><td><button id="q1-button">단추</button></td></tr>
      <tr class="erp-main-row" data-order-id="${second}" data-stage="Z" data-foms-sheet-url=" /own/${second} " id="q2"><td>김철수</td></tr>
    </tbody></table></div>
    <table id="erp-grid"><tbody><tr class="erp-main-row" data-order-id="7" id="g1"><td>이영희</td></tr></tbody></table>
  </div>`;

const OTHERS = `
  <div data-foms-stage-catalog="${CATALOG}">
    <table class="foms-completion-grid"><tbody><tr data-order-id="3" role="button" tabindex="0" id="done" data-stage="C"><td id="done-cell">완료</td>
      <td><span class="form-check" id="check">확인</span></td></tr></tbody></table>
    <div class="erp-as-dashboard"><div class="erp-pro-table-wrapper"><table><tbody><tr data-order-id="4" id="as" data-stage="A"><td><a id="as-link" href="#x">상세</a></td><td id="as-cell">AS</td></tr></tbody></table></div></div>
    <div class="erp-history-mobile-shell"><table><tbody><tr class="history-main-row" data-order-id="5" id="history"><td><i role="button" id="chevron">펼침</i></td></tr></tbody></table></div>
    <a class="foms-drawing-gallery-card" data-order-id="6 / 가" id="card" href="#c" data-foms-sheet-url="   "><img id="thumb" data-foms-drawing-viewer><span id="card-name">도면</span></a>
    <table id="shipment-dashboard-table"><tbody><tr data-order-id="8" id="ship"><td>출고</td></tr></tbody></table>
    <table id="erp-grid"><tbody><tr class="erp-main-row" data-order-id="" id="no-id"><td>빈 번호</td></tr></tbody></table>
    <input id="outside">
  </div>`;

const describeFocus = (): string => {
  const node = document.activeElement;
  return node ? `${node.tagName}#${node.id}.${node.className}` : '';
};

const shot = (name: string): void => {
  log.push({ name, body: document.body.innerHTML, classes: document.body.className, focus: describeFocus() });
};

function click(id: string): void {
  const event = new MouseEvent('click', { bubbles: true, cancelable: true });
  let stopped = false;
  document.addEventListener('click', (seen) => { stopped = seen.defaultPrevented; seen.preventDefault(); }, { once: true });
  document.getElementById(id)?.dispatchEvent(event);
  log.push([`${id} 누름`, stopped]);
}

const press = (key: string): void => {
  document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
};
const closeButton = (): void => {
  document.querySelector<HTMLElement>('.foms-tablet-sheet__close')?.click();
};
const swap = (name: string, screen: string): void => {
  const main = document.getElementById('main') as HTMLElement;
  main.innerHTML = screen;
  document.dispatchEvent(new Event(name));
};
const turn = (value: boolean): void => {
  wide = value;
  for (const heard of changes) heard();
};
const frames = (count = 1): void => {
  vi.advanceTimersByTime(20 * count);
};

function start(screen: string): void {
  document.body.innerHTML = `<div id="main">${screen}</div>`;
  vi.stubGlobal('matchMedia', (query: string) => {
    log.push(['화면 조건', query]);
    return {
      get matches() { return wide; },
      addEventListener: (_name: string, heard: () => void) => changes.push(heard),
    };
  });
  vi.spyOn(window, 'getComputedStyle').mockImplementation(() => ({ getPropertyValue: () => marker }) as unknown as CSSStyleDeclaration);
  vi.spyOn(console, 'warn').mockImplementation((text: string) => { log.push(['경고', text]); });
  vi.spyOn(console, 'error').mockImplementation((text: string) => { log.push(['오류', text]); });
  page.FomsFragmentLoader = {
    load: (box: Element, url: string, options: unknown) => {
      log.push(['받기', box.className, url, options]);
      box.textContent = url;
    },
  };
}

async function both(scene: () => void, screen: string, before: () => void = () => {}): Promise<unknown[]> {
  const run = async (which: Which): Promise<unknown[]> => {
    log = [];
    wide = true;
    marker = ' ready ';
    changes = [];
    watchListeners();
    start(screen);
    before();
    await load(which, oldText, () => import('../../../frontend/frame/pieces/side-sheet'));
    shot('처음');
    scene();
    frames();
    shot('끝');
    clearPage();
    return log;
  };
  const old = await run('old');
  expect(await run('new')).toEqual(old);
  return old;
}

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  clearPage();
  vi.useRealTimers();
});

describe('옆 서랍이 옛것과 같다', () => {
  test('줄과 카드를 누르면 열고, 줄 안의 단추와 링크는 그대로 둔다', async () => {
    const seen = await both(() => {
      for (const id of ['as-link', 'as-cell', 'chevron', 'history', 'check', 'done-cell', 'done', 'thumb', 'card-name', 'card', 'ship', 'no-id', 'outside', 'main']) {
        click(id);
        frames();
        shot(id);
      }
    }, OTHERS);
    expect(seen).toContainEqual(['ship 누름', true]);
  });

  test('Esc 와 닫기 단추로 닫고, 밀려 나간 뒤에 감추고, 포커스를 돌려준다', async () => {
    await both(() => {
      press('Escape');
      for (const shut of [() => press('Escape'), closeButton]) {
        document.getElementById('outside')?.focus();
        click('as-cell');
        frames();
        click('ship');
        press('Enter');
        frames();
        shot('열림');
        shut();
        shot('닫는 중');
        vi.advanceTimersByTime(359);
        shot('직전');
        vi.advanceTimersByTime(1);
        shot('닫힘');
        press('Escape');
        shot('다시 닫기');
      }
    }, OTHERS);
  });

  test('닫히는 중에 다른 줄을 누르면 그대로 열린다. 바깥을 누르거나 화면이 바뀌어도 열려 있다', async () => {
    await both(() => {
      click('as-cell');
      frames();
      press('Escape');
      click('ship');
      vi.advanceTimersByTime(500);
      shot('다시 열림');
      click('outside');
      window.dispatchEvent(new PopStateEvent('popstate'));
      window.dispatchEvent(new Event('resize'));
      swap('foms:main-content-swapped', OTHERS);
      shot('갈아 끼움');
    }, OTHERS);
  });

  test('화면 조건에서 벗어나면 닫고, 조건 밖에서는 줄을 눌러도 아무 일도 없다', async () => {
    await both(() => {
      click('as-cell');
      frames();
      turn(false);
      vi.advanceTimersByTime(400);
      shot('벗어남');
      click('ship');
      turn(true);
      click('ship');
    }, OTHERS);
  });

  test('CSS 표식이 없으면 움직이지 않는다', async () => {
    const seen = await both(() => {
      click('q1-cell');
      frames(30);
      click('q2');
    }, orders('1', '2'), () => { marker = ''; });
    expect(seen).toContainEqual(['q1-cell 누름', false]);
  });

  test.each([5, 19, 20, 25])('CSS 가 %i번 그린 뒤에 먹으면 그때까지 기다려 펴 둔다', async (late) => {
    await both(() => {
      for (let i = 0; i < late; i += 1) vi.advanceTimersToNextFrame();
      marker = 'ready';
      frames(30);
    }, orders('1', '2'), () => { marker = ''; });
  });

  test('주문 현황에서는 펴 두고, 닫히지 않으며, 다른 화면에 가면 거둔다', async () => {
    const seen = await both(() => {
      frames();
      press('Escape');
      closeButton();
      shot('닫기 눌러도 그대로');
      click('q2');
      frames();
      shot('둘째 줄');
      click('q1-button');
      document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
      shot('같은 화면에서 다시 알림');
      swap('foms:main-content-swapped', orders('11', '12'));
      frames();
      shot('새 목록');
      swap('foms:erp-shell-fragment-swapped', OTHERS);
      frames();
      shot('다른 화면');
      click('as-cell');
      frames();
      swap('foms:main-content-swapped', orders('21', '22'));
      frames();
      shot('돌아옴');
      turn(false);
      shot('세로');
      turn(true);
      frames();
      shot('다시 가로');
    }, orders('1', '2'));
    expect(seen.filter((line) => Array.isArray(line) && line[0] === '받기').length).toBeGreaterThan(4);
  });

  test('PC 표만 있으면 그 첫 줄을 고르고, 줄이 없으면 빈 채로 둔다', async () => {
    const only = '<div class="erp-dashboard-orders"><table id="erp-grid"><tbody><tr class="erp-main-row" data-order-id="7"><td>7</td></tr></tbody></table></div>';
    await both(() => {
      swap('foms:main-content-swapped', '<div class="erp-dashboard-orders"></div>');
    }, only);
    await both(() => {}, '<div class="erp-dashboard-orders"></div>');
  });

  test.each(['', 'not json', '[]', '{}'])('단계 목록이 %j 이면 단계 줄을 감춘다', async (catalog) => {
    await both(() => {
      click('as-cell');
    }, OTHERS.replace(CATALOG, catalog));
  });

  test('내용을 받는 코드가 없으면 오류만 남긴다', async () => {
    const seen = await both(() => {
      click('as-cell');
    }, OTHERS, () => { delete page.FomsFragmentLoader; });
    expect(seen.some((line) => Array.isArray(line) && line[0] === '오류')).toBe(true);
  });

  test('이미 달렸다는 표시가 있으면 아무것도 달지 않는다', async () => {
    const seen = await both(() => {
      click('as-cell');
    }, OTHERS, () => { page.__FOMS_TABLET_SHEET_BOUND = true; });
    expect(seen).toContainEqual(['as-cell 누름', false]);
  });
});
