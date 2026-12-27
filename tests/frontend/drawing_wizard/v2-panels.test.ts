/** 종이 위의 칸 머리와 표시 · 왼쪽 칸의 카드 · 오른쪽 칸이 옛 스크립트와 같은 화면을 그리는지, 무작위로 만든 시트로 본다. */

import { describe, expect, test } from 'vitest';
import type { ImageObject, Sheet } from '../../../frontend/drawing_wizard/core/types';
import type { View } from '../../../frontend/drawing_wizard/v2/parts';
import { exact } from './mixed-values';
import { dice, LABELS, picture, type Dice } from './part-kit';
import { anyContext, anySettings, anySheet, fakeApi, sameV2, sheetWith, textOf, type Kit } from './v2-kit';

const PAGE = `<div id="dws-product-list"></div><div id="dws-pending"></div><div id="dws-photos"></div><button id="dws-btn-calc"></button>
<div id="left"><button data-v2-tab="products"></button><button data-v2-tab="slots"></button><button data-v2-tab="photos"></button>
<i data-v2-count="products"></i><i data-v2-count="slots"></i><i data-v2-count="photos"></i><div data-v2-pane="products"></div>
<div data-v2-pane="slots"><b id="dws-v2-kind-auto"></b><select id="dws-v2-kind"></select><div id="dws-v2-cards"></div></div><div data-v2-pane="photos"></div></div>
<div id="right"><div id="dws-v2-summary"></div><div id="dws-v2-templates"></div><div id="dws-v2-styles"></div><div id="dws-v2-size"></div>
<button id="dws-v2-detail-toggle"></button><div id="dws-v2-detail" hidden><div id="dws-v2-seen"></div><div id="dws-v2-toggles"></div></div>
<button id="dws-v2-relayout"></button><button id="dws-v2-rearrange"></button><button id="dws-v2-unpin"></button><button data-v2-for="dws-v2-unpin"></button></div>
<div id="layer"></div><div id="badges"></div><i id="total"></i>`;

function open(kit: Kit, sheet: Sheet | null, more: { page?: string; canSave?: boolean } = {}) {
  document.body.innerHTML = more.page ?? PAGE;
  window.localStorage.clear();
  const fake = fakeApi(sheet);
  fake.now.canSave = more.canSave ?? true;
  kit.left.init(fake.api);
  kit.right.init(fake.api);
  const at = (id: string): HTMLElement | null => document.getElementById(id);
  const viewOf = (roll: Dice): View => {
    const context = anyContext(roll), now = fake.now.sheet, plan = now && kit.plan.build(now, context), pct = now && plan ? kit.plan.nowPct(plan, now) : {};
    const ids = Object.keys(pct), minId = ids.length ? roll.pick(ids) : null, isHere = roll.next() < 0.5;
    fake.now.plan = plan;
    fake.now.context = context;
    const view: View = { sheet: now, plan, pct, minId, minPct: minId === null ? null : pct[minId]!, autoPhoto: Object.fromEntries((plan?.g.photo ?? []).filter(() => roll.next() < 0.5).map(({ id }) => [id, true as const])),
      sheets: roll.upTo(4), mode: roll.pick(['auto', 'free']), settings: anySettings(roll), arrangedOn: isHere ? 's1' : '', layer: at('layer'), badges: roll.next() < 0.9 ? at('badges') : null, pageTotal: at('total') };
    return Object.assign(view, { arranged: isHere ? { sheetId: 's1' } : null });
  };
  return { ...fake, at, viewOf, shown: (id: string): string => at(id)!.innerHTML };
}

/** 무작위 시트를 여러 장 그려 본 모습을 모두 적는다. */
const drawMany = (seed: number, howMany: number, draw: (kit: Kit, view: View) => void, ids: string[]) => sameV2((kit) => {
  const roll = dice(seed);
  return Array.from({ length: howMany }, (_, n) => {
    const page = open(kit, n % 20 ? anySheet(roll, 5) : null, { canSave: roll.next() < 0.8 }), view = page.viewOf(roll);
    if (n % 3 === 0) page.at('dws-v2-detail-toggle')!.click();
    draw(kit, view);
    return ids.map(page.shown).join('\n');
  });
});

