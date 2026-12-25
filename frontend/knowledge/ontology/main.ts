/**
 * 온톨로지 화면을 켠다.
 *
 * - 처음에 온톨로지 값을 한 번 읽어(수는 내가 볼 수 있는 범위 안에서 센다. ERP 칸은 ERP 읽기가 켜진 사람에게만 온다)
 *   왼쪽 목록과 오른쪽 점검 질문을 그린다.
 * - 고르는 자리(왼쪽 줄 · 길 표시 · 연결된 항목 · '모두 보기')는 모두 data-onto-kind · data-onto-id 를 단다. 지식 유형과
 *   ERP 정보 종류의 상세는 한 번 읽으면 기억한다. 고른 것은 주소(?tab=onto&kind=&id=)에 남겨 새로 고침과 링크 나눔이
 *   같은 상세를 연다. 처음 고를 것은 ERP 칸이 있으면 주문, 없으면 제품 라인이다.
 * - 유형 지도 보기(data-ds-onto-view="map")에서는 목록과 점수만 그리고, 줄을 누르면 온톨로지 보기의 그 상세로 간다.
 *   지도 그림은 다른 묶음(knowledge-map)이 그리며, 둘은 값을 주고받지 않는다.
 * - 문장으로 고치기를 쓸 수 있는 사람이면 화면에 data-fill-url · data-fill-kinds 가 있다.
 * 글은 textContent 로만 넣는다.
 */

import type { Display } from '../lib/types';
import { clear, getJson, safeJsonParse, setStatus } from '../shell/dom';
import { definition, erpType, knowledgeType } from './detail';
import type { DetailCtx } from './detail';
import { filterNav, markNav, renderNav, renderScore, renderSource, setGroup, startKit } from './kit';
import { renderLinking } from './linking';
import type { Linking } from './linking';
import type { ErpDetail, Pick, Summary, TypeDetail } from './types';
import { defaultPick, navModel, pickFromQuery, pickQuery } from './view';
import type { FillKinds } from './view';

type Ctx = Omit<DetailCtx, 'summary'> & { summary: Summary | null; qualityUrl: string };
type Loaded = TypeDetail | ErpDetail;

/** 화면 하나의 자리와 지금 상태. */
interface Page {
  ctx: Ctx;
  mapView: boolean;
  ontoUrl: string;
  status: Element | null;
  detail: Element | null;
  side: Element | null;
  nav: Element | null;
  toggle: Element | null;
  scoreBox: Element | null;
  sourceBox: HTMLElement | null;
  cache: Record<string, Record<string, Loaded>>;
  seq: number;
}

function show(page: Page, nodes: (Node | null)[]): void {
  const detail = page.detail;
  if (!detail) return;
  clear(detail);
  nodes.forEach(function (node) { if (node) detail.appendChild(node); });
}

function detailUrl(page: Page, pick: Pick): string {
  return pick.kind === 'erp' ? page.ontoUrl + '/erp/' + encodeURIComponent(String(pick.id).replace(/^erp:/, ''))
                             : page.ontoUrl + '/types/' + encodeURIComponent(pick.id);
}

/** 상세 값(한 번 읽으면 기억). 못 읽으면 null 이고 까닭은 알림 줄에 쓴다. */
async function loadDetail(page: Page, pick: Pick): Promise<Loaded | null> {
  const box = page.cache[pick.kind]!;
  if (box[pick.id]) return box[pick.id]!;
  setStatus(page.status, '불러오는 중입니다…');
  const res = await getJson<Loaded>(detailUrl(page, pick));
  if (!res.ok) {
    setStatus(page.status, res.error || '불러오지 못했습니다.', 'error');
    return null;
  }
  setStatus(page.status, '');
  box[pick.id] = res.data as Loaded;
  return res.data as Loaded;
}

function normal(page: Page, pick: Pick | null): Pick {
  const s = page.ctx.summary!;
  if (!pick || pick.kind === 'home') return defaultPick(s);
  if ((pick.kind === 'erp' || pick.kind === 'erp_actions') && !s.erp) return defaultPick(s);
  if (pick.kind === 'linking' && !page.ctx.qualityUrl) return defaultPick(s); // 관리자가 아니면 주소에 써도 열리지 않는다
  return pick;
}

/** 지식 연결 현황은 열 때만 읽어서 그린다. */
async function openLinking(page: Page, mine: number): Promise<void> {
  renderSource(page.sourceBox, null);
  setStatus(page.status, '불러오는 중입니다…');
  const res = await getJson<{ linking: Linking }>(page.ctx.qualityUrl);
  if (mine !== page.seq) return; // 더 늦은 고르기가 이미 나갔다
  if (!res.ok || !res.data) {
    setStatus(page.status, res.error || '불러오지 못했습니다.', 'error');
    return;
  }
  setStatus(page.status, '');
  show(page, renderLinking(res.data.linking));
}

