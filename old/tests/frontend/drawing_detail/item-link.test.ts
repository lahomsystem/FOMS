/** 전달 창의 '어느 제품 도면인가요?'. 옛 스크립트와 새 엔트리를 같은 창에서 눌러 남은 HTML 과 보낼 값을 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { need, textsOf } from '../support/screen';
import { dice, hung, pickOne, runOldFile, same, type Side } from './document';

const NAMES = ['FomsItemLink', 'FomsFixPicks', 'FomsWorkbenchFix', 'removeFileFromPreview'];

interface ItemLink {
  active(): boolean;
  render(isForced?: boolean): boolean;
  check(): boolean;
  links(created?: unknown, originals?: unknown): Record<string, string[]> | undefined;
}

const itemLink = (): ItemLink => hung.FomsItemLink as ItemLink;

const ITEMS = [{ ref: 'r1', name: '붙박이장', day: '12/28(월)' }, { ref: 'r2', name: '신발장', day: '12/28(월)' }, { ref: 'r3', name: '거실장', day: '12/30(수)' }];
const DRAWINGS = [{ key: 'd/a.png', filename: '거실.png', sheet_id: 's1' }, { key: 'd/b.pdf' }, { key: 'd/c.PNG', filename: '' }, null, { filename: '열쇠 없음' }];
const CONFIG = { item_link: { items: ITEMS, files: { 'd/a.png': ['r1'], 'd/b.pdf': [] } }, drawing_files: DRAWINGS, drawing_status: 'TRANSFERRED' };

const box = (className: string, value: string): string => `<input type="checkbox" class="${className}" value="${value}">`;
const MODAL = `<div id="dwTransferModal">
  <select id="dw-transfer-mode"><option></option>${['APPEND', 'REPLACE', 'REPLACE_ALL', 'KEEP'].map((name) => `<option>${name}</option>`).join('')}</select>
  <input type="file" id="dw-transfer-files" multiple><div id="dw-transfer-preview"></div>
  <div id="dw-transfer-target-cards">${['d/a.png', 'd/b.pdf', 'd/c.PNG'].map((key) => box('drawing-target-checkbox', key)).join('')}</div>
  <div id="dw-transfer-pending-cards">${box('dw-pending-checkbox', 's1')}</div>
  <div data-dip-current hidden><div data-dip-current-rows></div></div></div>`;

interface Dialog {
  log: unknown[];
  /** 창을 연다. */
  open(): void;
  mode(value: string): void;
  files(...files: File[]): void;
  /** 바꿀 도면이나 함께 보낼 시트를 고르거나 푼다. */
  tick(value: string): void;
  /** `scope` 안에서 글이 맞는 단추를 누른다. */
  chip(scope: string, row: number, text: string): void;
  look(name: string): void;
}

const UPLOADS = '#dw-transfer-preview';
const CURRENT = '[data-dip-current-rows]';
const file = (name: string, size = 1): File => new File(['x'.repeat(size)], name, { lastModified: 5 });

async function start(side: Side): Promise<void> {
  if (side === '옛') { runOldFile('drawing/drawing-item-link'); return; }
  vi.resetModules();
  await import('../../../frontend/drawing_detail/cards/item-link-main');
}

function serveAddresses(log: unknown[]): void {
  let count = 0;
  URL.createObjectURL = () => { count += 1; return `blob:${count}`; };
  URL.revokeObjectURL = (url) => { log.push(['놓아준다', url]); };
  Element.prototype.scrollIntoView = function scroll(this: Element, options) { log.push(['옮긴다', this.querySelector('.dip-name')?.textContent, options]); };
  hung.removeFileFromPreview = (button: Element, ...ids: string[]) => { log.push(['뺀다', button.getAttribute('data-file-index'), ...ids]); };
}