describe('종이', () => {
  test('칸 머리 · 상자 · 배율 · 고정과 문제 표시', async () => {
    const seen = (await drawMany(11, 25, ({ paper }, view) => { paper.render(view); }, ['layer', 'badges', 'total'])).join();
    ['dws-v2-head-check', 'dws-v2-bom-line', 'dws-v2-note-site', 'dws-v2-stamp', 'dws-v2-pill-orange', 'dws-v2-warn-tag'].forEach((name) => { expect(seen).toContain(name); });
  });

  test('저절로 고른 사진과 저절로 놓은 고정 그림을 알린다', async () => {
    const seen = await sameV2((kit) => (['auto', 'free'] as const).map((mode) => {
      const page = open(kit, sheetWith([picture('a', { locked: true, part: { label: '정면·내부', src: 'user' } }), picture('p', { x: 300, part: { label: '사진', src: 'user' } }), textOf('b-1', '[SR]', { x: 90 }), textOf('b-2', '[EP]', { x: 20 })], { v2_layout: 'band', v2_pin: 'b-1 b-2' }));
      kit.paper.render({ ...page.viewOf(dice(9)), mode, autoPhoto: { p: true }, badges: page.at('badges') });
      return page.shown('badges');
    }));
    expect(seen.map((one) => [one.includes('dws-v2-pill-green'), one.split('고정').length - 1])).toEqual([[true, 2], [true, 0]]);
  });

  test('겹침은 2px 를 넘어야 하고, 작은 글자는 사진과 종류 모를 그림을 뺀다', async () => {
    const seen = await sameV2(({ paper, plan }) => {
      const put = (id: string, x: number, label: string, more: Partial<ImageObject> = {}): ImageObject => picture(id, { x, w: 100, h: 50, natural_h: 500, part: { label: label as '사진', src: 'user' }, ...more });
      const sheet = sheetWith([put('a', 0, '정면·내부'), put('b', 98, '사진'), put('c', 195, '미분류'), put('d', 500, '정면·도어', { rotation: 45 })]);
      const items = (imgs: ImageObject[]) => imgs.map((o, order) => ({ id: o.id, nw: 100, nh: 500, tx: 20, order }));
      return paper.problems(sheet, plan.build(sheet, { items, baseline: () => ({}), productText: '', settings: { lowToUnsorted: true, photoFirst: true, sameScale: true, lockMoved: true } }));
    });
    expect(seen).toEqual({ a: ['글자 작음 2px'], b: ['그림 겹침'], c: ['그림 겹침'], d: ['글자 작음 2px'] });
  });
});

