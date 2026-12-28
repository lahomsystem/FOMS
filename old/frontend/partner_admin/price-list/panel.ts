/** 오른쪽 칸. 표에서 고른 줄의 계산 정보를 고친다. 고친 값은 줄에 바로 넣고, 저장은 화면 위쪽 단추가 한다. */
import { el } from '../lib/dom';
import { KINDS, UNITS, kindHelp } from './kinds';
import type { Item, SheetContext } from './model';
import { field, input, lines, select, splitLines } from './panel-fields';

/** 계산 방법에 따라 더 적을 칸. 크기 구간이면 구간과 묶음, 넘친 만큼이면 몇 mm마다 더할지 적는다. */
function condFields(item: Item, ctx: SheetContext, box: HTMLElement): void {
  const cond = item.cond || (item.cond = {});
  if (item.kind === 'band') {
    const dim = select([['width', '가로'], ['depth', '깊이']], cond.dim || 'width');
    dim.addEventListener('change', function () { cond.dim = dim.value; ctx.changed(); });
    box.appendChild(field('기준 치수', dim));
    (['min', 'max'] as const).forEach(function (bound) {
      const node = input(cond[bound], 'number');
      node.min = '0';
      node.addEventListener('input', function () {
        if (node.value === '') delete cond[bound]; else cond[bound] = parseInt(node.value, 10);
        ctx.changed();
      });
      box.appendChild(field(bound === 'min' ? '최소 mm (비우면 0)' : '최대 mm (비우면 제한 없음)', node));
    });
    const group = input(cond.group);
    group.addEventListener('input', function () { cond.group = group.value.trim(); ctx.changed(); });
    box.appendChild(field('구간 묶음 이름', group, '이름이 같은 줄끼리 한 묶음입니다. 치수에 맞는 줄 하나를 고릅니다.'));
    const overs = [['', '(없음)']].concat(ctx.overItems().map(function (o) { return [o.key, o.name]; }));
    const over = select(overs, cond.over_key || '');
    over.addEventListener('change', function () {
      if (over.value) cond.over_key = over.value; else delete cond.over_key;
      ctx.changed();
    });
    box.appendChild(field('넘치면 이 줄', over, '이 줄이 묶음에서 가장 큰 구간일 때만 씁니다. 넘은 길이만큼 더할 줄을 고르세요.'));
  } else if (item.kind === 'over') {
    const per = input(cond.per || 100, 'number');
    per.min = '1';
    per.addEventListener('input', function () { cond.per = parseInt(per.value, 10) || 100; ctx.changed(); });
    box.appendChild(field('몇 mm마다', per));
  }
}

type Path = [string, string];

/** 대분류와 중분류를 적는 칸 한 쌍. 대분류를 비우면 분류를 지우고, 중분류를 비우면 대분류 이름을 그대로 쓴다. */
function treePair(path: string[] | undefined, onSave: (path: Path | null) => void, holder?: string[]): [HTMLInputElement, HTMLInputElement] {
  const big = input((path || [])[0] || '');
  const mid = input((path || [])[1] || '');
  big.placeholder = (holder || [])[0] || '예: 붙박이장';
  mid.placeholder = (holder || [])[1] || '예: 여닫이';
  function save(): void { const b = big.value.trim(); onSave(b ? [b, mid.value.trim() || b] : null); }
  big.addEventListener('input', save);
  mid.addEventListener('input', save);
  return [big, mid];
}

/** 협력사 고르기 창에서 묶일 분류. 이름이 여럿인 줄은 이름마다 분류를 다르게 둘 수 있다. */
function treeFields(item: Item, ctx: SheetContext, body: HTMLElement): void {
  const pair = treePair(item.tree, function (path) { if (path) item.tree = path; else delete item.tree; ctx.changed(); });
  body.appendChild(field('분류 — 대분류', pair[0], '비우면 협력사 고르기 창의 "기타"에 보입니다.'));
  body.appendChild(field('분류 — 중분류', pair[1], '비우면 대분류 이름을 그대로 씁니다.'));
  const names = item.pick_names || [];
  if (names.length < 2) return;
  names.forEach(function (name) {
    const own = (item.tree_by_name || {})[name];
    const p = treePair(own, function (path) {
      const map = Object.assign({}, item.tree_by_name || {});
      if (path) map[name] = path; else delete map[name];
      if (Object.keys(map).length) item.tree_by_name = map; else delete item.tree_by_name;
      ctx.changed();
    }, item.tree);
    const row = el('div', 'foms-pl-tree-pair');
    row.appendChild(p[0]);
    row.appendChild(p[1]);
    body.appendChild(field('"' + name + '"만 다른 분류', row, '비우면 위 분류를 따릅니다.'));
  });
}