function openDialog(log: unknown[], config: unknown): Dialog {
  serveAddresses(log);
  document.body.innerHTML = `<script type="application/json" id="erp-drawing-workbench-config">${typeof config === 'string' ? config : JSON.stringify(config)}</script>${MODAL}`;
  const tellChange = (element: Element): void => {
    element.dispatchEvent(new Event('change', { bubbles: true }));
    vi.runAllTimers();
  };
  return {
    log,
    open: () => {
      need(document, '#dwTransferModal').dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
      vi.runAllTimers();
    },
    mode: (value) => {
      const select = need<HTMLSelectElement>(document, '#dw-transfer-mode');
      select.value = value;
      tellChange(select);
    },
    files: (...files) => {
      const input = need(document, '#dw-transfer-files');
      Object.defineProperty(input, 'files', { value: files, configurable: true });
      tellChange(input);
    },
    tick: (value) => {
      const checkbox = need<HTMLInputElement>(document, `input[value="${value}"]`);
      checkbox.checked = !checkbox.checked;
      tellChange(checkbox);
    },
    chip: (scope, row, text) => {
      const buttons = document.querySelectorAll(`${scope} .dip-row`)[row]?.querySelectorAll('button');
      const found = [...buttons ?? []].find((button) => (button.textContent + (button.getAttribute('aria-label') ?? '')).includes(text));
      if (!found) throw new Error(`${row}째 줄에 ${text} 단추가 없습니다.`);
      found.click();
      vi.runAllTimers();
    },
    look: (name) => { log.push([name, document.body.innerHTML]); },
  };
}

/** 창 장면을 옛것과 새것으로 돌려 견준다. `read` 가 돌려준 값은 시험이 뜻을 확인할 때 쓴다. */
async function sameDialog<T>(scene: (dialog: Dialog) => T | Promise<T>, config: unknown = CONFIG): Promise<{ log: unknown[]; read: T }> {
  return same(NAMES, async (side) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    runOldFile('drawing/drawing-fix-picks');
    const log: unknown[] = [];
    const dialog = openDialog(log, config);
    await start(side);
    const read = await scene(dialog);
    dialog.look('끝');
    return { log, read };
  });
}

const names = (scope: string): string[] => textsOf(document, `${scope} .dip-name`);