describe('왼쪽 칸', () => {
  test('카드 · 제품 종류 · 개수', async () => {
    const seen = (await drawMany(21, 25, ({ left }, view) => { left.render(view); }, ['left'])).join();
    ['dws-v2-tag-guess', 'dws-v2-tag-ok', 'dws-v2-tag-ai', 'dws-v2-thumb-pin', 'dws-v2-chip-orange', '자재표 칸 넣기', '현장', '(자동)'].forEach((name) => { expect(seen).toContain(name); });
  });

  /** 끌어 놓기 사건. 값은 `data` 에 담긴다. */
  const drag = (name: string, data: Record<string, string>, types = Object.keys(data)): Event => {
    const event = new Event(name, { bubbles: true, cancelable: true });
    Object.defineProperty(event, 'dataTransfer', { value: { types, getData: (key: string) => data[key] ?? '', setData: (key: string, value: string) => { data[key] = value; } } });
    return event;
  };

  test('카드에 끌어 놓으면 종류를 바꾸고, 여럿이면 묻는다', async () => {
    const log = await sameV2((kit) => LABELS.flatMap((label) => ['', 'kitchen'].flatMap((kind) => {
      const sheet = sheetWith([picture('a', { part: { label, src: 'user' } }), picture('b', { part: { label: '입체·내부', src: 'user' } }), picture('c', { part: { label: '부품 상세', src: 'user' } }), picture('d', { part: { label: '탑뷰', src: 'user' } }),
        picture('e', { part: { label: '미분류', src: 'ai' } })], { v2_kind: kind });
      const page = open(kit, sheet), seen: string[] = [];
      kit.left.render(page.viewOf(dice(5)));
      document.querySelectorAll('.dws-v2-card').forEach((card) => {
        const data: Record<string, string> = {}, over = (): void => { const event = drag('dragover', data); card.dispatchEvent(event); seen.push(`${card.className} ${event.defaultPrevented}`); };
        over();
        document.querySelector('.dws-v2-thumb')!.dispatchEvent(drag('dragstart', data));
        over();
        card.dispatchEvent(drag('dragleave', data));
        card.dispatchEvent(drag('drop', { 'application/x-dws-v2-id': 'a' }));
        card.dispatchEvent(drag('drop', {}));
        card.dispatchEvent(drag('drop', { 'application/x-dws-v2-id': 'a' }));
        seen.push(card.className, card.querySelector('.dws-v2-choose')?.outerHTML ?? '');
        card.querySelector<HTMLElement>('.dws-v2-choose-btn:last-child')?.click();
      });
      return [exact(page.log), ...seen];
    })));
    expect(log.some((one) => one.includes('어느 종류인가요?')) && log.some((one) => one.includes('"종류","a","사진"'))).toBe(true);
  });

  test('제품 종류 · 탭 · 자재표 · 카드의 단추', async () => {
    const run = (mode: 'auto' | 'free', canSave = true, form = {}) => sameV2((kit) => {
      const sheet = sheetWith([picture('a', { part: { label: '미분류', src: 'ai' } }), picture('b', { part: { label: '사진', src: 'user' } })], { v2_layout: 'band', ...form }), page = open(kit, sheet), kind = page.at('dws-v2-kind') as HTMLSelectElement;
      page.now.mode = mode;
      kind.dispatchEvent(new Event('change'));
      kit.left.render(page.viewOf(dice(3)));
      page.now.canSave = canSave;
      const forms = ['kitchen', page.now.plan!.kindAuto].map((value) => { kind.value = value; kind.dispatchEvent(new Event('change')); return exact(sheet.form); });
      document.querySelector<HTMLElement>('.dws-v2-bom-add')!.click();
      page.now.presets = ['b-1', 'b-2'];
      document.querySelectorAll<HTMLElement>('#dws-v2-cards button').forEach((one) => { one.click(); });
      document.querySelector<HTMLElement>('[data-v2-tab="products"]')!.click();
      return { log: page.log, forms, html: document.body.innerHTML };
    });
    const { log, forms } = await run('auto');
    expect(forms.map((one) => one.includes('"v2_kind":"kitchen"'))).toEqual([true, false]);
    expect(log).toContainEqual(['배치', 'bom', {}]);
    await run('free');
    await run('auto', false);
    await run('auto', true, { v2_layout: '' });
  });

  test('특이 사항을 치는 동안에는 카드를 다시 그리지 않고, 더하기 칸에는 커서를 돌려준다', async () => {
    const { answer, log } = await sameV2((kit) => {
      const page = open(kit, sheetWith([textOf('n-1', '메모')])), draw = (): void => { kit.left.render(page.viewOf(dice(4))); };
      draw();
      const typing = document.querySelector<HTMLInputElement>('.dws-v2-note-input')!, kept: boolean[] = [];
      typing.focus();
      [1, 2].forEach(() => { draw(); kept.push(document.contains(typing)); });
      typing.blur();
      draw();
      document.querySelector<HTMLElement>('.dws-v2-note-add .dws-v2-note-input')!.focus();
      draw();
      return { answer: [...kept, document.contains(typing), !!document.activeElement?.closest('.dws-v2-note-add')], log: page.log.filter((one) => (one as string[])[0] === '새로 그림').length };
    });
    expect([answer, log]).toEqual([[true, true, false, true], 1]);
  });
});

