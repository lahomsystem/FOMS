/** 단가표를 카테고리 표로 그린다. 편집 중이면 칸을 바로 고치고 줄을 넣거나 뺀다. */
import { el } from '../lib/dom';
import { KIND_LABEL, badgeClass } from './kinds';
import type { Category, Item, Row, SheetContext } from './model';
import { $, state, status } from './page';
import { clearPanel, showPanel } from './panel';
import { renderTree } from './tree';
import { addItem, eachItem, editable, findRow, fmt, priceOf } from './values';

const ctx: SheetContext = {
  editable: editable,
  changed: function () { setDirty(); renderSheet(); },
  describe: function (item: Item) {
    const hit = findRow(item);
    const price = hit ? priceOf(hit, item) : null;
    return { name: hit ? String(hit.cells[item.name_col] || '') : '', included: !price,
             priceText: price == null || price === 0 ? '금액 빈칸 · 0원 (기본 포함)' : fmt(price) + '원 · VAT 포함' };
  },
  overItems: function () {
    const out: { key: string; name: string }[] = [];
    eachItem(function (row, item) { if (item.kind === 'over') out.push({ key: item.key, name: String(row.cells[item.name_col] || '') }); });
    return out;
  },
};

function setDirty(): void { state.dirty = true; status('● 아직 저장하지 않았습니다 — "저장 (새 판)"을 눌러 주세요', 'dirty'); }

/** 이름 옆에 붙는 계산 방법 표시. 금액이 없는 줄은 '기본 포함'이다. */
function badge(row: Row, item: Item): HTMLElement {
  const price = priceOf(row, item);
  const span = el('span', badgeClass(price ? item.kind : 'included'), price ? (KIND_LABEL[item.kind] || item.kind) : '기본 포함');
  if (item.pickable === false) span.classList.add('foms-pl-kb--hidden');
  return span;
}

function cellNode(cat: Category, row: Row, col: number, ci: number, ri: number): HTMLElement {
  const isPrice = cat.types[col] === 'price';
  const td = el('td', isPrice ? 'foms-pl__pr' : 'foms-pl__nm');
  const item = row.items.filter(function (it) { return it.name_col === col; })[0];
  if (state.editing) {
    const input = el('input', 'foms-pl__input');
    input.value = fmt(row.cells[col]);
    input.setAttribute('aria-label', (cat.headers[col] || '칸') + ' 고치기');
    input.addEventListener('change', function () {
      const raw = input.value.trim();
      const num = raw.replace(/[,\s원]/g, '');
      row.cells[col] = isPrice && /^\d+$/.test(num) ? parseInt(num, 10) : raw;
      if (!isPrice && !item && raw && cat.types[col + 1] === 'price') addItem(row, col, cat);
      ctx.changed();
    });
    td.appendChild(input);
  } else {
    td.appendChild(el('span', null, fmt(row.cells[col])));
  }
  if (item) {
    td.classList.add('foms-pl__pick');
    td.appendChild(badge(row, item));
    const ii = row.items.indexOf(item);
    if (state.sel && state.sel.ci === ci && state.sel.ri === ri && state.sel.ii === ii) td.classList.add('is-selected');
    td.addEventListener('click', function (e) {
      if ((e.target as Element).tagName === 'INPUT') return;
      state.sel = { ci: ci, ri: ri, ii: ii };
      renderSheet();
      showPanel(item, ctx);
    });
  }
  return td;
}

function rowTools(cat: Category, ri: number): HTMLElement {
  const td = el('td', 'foms-pl__tools');
  ([['↑', -1, '위로'], ['↓', 1, '아래로'], ['✕', 0, '줄 빼기']] as const).forEach(function (t) {
    const b = el('button', 'foms-pl__tool', t[0]);
    b.type = 'button'; b.setAttribute('aria-label', t[2]);
    b.addEventListener('click', function () {
      if (t[1] === 0) cat.rows.splice(ri, 1);
      else if (cat.rows[ri + t[1]]) cat.rows.splice(ri + t[1], 0, cat.rows.splice(ri, 1)[0]!);
      state.sel = null;
      clearPanel();
      ctx.changed();
    });
    td.appendChild(b);
  });
  return td;
}

function categoryNode(cat: Category, ci: number): HTMLElement {
  const sec = el('section', 'foms-pl__cat');
  sec.appendChild(el('div', 'foms-pl__cathead', cat.title));
  const table = el('table', 'foms-pl__tab');
  const tr = el('tr');
  cat.headers.forEach(function (h, i) { tr.appendChild(el('th', cat.types[i] === 'price' ? 'foms-pl__pr' : null, h)); });
  if (state.editing) tr.appendChild(el('th'));
  table.appendChild(el('thead')).appendChild(tr);
  const tbody = table.appendChild(el('tbody'));
  cat.rows.forEach(function (row, ri) {
    const line = el('tr');
    cat.headers.forEach(function (_h, col) { line.appendChild(cellNode(cat, row, col, ci, ri)); });
    if (state.editing) line.appendChild(rowTools(cat, ri));
    tbody.appendChild(line);
  });
  sec.appendChild(table);
  if (state.editing) {
    const add = el('button', 'btn btn-outline-secondary btn-sm mt-1', '+ 줄 넣기');
    add.type = 'button';
    add.addEventListener('click', function () {
      cat.rows.push({ cells: cat.headers.map(function () { return ''; }), items: [] });
      ctx.changed();
    });
    sec.appendChild(add);
  }
  return sec;
}

export function renderSheet(): void {
  const left = $('[data-pl-side="left"]'), right = $('[data-pl-side="right"]');
  left.textContent = ''; right.textContent = '';
  $('[data-pl-empty]').hidden = !!state.sheet;
  $('[data-pl-logo]').textContent = state.sheet ? (state.sheet.brand || '').toUpperCase() : '';
  $('[data-pl-sheet]').classList.toggle('is-editing', state.editing);
  $('[data-pl-edit]').textContent = state.editing ? '편집 끝' : '편집하기';
  renderTree(state.sheet, ctx);
  $<HTMLButtonElement>('[data-pl-edit]').disabled = !editable();
  $<HTMLButtonElement>('[data-pl-save-open]').disabled = !state.sheet || !editable();
  if (!state.sheet) return;
  state.sheet.categories.forEach(function (cat, ci) {
    (cat.side === 'right' ? right : left).appendChild(categoryNode(cat, ci));
  });
}