describe('어느 제품 도면인지 묻기', () => {
  it.each([
    ['묻지 않는 주문', { ...CONFIG, item_link: null }],
    ['값이 빈 화면', 'null'],
    ['읽을 수 없는 값', '{'],
  ])('물을 것이 없으면 아무것도 하지 않는다: %s', async (_, config) => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.files(file('새.png'));
      const { active, render, check, links } = itemLink();
      return [active(), render(true), check(), links([{ key: 'n/1' }], [file('새.png')])];
    }, config);
    expect(read).toEqual([false, false, true, undefined]);
  });

  it('바꿀 도면 고르기가 실려 있지 않아도 아무것도 하지 않는다', async () => {
    const { read } = await sameDialog(() => {
      delete hung.FomsFixPicks;
      return itemLink().active();
    });
    expect(read).toBe(false);
  });

  it('올린 파일과 제품이 정해지지 않은 지금 도면을 묻고, 고른 것을 보낸다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('APPEND');
      dialog.files(file('새.png'), file('문서.pdf'), file('이름만'));
      dialog.look('처음');
      const asked = [names(UPLOADS), names(CURRENT)];
      dialog.chip(UPLOADS, 0, '신발장');
      dialog.chip(UPLOADS, 0, '거실장');
      dialog.chip(UPLOADS, 0, '신발장');
      dialog.chip(CURRENT, 0, '붙박이장');
      dialog.look('고른 뒤');
      return [...asked, itemLink().links([{ key: 'n/1' }, null, { key: 'n/3' }], [file('새.png'), file('문서.pdf'), file('이름만')])];
    });
    expect(read).toEqual([['새.png', '문서.pdf', '이름만'], ['b.pdf', 'c.PNG'], { 'n/1': ['r3'], 'n/3': [], 'd/b.pdf': ['r1'], 'd/c.PNG': [] }]);
  });

  it('고르지 않은 줄이 있으면 빨갛게 하고 첫 줄로 옮기며, 다 고르면 보낼 수 있다', async () => {
    const { read, log } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('REPLACE_ALL');
      dialog.files(file('하나.png'), file('둘.png'));
      dialog.chip(UPLOADS, 0, '신발장');
      const first = itemLink().check();
      dialog.look('빨간 줄');
      dialog.chip(UPLOADS, 1, '신발장');
      const second = itemLink().check();
      dialog.chip(UPLOADS, 0, '신발장');
      dialog.look('다시 빨간 줄');
      dialog.open();
      dialog.look('다시 연 창');
      return [first, second];
    });
    expect(read).toEqual([false, true]);
    expect(log).toContainEqual(['옮긴다', '둘.png', { block: 'center' }]);
  });

  it('바꾸는 도면의 제품이 하나면 이어받고, 다른 제품이면 바꾼다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('REPLACE');
      dialog.files(file('새.png'));
      const texts = (): string[] => textsOf(document, `${UPLOADS} .dip-ok, ${UPLOADS} .dip-ask`);
      const before = texts();
      dialog.tick('d/a.png');
      dialog.look('이어받음');
      const after = texts();
      const usual = itemLink().links([{ key: 'n/1' }], [file('새.png')]);
      dialog.chip(UPLOADS, 0, '다른 제품이면 바꾸기');
      dialog.look('바꾸기');
      dialog.chip(UPLOADS, 0, '거실장');
      return [before, after, usual, itemLink().links([{ key: 'n/1' }], [file('새.png')])];
    });
    expect(read).toEqual([['어느 제품 도면인가요?'], ['바꾸는 도면과 같은 제품: 붙박이장 · 시공 12/28(월)다른 제품이면 바꾸기'],
      { 'n/1': ['r1'], 'd/b.pdf': [], 'd/c.PNG': [] }, { 'n/1': ['r1', 'r3'], 'd/b.pdf': [], 'd/c.PNG': [] }]);
  });

  it('바꾸는 도면의 제품이 여럿이면 묻는다', async () => {
    const files = { 'd/a.png': ['r1'], 'd/b.pdf': ['r2'], 'd/c.PNG': ['r1', 'r1'] };
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('REPLACE');
      dialog.files(file('새.png'));
      const isAsked = (): boolean => document.querySelector(`${UPLOADS} .dip-ask`) !== null;
      dialog.tick('d/a.png');
      dialog.tick('d/c.PNG');
      const alike = isAsked();
      dialog.tick('d/b.pdf');
      return [alike, isAsked()];
    }, { ...CONFIG, item_link: { items: ITEMS, files } });
    expect(read).toEqual([false, true]);
  });

  it('생산으로 넘어간 주문은 파일마다 고른 도면에서 이어받는다', async () => {
    const { read } = await sameDialog((dialog) => {
      let isActive = true;
      hung.FomsWorkbenchFix = { active: () => isActive, picked: () => ['d/b.pdf', 'd/a.png', 'NEW'] };
      dialog.open();
      dialog.mode('APPEND');
      dialog.files(file('하나.png'), file('둘.png'), file('셋.png'), file('넷.png'));
      const links = itemLink().links(['1', '2', '3', '4'].map((key) => ({ key })), [1, 2, 3, 4].map(() => file('x')));
      isActive = false;
      return [links, itemLink().links([], [])];
    });
    expect(read).toEqual([{ 1: [], 2: ['r1'], 3: [], 4: [], 'd/c.PNG': [] }, { 'd/b.pdf': [], 'd/c.PNG': [] }]);
  });

  it('방식마다 남는 도면만 묻는다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      const asked: Record<string, string[]> = {};
      ['', 'APPEND', 'REPLACE', 'REPLACE_ALL', 'KEEP'].forEach((mode) => {
        dialog.mode(mode);
        dialog.look(mode);
        asked[mode] = names(CURRENT);
      });
      dialog.mode('REPLACE');
      dialog.tick('d/b.pdf');
      asked['b 를 바꿈'] = names(CURRENT);
      dialog.tick('s1');
      asked['시트를 함께 보냄'] = names(CURRENT);
      return asked;
    }, { ...CONFIG, item_link: { items: ITEMS, files: {} } });
    const all = ['거실.png', 'b.pdf', 'c.PNG'];
    expect(read).toEqual({ '': [], APPEND: all, REPLACE: all, REPLACE_ALL: [], KEEP: all, 'b 를 바꿈': ['거실.png', 'c.PNG'], '시트를 함께 보냄': ['c.PNG'] });
  });

  it.each([['RETURNED', []], ['TRANSFERRED', ['거실.png']]])('한 장뿐인 주문의 수정본은 그 장을 바꾸는 것으로 본다: %s', async (status, asked) => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('APPEND');
      return names(CURRENT);
    }, { ...CONFIG, drawing_status: status, drawing_files: DRAWINGS.slice(0, 1), item_link: { items: ITEMS, files: {} } });
    expect(read).toEqual(asked);
  });

  it('생산으로 넘어간 주문은 도면이 한 장뿐이어도 고른 도면만 바꾸는 것으로 본다', async () => {
    const { read } = await sameDialog((dialog) => {
      hung.FomsWorkbenchFix = { active: () => true, picked: () => ['NEW'] };
      dialog.open();
      dialog.mode('APPEND');
      return names(CURRENT);
    }, { ...CONFIG, drawing_status: 'RETURNED', drawing_files: DRAWINGS.slice(0, 1), item_link: { items: ITEMS, files: {} } });
    expect(read).toEqual(['거실.png']);
  });

  it('창에서 고른 지금 도면은 그사이 제품이 정해져도 그대로 둔다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('APPEND');
      dialog.chip(CURRENT, 0, '신발장');
      const files = { ...CONFIG.item_link.files, 'd/b.pdf': ['r1'], 'd/c.PNG': ['r1'] };
      need(document, '#erp-drawing-workbench-config').textContent = JSON.stringify({ ...CONFIG, item_link: { items: ITEMS, files } });
      return itemLink().links();
    });
    expect(read).toEqual({ 'd/b.pdf': ['r2'] });
  });

  it('창을 다시 열면 바꾸기를 누른 줄도 처음으로 돌아간다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('REPLACE');
      dialog.files(file('새.png'));
      dialog.tick('d/a.png');
      dialog.chip(UPLOADS, 0, '다른 제품이면 바꾸기');
      const isAsked = (): boolean => document.querySelector(`${UPLOADS} .dip-ask`) !== null;
      const pressed = isAsked();
      dialog.open();
      return [pressed, isAsked()];
    });
    expect(read).toEqual([true, false]);
  });

  it('뺀 파일의 미리 보기를 놓아주고, 기존 유지로 바꿔도 파일 칸은 그대로 둔다', async () => {
    const { log } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('APPEND');
      dialog.files(file('하나.png'), file('하나.png'), file('둘.jpg'));
      dialog.chip(UPLOADS, 1, '파일 빼기');
      dialog.files(file('하나.png'), file('둘.jpg'));
      dialog.mode('KEEP');
      dialog.look('기존 유지');
      dialog.mode('APPEND');
      dialog.files();
    });
    expect(log).toContainEqual(['뺀다', '1', 'dw-transfer-preview', 'dw-transfer-files']);
    expect((log as unknown[][]).filter(([name]) => name === '놓아준다').map(([, url]) => url)).toEqual(['blob:2', 'blob:1', 'blob:3']);
  });

  it('올리지 못한 파일이 빠졌으면 이름으로 짝을 찾고, 한 번 찾은 줄은 다시 쓰지 않는다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('REPLACE_ALL');
      const files = [file('같음.png'), file('못 올림.png'), file('같음.png', 2)];
      dialog.files(...files);
      dialog.chip(UPLOADS, 0, '붙박이장');
      dialog.chip(UPLOADS, 2, '거실장');
      const created = [{ key: '1', filename: '같음.png' }, { key: '2', filename: '같음.png' }];
      return [itemLink().links(created, files), itemLink().links([...created, null, { key: '9', filename: '없음' }], files), itemLink().links(null, null), itemLink().links()];
    });
    expect(read).toEqual([{ 1: ['r1'], 2: ['r3'] }, { 1: ['r1'], 2: ['r3'] }, {}, {}]);
  });

  it('다른 코드가 파일 칸을 비우면 다시 그리고, 모양이 같으면 그대로 둔다', async () => {
    const { read } = await sameDialog((dialog) => {
      dialog.open();
      dialog.mode('REPLACE_ALL');
      dialog.files(file('하나.png'));
      const preview = need(document, UPLOADS);
      const row = preview.firstElementChild;
      itemLink().render();
      const isKept = preview.firstElementChild === row;
      preview.innerHTML = '';
      itemLink().render();
      const isEmpty = preview.innerHTML === '';
      return [isKept, isEmpty, itemLink().render(true), preview.children.length];
    });
    expect(read).toEqual([true, true, true, 1]);
  });

  it('창 밖을 누르거나 다른 창을 열어서는 바뀌지 않는다', async () => {
    const { read } = await sameDialog((dialog) => {
      document.body.insertAdjacentHTML('beforeend', '<div id="other"></div>');
      dialog.open();
      dialog.mode('REPLACE_ALL');
      dialog.files(file('하나.png'));
      dialog.chip(UPLOADS, 0, '신발장');
      const other = need(document, '#other');
      other.dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
      need(document, UPLOADS).innerHTML = '';
      Object.defineProperty(need(document, '#dw-transfer-files'), 'files', { value: [file('하나.png'), file('둘.png')], configurable: true });
      other.click();
      vi.runAllTimers();
      return [need(document, UPLOADS).innerHTML, itemLink().links([{ key: '1' }], [file('하나.png')])];
    });
    expect(read).toEqual(['', { 1: ['r2'] }]);
  });

  it('다른 화면으로 갔다가 돌아와도 한 번만 움직이고, 창을 다시 열면 고른 것이 비워진다', async () => {
    const { read } = await same(NAMES, async (side) => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      runOldFile('drawing/drawing-fix-picks');
      const log: unknown[] = [];
      const first = openDialog(log, CONFIG);
      await start(side);
      const offered = itemLink();
      first.open();
      first.mode('APPEND');
      first.files(file('하나.png'));
      first.chip(UPLOADS, 0, '신발장');
      const again = openDialog(log, CONFIG);
      await start(side);
      again.mode('APPEND');
      again.files(file('하나.png'));
      again.look('창을 열기 전');
      again.open();
      again.look('창을 연 뒤');
      again.chip(UPLOADS, 0, '거실장');
      return { log, read: [itemLink() === offered, itemLink().links([{ key: '1' }], [file('하나.png')])] };
    });
    expect(read).toEqual([true, { 1: ['r3'], 'd/b.pdf': [], 'd/c.PNG': [] }]);
  });

  it.each([1, 2, 3, 4])('아무 차례로나 눌러도 옛것과 같다: %i', async (seed) => {
    await sameDialog((dialog) => {
      const roll = dice(seed);
      const pool = [file('하나.png'), file('하나.png'), file('둘.pdf'), file('셋.JPG', 3), file('넷')];
      const picks = ['d/a.png', 'd/b.pdf', 'd/c.PNG', 'NEW'];
      let picked: string[] | null = null;
      hung.FomsWorkbenchFix = { active: () => picked !== null, picked: () => picked };
      const acts = [
        () => dialog.mode(pickOne(roll, ['', 'APPEND', 'REPLACE', 'REPLACE', 'REPLACE_ALL', 'KEEP'])),
        () => dialog.files(...pool.filter(() => roll() > 0.4)),
        () => dialog.tick(pickOne(roll, ['d/a.png', 'd/b.pdf', 'd/c.PNG', 's1'])),
        () => { picked = roll() > 0.5 ? pool.map(() => pickOne(roll, picks)) : null; },
        () => { dialog.log.push(['검사', itemLink().check()]); },
        () => { if (roll() > 0.7) dialog.open(); },
        ...[1, 2, 3].map(() => () => {
          const buttons = [...document.querySelectorAll<HTMLElement>('.dip-row button')];
          if (buttons.length) pickOne(roll, buttons).click();
          vi.runAllTimers();
        }),
      ];
      for (let turn = 0; turn < 120; turn += 1) {
        pickOne(roll, acts)();
        const created = pool.filter(() => roll() > 0.3).map(({ name }, index) => ({ key: `n/${index}`, filename: name }));
        dialog.log.push(['보낼 값', JSON.stringify(itemLink().links(created, pool))]);
        if (turn % 5 === 0) dialog.look(`${turn}째`);
      }
    });
  });
});