describe('오른쪽 칸', () => {
  test('요약 · 틀 · 스타일 · 컴퓨터가 본 것 · 켜고 끄기 · 고정 풀기', async () => {
    const seen = (await drawMany(31, 40, ({ right, memory }, view) => { ['o-0', 'o-1', 'o-2', 'o-3'].forEach((id) => { memory.noteSim(id, 0.873); }); right.render(view); }, ['right'])).join();
    ['다시 배치하면', '2장으로 나누기를 권해요', '한 장에 다 들어가요', '추천 틀로 돌아가기', '두 스타일이 같아요', '확신이 낮아 미분류', '닮음 87%', '짝 규칙으로 고침', '고정 풀고 모두 다시 (고정', '이 그림으로는 못 놓아요'].forEach((text) => { expect(seen).toContain(text); });
  });

  test('짝지은 그림은 빗금을 견준 말을 붙인다', async () => {
    const seen = await sameV2((kit) => [[101, 106], [106, 101], [101, 111], [101, 106, 98]].map((widths) => {
      const page = open(kit, sheetWith(widths.map((w, n) => picture(`p${n}`, { w, natural_w: 900, natural_h: 700, part: { label: n % 2 ? '정면·도어' : '정면·내부', src: 'user' } }))));
      page.at('dws-v2-detail-toggle')!.click();
      kit.right.render(page.viewOf(dice(8)));
      return page.shown('dws-v2-seen');
    }));
    expect(seen.slice(0, 3).map((one) => ['빗금이 짝보다 적음', '빗금이 짝보다 많음', '크기가 같은 짝'].filter((text) => one.includes(text)).length)).toEqual([2, 2, 1]);
  });

  test('단추마다 하는 일', async () => {
    const pair = (): Sheet => sheetWith(['a', 'b'].map((id, n) => picture(id, { x: n * 9, w: 200, h: 100, part: { label: '정면·내부', src: 'user', arr: [600, 600, 200, 100] } })), { v2_layout: 'band' });
    const log = await sameV2((kit) => {
      const roll = dice(32);
      return Array.from({ length: 12 }, (_, n) => {
        const sheet = n ? anySheet(roll, 6) : pair(), page = open(kit, sheet);
        kit.right.render(page.viewOf(roll));
        [1, 2].forEach(() => { document.querySelectorAll<HTMLElement>('#right button').forEach((one) => { one.click(); }); });
        return [exact(page.log), exact(sheet), page.undos.join(), page.shown('right'), window.localStorage.getItem('foms.dws.v2.detail')].join();
      });
    });
    expect(log.some((one) => /"freed":[1-9]/.test(one)) && log.some((one) => one.includes('"배치","style"'))).toBe(true);
  });

  test('자리가 없는 화면에서도 멈추지 않는다', async () => {
    expect(await sameV2((kit) => { const page = open(kit, sheetWith([picture('a')]), { page: '' }), view = page.viewOf(dice(6)); kit.left.render(view); kit.right.render(view); kit.paper.render(view); return document.body.innerHTML; })).toBe('');
  });

  test('그림이 열 장을 넘으면 나머지는 수만 적는다', async () => {
    const seen = await sameV2((kit) => { const page = open(kit, sheetWith(Array.from({ length: 12 }, (_, n) => picture(`p${n}`)))); page.at('dws-v2-detail-toggle')!.click(); kit.right.render(page.viewOf(dice(7))); return page.shown('dws-v2-seen'); });
    expect([seen.split('dws-v2-seen-row').length - 1, seen.includes('그 밖 2장')]).toEqual([10, true]);
  });
});
