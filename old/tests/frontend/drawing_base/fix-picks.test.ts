/** 올린 파일마다 바꿀 도면 고르기. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { describe, expect, it, vi } from 'vitest';
import type { PickOptions } from '../../../frontend/drawing_base/fix/picks';
import { need, textOf, textsOf } from '../support/screen';
import { run, runAgain } from './fix-screen';

const HEAD = '바꿀 도면을 골라 주세요.';
const HTML = `<div id="wrap" hidden><p class="dfx-pick-head">${HEAD}</p><div id="rows"></div></div>`;
const CURRENTS = [
  { key: 'k/1.png', sheet_id: 's1', filename: '거실.png' },
  { key: 'k/2.pdf', sheet_id: null, filename: '' },
  { key: 'k/3.JPG' },
];
const fileOf = (name: string, text = '가'): File => new File([text], name, { lastModified: 5 });
const rowAt = (index: number): HTMLElement => need(document, `#rows > :nth-child(${index + 1})`);
const chips = (index: number): HTMLButtonElement[] => Array.from(rowAt(index).querySelectorAll('button'));
const pressChip = (row: number, chip: number): void => { chips(row)[chip]?.click(); };
const offs = (index: number): boolean[] => chips(index).map((chip) => chip.disabled);
const whyAt = (index: number): string => rowAt(index).querySelector('.dfx-pick-why')?.textContent ?? '';

describe.each(['옛', '새'] as const)('%s 바꿀 도면 고르기', (side) => {
  async function open(files: File[], more: Partial<PickOptions> = {}, currents: ReturnType<PickOptions['currents']> = CURRENTS) {
    const { create } = await run(side, 'FomsFixPicks');
    document.body.innerHTML = HTML;
    const made: string[] = [];
    const returned: string[] = [];
    vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => { made.push((file as File).name); return `blob:${made.length}`; });
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { returned.push(url); });
    const now = { files };
    const picker = create({
      rows: () => document.querySelector('#rows'), wrap: () => document.querySelector('#wrap'),
      files: () => now.files, currents: () => currents, ...more,
    });
    picker.render();
    return { picker, now, made, returned };
  }

  it('파일 열쇠는 이름 · 크기 · 고친 때로 짓고 같은 파일은 차례로 가른다', async () => {
    const { fileKeys, NEW } = await run(side, 'FomsFixPicks');
    expect(NEW).toBe('NEW');
    expect(fileKeys([fileOf('a.png'), fileOf('b.png'), fileOf('a.png')])).toEqual(['a.png|3|5#1', 'b.png|3|5#1', 'a.png|3|5#2']);
  });

  it('파일마다 지금 도면과 새 도면 단추를 그리고, 파일이 없으면 칸을 감춘다', async () => {
    const { picker, now } = await open([fileOf('새.png')]);
    expect(need(document, '#wrap').hidden).toBe(false);
    expect(chips(0).map((chip) => [chip.type, chip.className, chip.disabled, chip.getAttribute('aria-pressed')])).toEqual([
      ...Array.from({ length: 3 }, () => ['button', 'dfx-chip has-thumb', false, 'false']), ['button', 'dfx-chip', false, 'false']]);
    expect(rowAt(0).className).toBe('dfx-pick-row');
    expect(Array.from(rowAt(0).children, (child) => child.className)).toEqual(['dfx-pick-name', 'dfx-pick-chips']);
    expect(textOf(document, '.dfx-pick-head')).toBe(HEAD);
    now.files = [];
    picker.render();
    expect(need(document, '#wrap').hidden).toBe(true);
    expect(need(document, '#rows').children).toHaveLength(0);
  });

  it('그림 파일은 작은 그림을, 다른 파일은 확장자를 보여 준다', async () => {
    const { made } = await open([fileOf('새.png'), fileOf('새.dwg'), fileOf('이름만')]);
    const img = need<HTMLImageElement>(rowAt(0), '.dfx-pick-name img');
    expect(['src', 'alt', 'loading', 'decoding'].map((name) => img.getAttribute(name))).toEqual(['blob:1', '새.png', 'lazy', 'async']);
    expect(made).toEqual(['새.png']);
    expect(textsOf(document, '.dfx-pick-name .dfx-thumb')).toEqual(['', 'DWG', '파일']);
    expect(textsOf(document, '.dfx-pick-name')).toEqual(['새.png', 'DWG새.dwg', '파일이름만']);
    expect(chips(0).map((chip) => chip.textContent)).toEqual(['도면 1', 'PDF도면 2', '도면 3', '새 도면']);
    expect(chips(0).map((chip) => chip.querySelector('img')?.getAttribute('src'))).toEqual(
      ['/api/files/view/k/1.png', undefined, '/api/files/view/k/3.JPG', undefined]);
    expect(chips(0).map((chip) => chip.querySelector<HTMLElement>('.dfx-thumb')?.title)).toEqual(['거실.png', '2.pdf', '3.JPG', undefined]);
  });

  it('미리 보기 주소는 파일마다 한 번 만들고 빠진 파일의 것만 돌려준다', async () => {
    const files = [fileOf('가.png'), fileOf('나.png')];
    const { picker, now, made, returned } = await open(files);
    now.files = files.slice(1);
    picker.render();
    expect([made, returned]).toEqual([['가.png', '나.png'], ['blob:1']]);
    picker.reset();
    expect(returned).toEqual(['blob:1', 'blob:2']);
  });

  it('미리 보기 주소를 만들지 못하면 확장자를 보여 준다', async () => {
    const { picker, now } = await open([]);
    vi.spyOn(URL, 'createObjectURL').mockImplementation(() => { throw new Error('못 만듦'); });
    now.files = [fileOf('가.png')];
    picker.render();
    expect(textOf(document, '.dfx-thumb')).toBe('PNG');
  });

  it('고르면 켜지고 알리며, 다른 파일에서는 꺼지고 까닭이 보인다', async () => {
    const onChange = vi.fn();
    const { picker } = await open([fileOf('가.png'), fileOf('나.png')], { onChange });
    pressChip(0, 0);
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(picker.list()).toEqual(['k/1.png', '']);
    expect(picker.missing()).toBe(true);
    expect([chips(0)[0]?.className, chips(0)[0]?.getAttribute('aria-pressed')]).toEqual(['dfx-chip is-on has-thumb', 'true']);
    expect([offs(0), offs(1)]).toEqual([[false, false, false, false], [true, false, false, false]]);
    expect([whyAt(0), whyAt(1)]).toEqual(['', '도면 1은 다른 파일이 이미 골랐어요.']);
    pressChip(1, 3);
    expect(picker.list()).toEqual(['k/1.png', 'NEW']);
    expect(picker.missing()).toBe(false);
    expect(offs(0)).toEqual([false, false, false, false]);
  });

  it('파일을 빼도 남은 파일이 고른 것은 그대로다', async () => {
    const files = [fileOf('가.png'), fileOf('나.png'), fileOf('다.png')];
    const { picker, now } = await open(files);
    pressChip(0, 0);
    pressChip(1, 1);
    pressChip(2, 2);
    now.files = files.filter((file) => file.name !== '나.png');
    picker.render();
    expect(picker.list()).toEqual(['k/1.png', 'k/3.JPG']);
    now.files = files;
    picker.render();
    expect(picker.list()).toEqual(['k/1.png', '', 'k/3.JPG']);
    picker.reset();
    expect(picker.list()).toEqual(['', '', '']);
  });

  it('함께 보내는 마법사 도면이 바꿀 자리는 꺼지고, 먼저 고른 것도 지운다', async () => {
    const blocked = { sheets: [] as string[], keys: [] as string[] };
    const { picker } = await open([fileOf('가.png'), fileOf('나.png')], { blockedSheets: () => blocked.sheets, blockedKeys: () => blocked.keys });
    pressChip(0, 0);
    pressChip(1, 1);
    blocked.sheets = ['s1'];
    blocked.keys = ['k/2.pdf'];
    picker.render();
    expect(picker.list()).toEqual(['', '']);
    expect(offs(0)).toEqual([true, true, false, false]);
    expect(whyAt(0)).toBe('도면 1, 2는 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요.');
  });

  it('전달 대기 마법사 도면의 자리를 누르면 그 도면을 빼고 이 파일로 바꾼다', async () => {
    let sheets = ['s1'];
    const released: unknown[][] = [];
    const { picker } = await open([fileOf('가.png')], {
      blockedSheets: () => sheets, blockedKeys: () => ['k/1.png', 'k/3.JPG'],
      releaseSheet: (...args) => { released.push(args); sheets = []; },
    });
    expect(offs(0)).toEqual([false, false, true, false]);
    expect(whyAt(0)).toBe('도면 1은 전달 대기 마법사 도면이 바꿀 자리예요. 누르면 그 마법사 도면은 이번에 빼고 이 파일로 바꿔요. '
      + '도면 3은 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요.');
    pressChip(0, 1);
    expect(released).toEqual([]);
    pressChip(0, 0);
    expect(released).toEqual([['s1', 'k/1.png']]);
    expect(picker.list()).toEqual(['']);
  });

  it('빠진 자리의 도면은 고른 채로 남는다', async () => {
    let sheets = ['s1'];
    const { picker } = await open([fileOf('가.png')], { blockedSheets: () => sheets, releaseSheet: () => { sheets = []; } });
    pressChip(0, 0);
    expect(picker.list()).toEqual(['k/1.png']);
  });

  it('숫자 끝소리에 맞춰 조사를 붙인다', async () => {
    const many = Array.from({ length: 10 }, (_, index) => ({ key: `k/${index + 1}.pdf` }));
    const said: string[] = [];
    for (const { key } of many) {
      await open([fileOf('가.png')], { blockedKeys: () => [key] }, many);
      said.push(whyAt(0).split(' ')[1] ?? '');
    }
    expect(said).toEqual(['1은', '2는', '3은', '4는', '5는', '6은', '7은', '8은', '9는', '10은']);
  });

  it('전체 교체면 빠지는 도면과 이어받는 파일을 적고, 되돌리면 처음 글로 돌아간다', async () => {
    let mode = 'replace_all';
    const { picker } = await open([fileOf('가.png'), fileOf('나.png')], { mode: () => mode, blockedKeys: () => ['k/2.pdf'] });
    pressChip(0, 0);
    expect(textOf(document, '.dfx-pick-head')).toBe('전체 교체라 보내면 지금 도면 3장은 모두 빠지고 이번에 올린 2장만 남아요. '
      + '올린 파일마다 어느 옛 도면을 이어받는지 골라 주세요. 그래야 생산 진행 기록이 이어져요. 이어받을 도면이 없으면 \'새 도면\'을 골라요.');
    expect(chips(1).map((chip) => chip.textContent)).toEqual(['도면 1', 'PDF도면 2 빠짐', '도면 3 빠짐', '새 도면']);
    expect(chips(1).map((chip) => chip.className)).toEqual(
      ['dfx-chip has-thumb', 'dfx-chip has-thumb is-dropped', 'dfx-chip has-thumb is-dropped', 'dfx-chip']);
    expect(textsOf(rowAt(1), '.dfx-chip-drop')).toEqual(['빠짐', '빠짐']);
    expect(whyAt(0)).toBe('도면 2는 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요. ');
    expect(whyAt(1)).toBe('도면 2는 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요. 도면 1은 가.png 파일이 이어받아요.');
    mode = 'APPEND';
    picker.render();
    expect(textOf(document, '.dfx-pick-head')).toBe(HEAD);
    expect(document.querySelector('.is-dropped')).toBeNull();
    expect(whyAt(1)).toBe('도면 2는 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요. 도면 1은 다른 파일이 이미 골랐어요.');
  });

  it('모두 올라갔으면 차례대로 고른 도면을 적는다', async () => {
    const files = [fileOf('가.png'), fileOf('나.png')];
    const { picker } = await open(files);
    pressChip(0, 1);
    expect(picker.attach([{ filename: '서버가-바꾼-이름' }, { filename: '나.png' }], files)).toEqual(
      [{ filename: '서버가-바꾼-이름', replace_of: 'k/2.pdf' }, { filename: '나.png', replace_of: '' }]);
  });

  it('올리지 못한 파일이 있으면 이름으로 짝을 짓고, 같은 이름은 하나씩 짝을 짓는다', async () => {
    const files = [fileOf('실패.png'), fileOf('같음.png'), fileOf('같음.png'), fileOf('끝.png')];
    const { picker } = await open(files);
    pressChip(0, 0);
    pressChip(1, 1);
    pressChip(2, 2);
    pressChip(3, 3);
    const created = [{ filename: '같음.png' }, { filename: '같음.png' }, { filename: '모르는.png' }];
    expect(picker.attach(created, files)).toEqual([
      { filename: '같음.png', replace_of: 'k/2.pdf' }, { filename: '같음.png', replace_of: 'k/3.JPG' }, { filename: '모르는.png' }]);
    expect(created[0]).toEqual({ filename: '같음.png' });
    expect(picker.attach(null, null)).toEqual([]);
  });

  it('그릴 칸이 없으면 고른 것을 건드리지 않는다', async () => {
    const files = [fileOf('가.png')];
    const { picker, now } = await open(files);
    pressChip(0, 0);
    document.body.innerHTML = '';
    now.files = [];
    picker.render();
    now.files = files;
    expect(picker.list()).toEqual(['k/1.png']);
  });

  it('이름이 이미 있으면 덮지 않는다', async () => {
    const first = await run(side, 'FomsFixPicks');
    await runAgain(side, 'FomsFixPicks');
    expect(window.FomsFixPicks).toBe(first);
  });
});
