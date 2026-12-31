/** 전달 창의 '지금 도면'. 제품마다 시공일이 다른 주문에서 남는 도면의 제품을 묻는다. */
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { check, links, render, startItemLink } from '../../../frontend/drawing_detail/cards/item-link';
import { need, press, textsOf } from '../support/screen';
import { hung } from './document';

const ITEMS = [{ ref: 'r1', name: '붙박이장', day: '12/28(월)' }, { ref: 'r2', name: '신발장', day: '12/30(수)' }];
const DRAWINGS = [{ key: 'd/a.png', filename: '거실.png' }, { key: 'd/b.pdf' }, { key: 'd/c.PNG', filename: '' }, null, { filename: '열쇠 없음' }];
const ALL = ['거실.png', 'b.pdf', 'c.PNG'];
const CURRENT = '[data-dip-current]';

/** 비교 칸이 이번에 바꾼다고 한 지금 도면. */
let targets: string[] = [];

const modal = (): HTMLElement => need(document, '#dwTransferModal');
const asked = (): string[] => (need(document, CURRENT).hidden ? [] : textsOf(document, `${CURRENT} .dip-name`));
const redraw = (): void => { document.dispatchEvent(new Event('foms:transfer-compare')); };
const chip = (key: string, ref: string): string => `[data-dip-key="${key}"] [data-dip-ref="${ref}"]`;

function setMode(value: string): void {
  need<HTMLSelectElement>(document, '#dw-transfer-mode').value = value;
  redraw();
}

function open(link: object | null, files: unknown[] = DRAWINGS): void {
  document.body.innerHTML = `<script type="application/json" id="erp-drawing-workbench-config">${JSON.stringify({ item_link: link, drawing_files: files })}</script>
    <div id="dwTransferModal"><select id="dw-transfer-mode"><option></option>${['APPEND', 'REPLACE', 'REPLACE_ALL', 'KEEP'].map((name) => `<option>${name}</option>`).join('')}</select>
    <div data-dip-current hidden><div data-dip-current-rows></div></div></div>`;
  modal().dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
  setMode('APPEND');
}

const split = (files: Record<string, string[]> = {}): object => ({ split: true, items: ITEMS, files });

startItemLink();

beforeEach(() => {
  targets = [];
  hung.FomsTransferCompare = { targets: () => targets };
  onTestFinished(() => { delete hung.FomsTransferCompare; });
});

describe('남는 도면의 제품 묻기', () => {
  it.each([['제품이 하나인 주문', null], ['시공일이 모두 같은 주문', { ...split(), split: false }]])('물을 것이 없으면 아무것도 하지 않는다: %s', (_, link) => {
    open(link);
    expect([asked(), check(), links()]).toEqual([[], true, undefined]);
  });

  it('제품을 모르는 도면만 묻고, 고른 것을 보낸다', () => {
    open(split({ 'd/a.png': ['r1'], 'd/b.pdf': [] }));
    expect(asked()).toEqual(['b.pdf', 'c.PNG']);
    void press(document, chip('d/b.pdf', 'r1'));
    void press(document, chip('d/b.pdf', 'r2'));
    void press(document, chip('d/b.pdf', 'r1'));
    void press(document, chip('d/c.PNG', 'r1'));
    expect(links()).toEqual({ 'd/b.pdf': ['r2'], 'd/c.PNG': ['r1'] });
    expect(need(document, chip('d/b.pdf', 'r2')).textContent).toBe('신발장시공 12/30(수)');
    expect(need(document, chip('d/b.pdf', 'r2')).getAttribute('aria-pressed')).toBe('true');
  });

  it('전달 모드와 바꿀 도면에 따라 남는 도면만 묻는다', () => {
    open(split());
    const seen = ['', 'APPEND', 'REPLACE_ALL', 'KEEP', 'REPLACE'].map((mode) => { setMode(mode); return asked(); });
    expect(seen).toEqual([[], ALL, [], ALL, ALL]);
    targets = ['d/b.pdf'];
    redraw();
    expect(asked()).toEqual(['거실.png', 'c.PNG']);
    setMode('KEEP');
    expect(asked()).toEqual(ALL);
  });

  it('고르지 않은 줄이 있으면 빨갛게 하고 그 줄로 옮기며, 다 고르면 보낼 수 있다', () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    open(split({ 'd/a.png': ['r1'] }));
    void press(document, chip('d/b.pdf', 'r1'));
    expect(document.querySelectorAll('.is-missing')).toHaveLength(0);
    expect(check()).toBe(false);
    expect(scroll).toHaveBeenCalledTimes(1);
    expect(textsOf(document, '.is-missing .dip-name')).toEqual(['c.PNG']);
    void press(document, chip('d/c.PNG', 'r1'));
    expect(document.querySelectorAll('.is-missing')).toHaveLength(0);
    expect(check()).toBe(true);
  });

  it('창을 다시 열면 고른 것을 잊고, 다른 창이 열릴 때는 그대로다', () => {
    open(split());
    void press(document, chip('d/b.pdf', 'r1'));
    document.body.insertAdjacentHTML('beforeend', '<div id="other"></div>');
    need(document, '#other').dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
    render();
    expect(links()?.['d/b.pdf']).toEqual(['r1']);
    modal().dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
    render();
    expect(links()?.['d/b.pdf']).toEqual([]);
  });

  it('모양이 같으면 다시 그리지 않아 그림이 깜박이지 않는다', () => {
    open(split());
    const [row] = document.querySelectorAll('.dip-row');
    redraw();
    expect(document.querySelector('.dip-row')).toBe(row);
    expect(document.querySelector<HTMLImageElement>('.dip-row img')?.getAttribute('src')).toBe('/api/files/view/d/a.png');
  });
});