/** 이 줄이 보이는 곳과 단위. */
function placeFields(item: Item, ctx: SheetContext, body: HTMLElement): void {
  const role = select([['product', '제품 — 제품명 목록에 보임'], ['option', '옵션 — 옵션 목록에 보임']], item.role);
  role.addEventListener('change', function () { item.role = role.value; ctx.changed(); });
  body.appendChild(field('보이는 곳', role));

  const unit = select(UNITS.map(function (u) { return [u, u]; }), item.unit);
  unit.addEventListener('change', function () { item.unit = unit.value; ctx.changed(); });
  body.appendChild(field('단위', unit));
}

/** 계산 방법. 방법을 바꾸면 그 아래 적어 둔 값은 비운다. */
function kindFields(item: Item, ctx: SheetContext, body: HTMLElement): void {
  const kind = select(KINDS.map(function (k) { return [k[0], k[1]]; }), item.kind);
  const help = el('p', 'foms-pl-f__help', kindHelp(item.kind));
  const condBox = el('div', 'foms-pl-cond');
  kind.addEventListener('change', function () {
    item.kind = kind.value;
    item.cond = {};
    help.textContent = kindHelp(item.kind);
    condBox.textContent = '';
    condFields(item, ctx, condBox);
    ctx.changed();
  });
  body.appendChild(field('계산 방법', kind));
  body.appendChild(help);
  condFields(item, ctx, condBox);
  body.appendChild(condBox);
}

/** 협력사 화면에 보일 이름과 고르는 이름. */
function nameFields(item: Item, ctx: SheetContext, body: HTMLElement, name: string): void {
  const label = input(item.partner_label);
  label.placeholder = name || '';
  label.addEventListener('input', function () { item.partner_label = label.value.trim(); ctx.changed(); });
  body.appendChild(field('협력사에게 보일 이름', label, '비우면 단가표 이름을 씁니다.'));

  const picks = lines(item.pick_names);
  picks.addEventListener('input', function () { item.pick_names = splitLines(picks.value); ctx.changed(); });
  body.appendChild(field('협력사가 고르는 이름 (한 줄에 하나)', picks, '예: 몰딩 여닫이, 무몰딩 여닫이 — 모두 이 줄 단가로 계산합니다.'));
}

function onlyField(item: Item, ctx: SheetContext, body: HTMLElement): void {
  const only = lines(item.for_products);
  only.addEventListener('input', function () { item.for_products = splitLines(only.value); ctx.changed(); });
  body.appendChild(field('이 제품일 때만 보임 (한 줄에 하나)', only, '비우면 모든 제품. 예: 침대 붙박이장.'));
}

function visibleField(item: Item, ctx: SheetContext, body: HTMLElement): void {
  const vis = el('input', 'form-check-input');
  vis.type = 'checkbox';
  vis.checked = item.pickable !== false;
  vis.addEventListener('change', function () { item.pickable = vis.checked; ctx.changed(); });
  const visWrap = el('label', 'form-check foms-pl-f');
  visWrap.appendChild(vis);
  visWrap.appendChild(el('span', 'form-check-label', '협력사 목록에 보임 (끄면 명세서에서 우리 CS만 넣을 수 있음)'));
  body.appendChild(visWrap);
}

/** 고른 줄의 계산 정보를 오른쪽 칸에 채운다. 옛 판이면 칸을 모두 잠근다. */
export function showPanel(item: Item, ctx: SheetContext): void {
  const body = document.querySelector<HTMLElement>('[data-pl-panel-body]');
  const empty = document.querySelector<HTMLElement>('[data-pl-panel-empty]');
  if (!body) return;
  body.textContent = '';
  body.hidden = false;
  if (empty) empty.hidden = true;
  const info = ctx.describe(item);
  body.appendChild(el('h2', 'h6 mb-0', info.name || '(이름 없음)'));
  body.appendChild(el('div', 'text-muted small mb-2', info.priceText));
  const editable = ctx.editable();

  placeFields(item, ctx, body);
  kindFields(item, ctx, body);
  if (info.included) body.appendChild(el('p', 'foms-pl-f__note', '금액이 없어 기본 포함입니다. 명세서에 따로 줄을 만들지 않고 제품 줄 비고에 이름만 적습니다.'));
  nameFields(item, ctx, body, info.name);
  if (item.role === 'product') treeFields(item, ctx, body);
  if (item.role === 'option') onlyField(item, ctx, body);
  visibleField(item, ctx, body);

  body.querySelectorAll<HTMLInputElement>('select, input, textarea').forEach(function (node) { node.disabled = !editable; });
  if (!editable) body.appendChild(el('p', 'foms-pl-f__note', '옛 판은 볼 수만 있습니다. 지금 쓰는 판에서 고쳐 주세요.'));
}

export function clearPanel(): void {
  const body = document.querySelector<HTMLElement>('[data-pl-panel-body]');
  const empty = document.querySelector<HTMLElement>('[data-pl-panel-empty]');
  if (body) { body.textContent = ''; body.hidden = true; }
  if (empty) empty.hidden = false;
}
