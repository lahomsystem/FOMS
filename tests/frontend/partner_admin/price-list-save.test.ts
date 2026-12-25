/** 협력사 단가표를 고치고 저장하는 일. 화면에 적은 값이 서버에 그대로 가야 한다. */

import { beforeEach, describe, expect, it } from 'vitest';
import type { Sheet } from '../../../frontend/partner_admin/price-list/model';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { cut, json, startServer } from '../support/server';
import type { Server } from '../support/server';
import { enter, leaveBlocked, openPriceList, panelField, pickRow, PRICE_API, sheet, submit, version } from './screens';

const SAVE = `POST ${PRICE_API}`;
const LEFT = '[data-pl-side="left"]';

interface SaveBody { sheet: Sheet; label: string; effective_from: string; base_id: number | null }

let server: Server;

beforeEach(() => {
  server = startServer();
  server.on(`GET ${PRICE_API}`, () => json({ success: true, data: { versions: [version()], active: version() } }));
  server.on(SAVE, () => json({ success: true, data: version({ id: 3, label: '시험판', effective_from: '2026-12-20' }) }));
});

function cells(root: ParentNode): HTMLInputElement[] {
  return Array.from(root.querySelectorAll<HTMLInputElement>(`${LEFT} tbody input`));
}

async function saveAs(root: ParentNode, label: string, from: string): Promise<SaveBody> {
  await press(root, '[data-pl-save-open]');
  await enter(need(root, '[data-pl-label]'), label);
  await enter(need(root, '[data-pl-from]'), from);
  await submit(root, '[data-pl-save-form]');
  return server.sentTo(SAVE).pop()?.body as SaveBody;
}

describe('편집하기', () => {
  it.each([
    ['95,000원', 95000],
    ['별도', '별도'],
    ['', ''],
  ])('금액 칸에 "%s" 를 적으면 %j 로 저장한다', async (typed, kept) => {
    const root = await openPriceList();
    await press(root, '[data-pl-edit]');
    await enter(cells(root)[1]!, typed);
    const body = await saveAs(root, '시험판', '2026-12-20');
    expect(body.sheet.categories[0]?.rows[0]?.cells[1]).toBe(kept);
  });

  it('줄을 넣고 이름을 적으면 새 계산 정보가 붙는다', async () => {
    const root = await openPriceList();
    await press(root, '[data-pl-edit]');
    await press(root, `${LEFT} .foms-pl__cat > button`);
    await enter(cells(root)[6]!, '새 제품');
    const body = await saveAs(root, '시험판', '2026-12-20');
    expect(body.sheet.seq).toBe(7);
    expect(body.sheet.categories[0]?.rows[3]).toEqual({
      cells: ['새 제품', ''],
      items: [{ key: 'r7', name_col: 0, price_col: 1, role: 'product', unit: '자', kind: 'ja', cond: {}, partner_label: '',
        pick_names: [], for_products: [], pickable: true }],
    });
  });

  it('줄을 올리고 내리고 뺀다', async () => {
    const root = await openPriceList();
    await press(root, '[data-pl-edit]');
    const names = (): string[] => cells(root).filter((_, i) => i % 2 === 0).map((node) => node.value);
    await press(root, `${LEFT} tr:nth-child(2) [aria-label="위로"]`);
    expect(names()).toEqual(['슬라이딩', '여닫이 몰딩', '화장대 600']);
    await press(root, `${LEFT} tr:nth-child(2) [aria-label="아래로"]`);
    expect(names()).toEqual(['슬라이딩', '화장대 600', '여닫이 몰딩']);
    await press(root, `${LEFT} tr:nth-child(1) .foms-pl__pick`);
    expect(root.querySelector('[data-pl-panel-body]')?.childElementCount).toBeGreaterThan(0);
    await press(root, `${LEFT} tr:nth-child(1) [aria-label="줄 빼기"]`);
    expect(names()).toEqual(['화장대 600', '여닫이 몰딩']);
    expect(root.querySelector('[data-pl-panel-body]')?.childElementCount).toBe(0);
  });
});

