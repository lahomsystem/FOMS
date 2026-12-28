/** 제품 분류로 보기. 협력사 고르기 창과 같은 차례로 대분류와 중분류를 묶어 보인다. */
import { el } from '../lib/dom';
import { KIND_LABEL, badgeClass } from './kinds';
import type { Item, Sheet, SheetContext } from './model';

type Tree = Record<string, Record<string, { name: string; item: Item }[]>>;

/** 고르는 이름을 대분류와 중분류로 묶는다. 차례는 판에 적힌 대로이고, 적혀 있지 않으면 먼저 나온 것이 앞이다. '기타'는 맨 뒤다. */
function group(sheet: Sheet, ctx: SheetContext): { tree: Tree; order: string[] } {
  const tree: Tree = {};
  const order: string[] = [];
  sheet.categories.forEach(function (cat) {
    cat.rows.forEach(function (row) {
      row.items.forEach(function (item) {
        if (item.role !== 'product' || item.pickable === false) return;
        const names = (item.pick_names || []).length ? item.pick_names! : [item.partner_label || ctx.describe(item).name];
        names.forEach(function (name) {
          const own = (item.tree_by_name || {})[name];
          const path = own && own[0] ? own : (Array.isArray(item.tree) && item.tree[0] ? item.tree : ['기타', cat.title || '제품']);
          const big = path[0]!;
          const mid = path[1] || big;
          if (!tree[big]) { tree[big] = {}; order.push(big); }
          if (!tree[big]![mid]) tree[big]![mid] = [];
          tree[big]![mid]!.push({ name: name, item: item });
        });
      });
    });
  });
  const rank = sheet.tree_order || [];
  function at(big: string): number { const i = rank.indexOf(big); return big === '기타' ? 1e6 : (i < 0 ? 1e3 + order.indexOf(big) : i); }
  order.sort(function (a, b) { return at(a) - at(b); });
  return { tree: tree, order: order };
}

function move(sheet: Sheet, ctx: SheetContext, order: string[], i: number, step: number): void {
  const list = order.filter(function (b) { return b !== '기타'; });
  const j = i + step;
  if (j < 0 || j >= list.length) return;
  const t = list[i]!; list[i] = list[j]!; list[j] = t;
  sheet.tree_order = list;
  ctx.changed();
}

export function renderTree(sheet: Sheet | null, ctx: SheetContext): void {
  const box = document.querySelector<HTMLElement>('[data-pl-tree]');
  if (!box) return;
  box.textContent = '';
  box.hidden = !sheet;
  if (!sheet) return;
  const g = group(sheet, ctx);
  const head = box.appendChild(el('div', 'foms-pl-tree__head'));
  head.appendChild(el('h2', null, '제품 분류'));
  head.appendChild(el('span', 'small text-muted', '협력사 고르기 창에 이 차례로 보입니다. 분류는 표에서 제품 이름을 눌러 오른쪽에서 고칩니다.'));
  const canMove = ctx.editable();
  g.order.forEach(function (big, i) {
    const mids = g.tree[big]!;
    const count = Object.keys(mids).reduce(function (n, m) { return n + mids[m]!.length; }, 0);
    const card = box.appendChild(el('details', 'foms-pl-tree__big' + (big === '기타' ? ' foms-pl-tree__big--etc' : '')));
    card.open = true;
    const sum = card.appendChild(el('summary', null, big));
    sum.appendChild(el('span', 'foms-pl-tree__count', count + '개'));
    if (canMove && big !== '기타') {
      ([['▲', -1, '위로'], ['▼', 1, '아래로']] as const).forEach(function (m) {
        const b = sum.appendChild(el('button', 'foms-pl-tree__move', m[0]));
        b.type = 'button';
        b.setAttribute('aria-label', big + ' ' + m[2]);
        b.disabled = (m[1] < 0 && i === 0) || (m[1] > 0 && g.order[i + 1] == null) || (m[1] > 0 && g.order[i + 1] === '기타');
        b.addEventListener('click', function (ev) { ev.preventDefault(); move(sheet, ctx, g.order, i, m[1]); });
      });
    }
    Object.keys(mids).forEach(function (mid) {
      card.appendChild(el('h3', 'foms-pl-tree__mid', mid));
      mids[mid]!.forEach(function (r) {
        const line = card.appendChild(el('div', 'foms-pl-tree__row'));
        line.appendChild(el('span', 'foms-pl-tree__name', r.name));
        line.appendChild(el('span', badgeClass(r.item.kind), KIND_LABEL[r.item.kind] || r.item.kind));
        line.appendChild(el('span', 'foms-pl-tree__price', ctx.describe(r.item).priceText));
      });
    });
  });
}
