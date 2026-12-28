/** 협력사 관리 화면 시험이 함께 쓰는 화면과 자료. 이름과 금액은 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import type { Item, Sheet, VersionDetail } from '../../../frontend/partner_admin/price-list/model';
import priceList from '../../../templates/partner_admin/price_list.html?raw';
import statementProfile from '../../../templates/partner_admin/statement_profile.html?raw';
import { need, plainHtml, settled } from '../support/screen';

export const PRICE_API = '/api/price';
export const PROFILE_API = '/api/profile';

export const ROW = {
  hinged: '여닫이 몰딩', sliding: '슬라이딩', small: '화장대 600', wide: '화장대 900', extra: '화장대 넘침', drawer: '서랍 추가',
};

function item(key: string, changes: Partial<Item> = {}): Item {
  return { key, name_col: 0, price_col: 1, role: 'product', unit: '자', kind: 'ja', cond: {}, pickable: true, ...changes };
}

/** 왼쪽에 제품, 오른쪽에 옵션이 있는 단가표. 부를 때마다 새로 만든다. */
export function sheet(): Sheet {
  return {
    brand: 'test', seq: 6, tree_order: ['붙박이장', '화장대'],
    categories: [
      {
        title: '기본 제품 가격', side: 'left', headers: ['제품명', '자당 단가'], types: ['text', 'price'],
        rows: [
          { cells: [ROW.hinged, 90000], items: [item('r1', { tree: ['붙박이장', '여닫이'], pick_names: ['몰딩 여닫이', '무몰딩 여닫이'] })] },
          { cells: [ROW.sliding, 100000], items: [item('r2')] },
          { cells: [ROW.small, 300000], items: [item('r3', { kind: 'band', tree: ['화장대', '화장대'], cond: { dim: 'width', max: 600, group: 'V' } })] },
        ],
      },
      {
        title: '옵션', side: 'right', headers: ['품목', '추가 금액'], types: ['text', 'price'],
        rows: [
          { cells: [ROW.extra, 20000], items: [item('r4', { role: 'option', kind: 'over', cond: { per: 100 }, unit: '개' })] },
          { cells: [ROW.drawer, ''], items: [item('r5', { role: 'option', kind: 'count', unit: '개', pickable: false })] },
        ],
      },
    ],
  };
}

export function version(changes: Partial<VersionDetail> = {}): VersionDetail {
  return { id: 2, version: 2, label: '12월판', effective_from: '2026-12-01', status: 'ACTIVE', created_by: '시험 관리자', sheet: sheet(), ...changes };
}

export const OLD = version({ id: 1, version: 1, label: '11월판', effective_from: '2026-11-01', status: 'ARCHIVED' });

/** 템플릿에서 화면 몸통만 꺼내 문서에 붙인다. 시험이 끝나면 떼어 낸다. */
function open(template: string, selector: string, api: string): HTMLElement {
  const page = new DOMParser().parseFromString(plainHtml(template), 'text/html');
  const root = document.importNode(need(page, selector), true);
  root.setAttribute('data-api-url', api);
  document.body.append(root);
  const listen = vi.spyOn(window, 'addEventListener');
  onTestFinished(() => {
    root.remove();
    // 앞 시험의 화면이 창에 걸어 둔 일이 다음 시험까지 남지 않게 한다.
    listen.mock.calls.forEach(([name, listener]) => { if (listener) window.removeEventListener(name, listener); });
    listen.mockRestore();
  });
  vi.resetModules();
  return root;
}

export async function openPriceList(): Promise<HTMLElement> {
  const root = open(priceList, '[data-pl-root]', PRICE_API);
  await import('../../../frontend/partner_admin/price-list/main');
  await settled();
  return root;
}

export async function openProfile(): Promise<HTMLElement> {
  const root = open(statementProfile, '[data-sp-root]', PROFILE_API);
  await import('../../../frontend/partner_admin/statement-profile/main');
  await settled();
  return root;
}

/** 칸에 값을 넣는다. 글을 적는 칸은 적는 동안, 고르는 칸은 고른 뒤에 알린다. */
export async function enter(node: HTMLElement, value: string): Promise<void> {
  (node as HTMLInputElement).value = value;
  node.dispatchEvent(new Event('input', { bubbles: true }));
  node.dispatchEvent(new Event('change', { bubbles: true }));
  await settled();
}

export async function submit(root: ParentNode, selector: string): Promise<void> {
  need(root, selector).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  await settled();
}

/** 표에서 이름이 적힌 칸을 누른다. */
export async function pickRow(root: ParentNode, name: string): Promise<void> {
  const cell = Array.from(root.querySelectorAll<HTMLElement>('.foms-pl__pick')).find((node) => node.querySelector('span')?.textContent === name);
  if (!cell) throw new Error(`표에 ${name} 줄이 없습니다.`);
  cell.click();
  await settled();
}

/** 오른쪽 칸에서 이름표로 찾은 칸. */
export function panelField(root: ParentNode, label: string): HTMLInputElement {
  const box = Array.from(root.querySelectorAll<HTMLElement>('[data-pl-panel-body] .foms-pl-f')).find((node) => node.textContent?.startsWith(label));
  if (!box) throw new Error(`오른쪽 칸에 "${label}" 이 없습니다.`);
  return need<HTMLInputElement>(box, 'select, input, textarea');
}

/** 다른 화면으로 떠나려 할 때 브라우저가 막는지. */
export function leaveBlocked(): boolean {
  return !window.dispatchEvent(new Event('beforeunload', { cancelable: true }));
}