describe('저장', () => {
  it('고친 단가표와 판 이름, 시작일, 고치기 전 판 번호를 보낸다', async () => {
    const root = await openPriceList();
    await pickRow(root, '화장대 600');
    await enter(panelField(root, '넘치면 이 줄'), 'r4');
    await enter(panelField(root, '협력사가 고르는 이름'), ' 화장대 \n\n거울 화장대');
    const body = await saveAs(root, '시험판', '2026-12-20');
    const expected = sheet();
    Object.assign(expected.categories[0]!.rows[2]!.items[0]!, {
      cond: { dim: 'width', max: 600, group: 'V', over_key: 'r4' }, pick_names: ['화장대', '거울 화장대'],
    });
    expect(body).toEqual({ sheet: expected, label: '시험판', effective_from: '2026-12-20', base_id: 2 });
    expect(textOf(root, '[data-pl-message]')).toBe('시험판 저장했습니다. 2026-12-20 출고부터 이 단가로 계산하고, 이미 나간 명세서는 바뀌지 않습니다.');
    expect(textOf(root, '[data-pl-status]')).toBe('✓ 시험판 저장');
    expect(need(root, '[data-pl-save-form]').hidden).toBe(true);
  });

  it('오른쪽 칸에 적은 치수와 이름이 그대로 저장된다', async () => {
    const root = await openPriceList();
    await pickRow(root, '화장대 600');
    await enter(panelField(root, '최소 mm'), '450');
    await enter(panelField(root, '최대 mm'), '');
    await enter(panelField(root, '구간 묶음 이름'), ' 새 묶음 ');
    await enter(panelField(root, '협력사에게 보일 이름'), ' 화장대 좁은 것 ');
    const { sheet: saved } = await saveAs(root, '시험판', '2026-12-20');
    const item = saved.categories[0]!.rows[2]!.items[0]!;
    expect(item.cond).toEqual({ dim: 'width', min: 450, group: '새 묶음' });
    expect(item.partner_label).toBe('화장대 좁은 것');
  });

  it('취소하면 저장 칸을 닫고 아무것도 보내지 않는다', async () => {
    const root = await openPriceList();
    await press(root, '[data-pl-save-open]');
    expect(need<HTMLInputElement>(root, '[data-pl-label]').value).toMatch(/^\d+월판$/);
    await press(root, '[data-pl-save-cancel]');
    expect(need(root, '[data-pl-save-form]').hidden).toBe(true);
    expect(server.sentTo(SAVE)).toEqual([]);
  });

  it('고칠 곳이 여럿이면 하나씩 모두 보이고 저장 칸을 닫지 않는다', async () => {
    const errors = ['이름이 겹칩니다: 하나', '이름이 겹칩니다: 둘'];
    server.on(SAVE, () => json({ success: false, error: '고칠 곳이 있습니다.', data: { errors } }, 400));
    const root = await openPriceList();
    await saveAs(root, '시험판', '2026-12-20');
    expect(textOf(root, '[data-pl-message] .fw-bold')).toBe('고칠 곳이 있습니다.');
    expect(textsOf(root, '[data-pl-message] li')).toEqual(errors);
    expect(textOf(root, '[data-pl-status]')).toBe('● 저장하지 못했습니다');
    expect(need(root, '[data-pl-save-form]').hidden).toBe(false);
  });

  it('인터넷이 끊기면 고친 것을 그대로 두고 까닭을 보인다', async () => {
    server.on(SAVE, () => cut);
    const root = await openPriceList();
    await press(root, '[aria-label="붙박이장 아래로"]');
    await saveAs(root, '시험판', '2026-12-20');
    expect(textOf(root, '[data-pl-message]')).toBe('서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.');
    expect(textsOf(root, '[data-pl-tree] summary')[0]).toContain('화장대');
  });
});

describe('단가표 파일 불러오기', () => {
  const IMPORT = `POST ${PRICE_API}/import`;

  async function choose(root: ParentNode): Promise<void> {
    const box = need<HTMLInputElement>(root, '[data-pl-import-file]');
    Object.defineProperty(box, 'files', { value: [new File(['<p></p>'], 'price.html')], configurable: true });
    box.dispatchEvent(new Event('change'));
    await settled();
  }

  it('브랜드가 여럿이면 고르게 하고, 저장하기 전에는 보내지 않는다', async () => {
    const second = { ...sheet(), brand: 'second', categories: [] };
    server.on(IMPORT, () => json({ success: true, data: { brands: ['첫째', '둘째'], sheets: { 첫째: sheet(), 둘째: second } } }));
    const root = await openPriceList();
    await choose(root);
    const brand = need<HTMLSelectElement>(root, '[data-pl-brand]');
    expect([brand.hidden, textsOf(brand, 'option')]).toEqual([false, ['첫째', '둘째']]);
    await enter(brand, '둘째');
    expect(textOf(root, '[data-pl-logo]')).toBe('SECOND');
    expect(textOf(root, '[data-pl-status]')).toBe('● 둘째 단가표를 불러왔습니다 — 계산 방법을 확인하고 "저장 (새 판)"을 눌러 주세요');
    expect(leaveBlocked()).toBe(true);
    expect(server.sentTo(SAVE)).toEqual([]);
    expect((await saveAs(root, '시험판', '2026-12-20')).sheet).toEqual(second);
  });

  it('읽지 못한 파일이면 까닭을 보이고 보던 단가표를 그대로 둔다', async () => {
    server.on(IMPORT, () => json({ success: false, error: '이 파일에서 단가를 찾지 못했습니다.' }, 400));
    const root = await openPriceList();
    await choose(root);
    expect(textOf(root, '[data-pl-message]')).toBe('이 파일에서 단가를 찾지 못했습니다.');
    expect(textsOf(root, `${LEFT} tbody tr`)).toHaveLength(3);
  });
});
