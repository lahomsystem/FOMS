/** 날짜 판에서 누르고 적는 일. 단계를 바꾸는 단추는 모두 상세 화면으로 간다. */
import { ask } from '../../shell/hub';
import { loadState, safeJsonParse, type State } from './board-data';
import { render, safeUrl, type Context } from './board-render';
import { MSG, prepare, ST, type Meta, type Row, type ServerRow } from './board-row';

export const ROOT_SEL = '.b4-root[data-board-rows]';

/** 담당을 정하는 창을 연다. 목록 화면의 스크립트가 내준다. */
type OpenAssign = (orderId: number) => unknown;

function say(root: HTMLElement, text: string): void {
  const el = root.querySelector('[data-b4-dmsg]') || root.querySelector('[data-b4-toast]');
  if (el) el.textContent = text;
}

function findRow(ctx: Context, id: number): Row | undefined {
  return ctx.all.filter((r) => r.id === id).pop();
}

/** 보는 방식을 바꾸는 단추면 상태를 고치고 true 를 돌려준다. */
function changeView(S: State, t: HTMLElement): boolean {
  const ds = t.dataset;
  if (t.hasAttribute('data-b4-mine')) S.mine = !S.mine;
  else if (ds.st2) S.hide[ds.st2] = !S.hide[ds.st2];
  else if (ds.k) S.key = ds.k;
  else if (ds.day) S.day = ds.day;
  // 생산 넘어감 칸만 남긴다. 끈 칸은 단계 단추로 다시 켠다.
  else if (t.hasAttribute('data-b4-prodonly')) Object.keys(ST).forEach((st) => { S.hide[st] = st !== 'PRODUCTION'; });
  else if (t.hasAttribute('data-b3mine')) S.b3mine = !S.b3mine;
  else return false;
  return true;
}

/** 다시 그리면 누른 카드가 새것으로 바뀌므로 포커스를 돌려준다. */
function pickCard(root: HTMLElement, ctx: Context, id: number): void {
  ctx.S.sel = id;
  render(root, ctx);
  root.querySelector<HTMLElement>(`[data-o4="${id}"]`)?.focus();
}

/** 담당을 정하는 창이 없으면 상세 화면으로 간다. */
function assign(root: HTMLElement, ctx: Context, id: number): void {
  const openAssign = ask<OpenAssign>('openSingleAssignModal');
  if (typeof openAssign === 'function') {
    say(root, MSG.ASSIGN);
    openAssign(id);
    return;
  }
  const row = findRow(ctx, id);
  if (row) window.location.href = safeUrl(row.url);
}

/** 상세 화면이 열릴 때까지 무엇을 하게 되는지 적는다. 여는 일은 링크가 한다. */
function tellNext(root: HTMLElement, ctx: Context, id: number): void {
  const r = findRow(ctx, id);
  if (r && ctx.meta.role !== 'SALES') say(root, MSG[r.st] || '');
}

function onClick(root: HTMLElement, ctx: Context, e: Event): void {
  const t = (e.target as Element).closest<HTMLElement>('button, a');
  if (!t || !root.contains(t)) return;
  const ds = t.dataset;
  if (changeView(ctx.S, t)) render(root, ctx);
  else if (ds.o4) pickCard(root, ctx, Number(ds.o4));
  else if (ds.assign) assign(root, ctx, Number(ds.assign));
  else if (ds.a) tellNext(root, ctx, Number(ds.a));
}

function searchBoxOf(e: Event): HTMLInputElement | null {
  const input = e.target as HTMLInputElement | null;
  return input?.hasAttribute('data-b4-q') ? input : null;
}

/** 글을 칠 때마다 이미 걸러지므로 Enter 는 화면 자판만 내린다. */
function onKey(e: KeyboardEvent): void {
  const input = searchBoxOf(e);
  if (!input || e.key !== 'Enter' || e.isComposing) return;
  e.preventDefault();
  input.blur();
}

function onInput(root: HTMLElement, ctx: Context, e: Event): void {
  const input = searchBoxOf(e);
  if (!input) return;
  ctx.S.q = input.value;
  render(root, ctx);
}

/** 판이 창 바닥에 딱 닿도록 판 위쪽의 높이를 잰다. 판 아래 알림 줄의 높이도 더해야 한 화면에 다 들어온다. */
function fit(root: HTMLElement): void {
  const main = root.querySelector('.b4-main');
  if (!main) return;
  const box = main.getBoundingClientRect();
  const below = root.getBoundingClientRect().bottom - box.bottom;
  root.style.setProperty('--b4-main-top', Math.round(box.top + (window.scrollY || 0) + below) + 'px');
}

export function fitAll(): void {
  document.querySelectorAll<HTMLElement>(ROOT_SEL).forEach(fit);
}

function bind(root: HTMLElement): void {
  if (root.getAttribute('data-b4-bound') === '1') return;
  root.setAttribute('data-b4-bound', '1');
  const meta = safeJsonParse<Meta | null>(root.getAttribute('data-board-meta'), null) || {};
  const rows = safeJsonParse<ServerRow[]>(root.getAttribute('data-board-rows'), []);
  const ctx: Context = { meta: meta, all: prepare(rows, meta), S: loadState() };
  const input = root.querySelector<HTMLInputElement>('[data-b4-q]');
  if (input) input.value = ctx.S.q || '';
  root.addEventListener('click', function (e) { onClick(root, ctx, e); });
  root.addEventListener('keydown', onKey);
  root.addEventListener('input', function (e) { onInput(root, ctx, e); });
  try {
    render(root, ctx);
    fit(root);
  } catch (err) {
    say(root, '판을 그리지 못했어요. 화면을 새로 고쳐 주세요.');
    console.error('[drawing-board-b4]', err);
  }
}

/** 문서에 있는 판을 모두 켠다. 이미 켠 판은 건너뛴다. */
export function init(): void {
  document.querySelectorAll<HTMLElement>(ROOT_SEL).forEach(bind);
}