/** 고른 것을 왼쪽 목록과 주소에 남긴다. */
function remember(page: Page, pick: Pick): void {
  if (page.nav) markNav(page.nav, pick);
  if (window.history && window.history.replaceState) {
    window.history.replaceState(null, '', page.ctx.pageUrl + '?' + pickQuery(pick));
  }
}

async function open(page: Page, asked: Pick | null): Promise<void> {
  if (!page.ctx.summary) return;
  const pick = normal(page, asked);
  if (page.mapView) {
    window.location.href = page.ctx.pageUrl + '?' + pickQuery(pick);
    return;
  }
  remember(page, pick);
  const mine = ++page.seq;
  if (pick.kind === 'linking') {
    openLinking(page, mine);
    return;
  }
  const ctx = page.ctx as DetailCtx;
  if (pick.kind !== 'type' && pick.kind !== 'erp') {
    renderSource(page.sourceBox, null);
    show(page, definition(ctx, pick.kind));
    return;
  }
  const data = await loadDetail(page, pick);
  if (mine !== page.seq || !data) return; // 더 늦은 고르기가 이미 나갔다 · 못 읽음
  renderSource(page.sourceBox, pick.kind === 'erp' ? data as ErpDetail : null);
  show(page, pick.kind === 'erp' ? erpType(ctx, data as ErpDetail) : knowledgeType(ctx, data as TypeDetail));
}

/** 폰 목록 접기 · 펴기(PC 에서는 단추가 안 보이고 목록이 늘 펴져 있다). */
function setSide(page: Page, open: boolean): void {
  if (!page.side || !page.toggle) return;
  page.side.classList.toggle('is-open', open);
  page.toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function pickOf(node: Element): Pick {
  return { kind: node.getAttribute('data-onto-kind') as string, id: node.getAttribute('data-onto-id') as string };
}

function onPick(page: Page, event: Event): void {
  const target = event.target as Element;
  const group = target.closest('[data-onto-group]');
  if (group && page.nav) {
    setGroup(page.nav, group.getAttribute('data-onto-group'), group.getAttribute('aria-expanded') !== 'true');
    return;
  }
  const btn = target.closest('[data-onto-kind]');
  if (!btn) return;
  setSide(page, false);
  open(page, pickOf(btn));
}

async function load(page: Page): Promise<void> {
  setStatus(page.status, '불러오는 중입니다…');
  const res = await getJson<Summary>(page.ontoUrl);
  if (!res.ok) {
    setStatus(page.status, res.error || '불러오지 못했습니다.', 'error');
    return;
  }
  page.ctx.summary = res.data as Summary;
  setStatus(page.status, '');
  if (page.nav) renderNav(page.nav, navModel(page.ctx.summary));
  if (page.scoreBox) renderScore(page.scoreBox, page.ctx.summary, !!page.ctx.qualityUrl);
  if (!page.mapView) open(page, pickFromQuery(window.location.search));
}

function readCtx(root: Element): Ctx {
  return {
    display: safeJsonParse<Display>(root.getAttribute('data-display'), {} as Display), summary: null,
    itemBase: root.getAttribute('data-item-base') || '/brain/items/', pageUrl: root.getAttribute('data-page-url') || '/brain',
    fill: root.hasAttribute('data-fill-url')
      ? { url: root.getAttribute('data-fill-url') as string,
          kinds: safeJsonParse<FillKinds>(root.getAttribute('data-fill-kinds'), {} as FillKinds) }
      : null,
    qualityUrl: root.getAttribute('data-quality-url') || '' // 관리자만 달린다
  };
}

export function startOnto(root: HTMLElement): void {
  startKit();
  const side = document.querySelector('[data-ds-onto-side]');
  const aside = document.querySelector('[data-ds-onto-aside]');
  const nav = side && side.querySelector('[data-ds-onto-nav]');
  const find = side && side.querySelector<HTMLInputElement>('[data-ds-onto-find]');
  const toggle = side && side.querySelector('[data-ds-onto-side-toggle]');
  const page: Page = {
    ctx: readCtx(root), mapView: root.getAttribute('data-ds-onto-view') === 'map',
    ontoUrl: root.getAttribute('data-onto-url') as string, status: root.querySelector('[data-ds-onto-status]'),
    detail: root.querySelector('[data-ds-onto-detail]'), side: side, nav: nav, toggle: toggle,
    scoreBox: aside && aside.querySelector('[data-ds-onto-cq]'),
    sourceBox: aside && aside.querySelector<HTMLElement>('[data-ds-onto-source]'),
    cache: { type: {}, erp: {} }, seq: 0
  };
  const pick = function (event: Event): void { onPick(page, event); };
  if (nav) nav.addEventListener('click', pick);
  if (page.detail) page.detail.addEventListener('click', pick);
  if (aside) aside.addEventListener('click', pick);
  if (find && nav) find.addEventListener('input', function () { filterNav(nav, find.value); });
  if (toggle) toggle.addEventListener('click', function () { setSide(page, !side!.classList.contains('is-open')); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => load(page), { once: true });
  else load(page);
}

const found = document.querySelector<HTMLElement>('[data-ds-onto]');
if (found) startOnto(found);
