/**
 * 오른쪽 칸 '배치 확인'. 가장 작게 줄어든 그림, 틀 고르기, 그림 크기, 컴퓨터가 본 것과 규칙 켜고 끄기, 다시 배치하기를 맡는다.
 * - 비율은 같은 그림을 예전 화면의 자동 배치로 놓았을 때의 높이에 견준다. 칸으로 정리하기 전에는 정리했을 때의 값을 보인다.
 * - 지금 종이가 낡아 다시 놓으면 크게 커지면 시트를 나누기보다 다시 배치하기를 먼저 권한다.
 * - '컴퓨터가 본 것'은 아는 것만 말한다. 켜고 끄기와 함께 '자세히' 로 접어 두고, 펼쳤는지는 이 브라우저에 남긴다.
 * - '추천' 은 점수가 높은 틀에 늘 붙는다. 사람이 고른 틀이 추천과 다르면 추천 틀로 돌아가는 단추를 보인다.
 */
import type { ImageObject } from '../core/types';
import { el } from '../el';
import { simOf } from '../part/memory';
import { AREA, CROWD_PCT, MIN_TEXT } from './layout-base';
import { button, byId, isReady, percent, shownLayout, templateName } from './parts';
import { afterPct } from './plan';
import * as size from './size';
import { clashes, release } from './slots';
import type { PicSlot, Plan, Preview, ReadyView, Scored, SlotBox, SlotKey, Style, Template, V2Api, V2Settings, View } from './types';

/** `init` 이 넣는다. */
let api!: V2Api;
let els!: ReturnType<typeof findEls>;
/** 마지막으로 그린 것. 접혀 있던 '자세히' 를 펼 때 쓴다. */
let last: View | null = null;
const TOGGLES: [name: keyof V2Settings, label: string][] = [['lowToUnsorted', '확신이 낮으면 미분류로'], ['photoFirst', '사진은 늘 왼쪽 위'],
  ['sameScale', '같은 칸은 같은 배율'], ['lockMoved', '손으로 옮긴 그림은 고정']];
const STYLES: [key: Style, name: string, about: string][] = [['hero', '주 그림 크게', '가장 큰 그림을 크게 · 나머지는 옆에'], ['even', '고르게', '같은 칸은 같은 배율로 한 줄']];
const MINI = { w: 72, h: 53 };
const NAMES: Record<SlotKey, string> = { photo: '사진', bom: '자재', notes: '특이', stamp: '강조', main: 'A', iso: 'B', detail: '상세', plan: '평면', unsorted: '?' };
const DETAIL_KEY = 'foms.dws.v2.detail';
const SEEN_MAX = 10;

function findEls() {
  return {
    summary: byId('dws-v2-summary'), templates: byId('dws-v2-templates'), styles: byId('dws-v2-styles'), size: byId('dws-v2-size'), seen: byId('dws-v2-seen'),
    toggles: byId('dws-v2-toggles'), detailBtn: byId('dws-v2-detail-toggle'), detail: byId('dws-v2-detail'), unpin: byId('dws-v2-unpin'),
    /** 더 보기 메뉴의 항목. 누르면 `unpin` 을 눌러 준다. */
    unpinMenu: document.querySelector<HTMLElement>('[data-v2-for="dws-v2-unpin"]'),
    relayouts: [byId<HTMLButtonElement>('dws-v2-relayout'), byId<HTMLButtonElement>('dws-v2-rearrange')].filter(function (b) { return b !== null; }),
  };
}

function pct(v: number | null): string { return v == null ? '—' : percent(v); }

export function init(given: V2Api): void {
  api = given;
  els = findEls();
  const { detail, detailBtn, unpin } = els;
  els.relayouts.forEach(function (b) { b.addEventListener('click', relayout); });
  if (unpin) { unpin.addEventListener('click', function () { api.unpinAll(); }); }
  if (!detailBtn || !detail) { return; }
  showDetail(detail, detailBtn, readOpen());
  detailBtn.addEventListener('click', function () {
    const on = !!detail.hidden;
    showDetail(detail, detailBtn, on);
    saveOpen(on);
    if (on && last && isReady(last)) { renderSeen(last); }   // 접혀 있는 동안은 그리지 않았다
  });
}

/** '자세히' 를 펼쳐 두었는지. 저장이 막힌 브라우저에서는 늘 접힌 채로 시작한다. */
function readOpen(): boolean { try { return window.localStorage.getItem(DETAIL_KEY) === '1'; } catch { return false; } }

function saveOpen(on: boolean): void { try { window.localStorage.setItem(DETAIL_KEY, on ? '1' : '0'); } catch { /* 이 창에서만 펼친다 */ } }

function showDetail(detail: HTMLElement, detailBtn: HTMLElement, on: boolean): void {
  detail.hidden = !on;
  detailBtn.setAttribute('aria-expanded', on ? 'true' : 'false');
  detailBtn.textContent = on ? '자세히 ▾' : '자세히 ▸';
}

/** 다시 배치한다. 서로 겹친 고정 그림은 고정을 풀어 함께 놓고, 되돌리기 한 번으로 모두 돌아오게 한다. */
function relayout(): void {
  const sh = api.core.sheet(), free = sh ? clashes(sh.objects, api.settings()) : [];
  if (sh && free.length) { api.core.recordUndo(); release(sh.objects, free); }
  api.arrange('button', { undo: !free.length, photo: true, freed: free.length });
}

function labelOf(plan: Plan, id: string): string {
  const { guess, lay, labels } = plan.g;
  return guess[id] ? String(lay[id] || '').replace('·', ' · ') + '?' : (labels[id] || '그림').replace('·', ' · ');
}

/** 큰 그림 가운데 가장 작게 줄어든 비율. */
function bigPct({ plan, pct: now }: ReadyView): number | null {
  const all = plan.g.main.concat(plan.g.iso).map(function (o) { return now[o.id] ?? 0; }).filter(function (p) { return p > 0; });
  return all.length ? Math.min.apply(null, all) : null;
}

/** 요약에 적을 값. 칸으로 정리하기 전에는 놓을 틀의 것이다. */
interface Summary { low: number | null; lowId: string | null; main: number | null; after: number | null; isStale: boolean; isCrowded: boolean }

function summaryOf(view: ReadyView, res: Scored | null): Summary {
  const { plan } = view, text = res?.minText ?? Infinity;
  const { low, lowId, main } = plan.laid ? { low: view.minPct, lowId: view.minId, main: bigPct(view) }
    : { low: res && res.minPct, lowId: res && res.minId, main: res && res.mainPct };
  const after = plan.laid ? afterPct(plan, view.pct) : null;
  return { low: low, lowId: lowId, main: main, after: after, isStale: after != null && low != null && after > low + 0.05,
    isCrowded: (low != null && low < CROWD_PCT) || text < MIN_TEXT };
}

function stateText({ low, main, after, isStale, isCrowded }: Summary): string {
  if (isStale) { return '다시 배치하면 ' + pct(low) + ' → ' + pct(after); }
  return isCrowded ? '그림이 작아요 · 2장으로 나누기를 권해요' : '한 장에 다 들어가요' + (main != null ? ' · 큰 그림 ' + pct(main) : '');
}

function renderSummary(box: HTMLElement, view: ReadyView): void {
  const plan = view.plan, res = shownLayout(plan), sum = summaryOf(view, res), top = el('div', 'dws-v2-sum-top'), row = el('div', 'dws-v2-sum-row');
  box.textContent = '';
  top.appendChild(el('span', 'dws-v2-sum-label', plan.laid ? '가장 작게 줄어든 그림' : '칸으로 정리하면 가장 작은 그림'));
  if (sum.lowId) { top.appendChild(el('span', 'dws-v2-sum-name', labelOf(plan, sum.lowId))); }
  box.appendChild(top);
  row.appendChild(el('span', 'dws-v2-sum-big', pct(sum.low)));
  row.appendChild(el('span', 'dws-v2-sum-state' + (sum.isCrowded && !sum.isStale ? ' dws-v2-sum-warn' : ''), stateText(sum)));
  box.appendChild(row);
  if ((sum.isStale || sum.isCrowded) && api.core.canSave()) {
    box.appendChild(sum.isStale ? button('다시 자동 배치', 'dws-v2-split', relayout) : button('시트 2장으로 나누기', 'dws-v2-split', function () { api.split(); }));
  }
  if (plan.stay) { box.appendChild(el('span', 'dws-v2-sum-note', '그림 밖 메모 ' + plan.stay + '개는 그 자리에 두고 비켜 놓아요')); }
  box.appendChild(el('span', 'dws-v2-sum-note', res && res.pctBase === 'natural' ? '% = 원본 그림 대비' : '% = 지금 양식(예전 화면 자동 배치) 대비'));
}

/** 칸들이 놓일 자리를 작게 그린 그림. */
function mini(slots: SlotBox[]): HTMLElement {
  const m = el('div', 'dws-v2-mini'), sx = MINI.w / (AREA.x1 - AREA.x0), sy = MINI.h / (AREA.y1 - AREA.y0);
  slots.forEach(function (s) {
    const r = el('span', 'dws-v2-mini-slot' + (s.key === 'photo' ? ' dws-v2-mini-photo' : ''), NAMES[s.key]);
    r.style.left = Math.round((s.x - AREA.x0) * sx) + 'px';
    r.style.top = Math.round((s.y - AREA.y0) * sy) + 'px';
    r.style.width = Math.max(4, Math.round(s.w * sx)) + 'px';
    r.style.height = Math.max(4, Math.round(s.h * sy)) + 'px';
    m.appendChild(r);
  });
  return m;
}

/** 미리보기가 달린 고르기 단추. `state` 가 비어 있으면 적지 않는다. */
interface Pick { on: boolean; disabled: boolean; slots: SlotBox[]; name: string; about: string; state: string; run: () => void }

function pickButton({ on, disabled, slots, name, about, state, run }: Pick): HTMLElement {
  const b = button(null, 'dws-v2-tpl', run), txt = el('span', 'dws-v2-tpl-text');
  b.classList.toggle('dws-v2-tpl-on', on);
  b.setAttribute('aria-pressed', on ? 'true' : 'false');
  b.disabled = disabled;
  b.appendChild(mini(slots));
  txt.appendChild(el('span', 'dws-v2-tpl-name', name));
  txt.appendChild(el('span', 'dws-v2-tpl-meta', about));
  if (state) { txt.appendChild(el('span', 'dws-v2-tpl-state', state)); }
  b.appendChild(txt);
  return b;
}

/** 그 틀에서 상세 · 평면 가운데 가장 작은 비율. */
function detailPct(res: Scored, plan: Plan): number | null {
  const all = plan.g.detail.concat(plan.g.plan).map(function (o) { return res.pct[o.id]; }).filter(function (p) { return p !== undefined; });
  return all.length ? Math.min.apply(null, all) : null;
}

function aboutLayout(res: Scored | null, plan: Plan): string {
  if (!res) { return '이 그림으로는 못 놓아요'; }
  const low = detailPct(res, plan);
  return '큰 그림 ' + pct(res.mainPct) + (low != null ? ' · 상세 ' + pct(low) : '');
}

/** 고른 틀만 풀고 추천 틀로 다시 놓는 단추. */
function backButton(rec: Template): HTMLElement {
  const back = button('추천 틀로 돌아가기', 'dws-v2-link dws-v2-tpl-back', function () { api.pickTemplate(''); });
  back.title = '고른 틀을 풀고 추천 틀(' + templateName(rec) + ')로 다시 놓아요 · 고정된 그림은 그 자리에 둬요 · 되돌리기 Ctrl+Z';
  return back;
}

function renderTemplates(box: HTMLElement, { plan }: ReadyView): void {
  const { out, pick } = plan, { rec } = out, can = api.core.canSave();
  box.textContent = '';
  (['band', 'column'] as const).forEach(function (key) {
    const res = out[key], on = plan.laid && plan.template === key;
    box.appendChild(pickButton({ on: on, disabled: !res || !can, slots: res ? res.slots : [], name: templateName(key), about: aboutLayout(res, plan),
      state: [on ? '지금 쓰는 틀' : '', rec === key && res ? '추천' : ''].filter(Boolean).join(' · '), run: function () { api.pickTemplate(key); } }));
  });
  if (can && pick && rec && pick !== rec && out[rec]) { box.appendChild(backButton(rec)); }
}

/** 지금 스타일은 놓인 틀을, 다른 스타일은 미리보기를 보인다. 미리보기가 없으면 두 스타일이 같다. */
function renderStyles(box: HTMLElement, { plan }: ReadyView): void {
  const res = shownLayout(plan), look: Partial<Record<Style, Scored | Preview | null>> = { [plan.style]: res };
  box.textContent = '';
  if (res && res.alt) { look[res.alt.style] = res.alt; }
  STYLES.forEach(function ([key, name, about]) {
    const r = look[key], on = plan.style === key, shown = r || res;
    box.appendChild(pickButton({ on: on, disabled: !res || !api.core.canSave(), slots: shown ? shown.slots : [], name: name,
      about: r ? about + ' · 큰 그림 ' + pct(r.mainPct) : '이 시트는 두 스타일이 같아요', state: on ? '지금 쓰는 스타일' : '', run: function () { pickStyle(key); } }));
  });
  size.render(els.size, res, api, plan.style);
}

/** 크기 스타일을 양식에 적고 다시 배치한다. */
function pickStyle(key: Style): void {
  const sh = api.core.sheet();
  if (!sh || (sh.form.v2_style === 'even' ? 'even' : 'hero') === key) { return; }
  api.core.recordUndo();
  sh.form.v2_style = key;
  api.arrange('style', {});
}

/** 사람이 고른 비슷한 그림을 따른 이름표. 얼마나 닮았는지는 이 창에서 따른 그림만 안다. */
function memText(id: string): string {
  const sim = simOf(id);
  return '사람이 고른 비슷한 그림을 따름' + (typeof sim === 'number' ? ' · 닮음 ' + percent(sim) : '');
}

/** AI 가 짐작한 것과 이름표가 다르거나 확신이 낮은 까닭. 덧붙일 것이 없으면 빈 글자다. */
function guessNote(o: ImageObject, plan: Plan): string {
  const { part } = o, guess = plan.g.guess[o.id];
  if (guess) { return '칸 확신 ' + percent(guess.conf) + ' · 종류 확인'; }
  if (!part || part.src === 'user') { return ''; }
  if (plan.g.labels[o.id] === '미분류' && typeof part.conf === 'number') { return '확신이 낮아 미분류'; }
  if (/\.m$/.test(String(part.head || ''))) { return memText(o.id); }
  return part.ai && part.label && part.label !== '미분류' && part.ai !== part.label ? '짝 규칙으로 고침' : '';
}

function pairNote(o: ImageObject, partner: ImageObject | undefined): string {
  if (!partner) { return ''; }
  const h1 = api.core.hatch(o), h2 = api.core.hatch(partner);
  if (typeof h1 !== 'number' || typeof h2 !== 'number' || Math.abs(h1 - h2) < 0.05) { return '크기가 같은 짝'; }
  return h1 > h2 ? '빗금이 짝보다 많음' : '빗금이 짝보다 적음';
}

/** 그 종류로 본 까닭. */
function reasonOf(o: ImageObject, plan: Plan, partner: ImageObject | undefined): string {
  const conf = o.part?.conf, known = typeof conf === 'number' ? 'AI 확신 ' + percent(conf) : '종류를 아직 몰라요';
  return [o.part?.src === 'user' ? '사람이 고름' : known, guessNote(o, plan), pairNote(o, partner)].filter(Boolean).join(' · ');
}

/** 짝지은 그림의 id. */
function partnersOf(plan: Plan): Record<string, string> {
  const out: Record<string, string> = {};
  plan.input.units.forEach(function ({ members: [a, b, more] }) {
    if (a && b && !more) { out[a.id] = b.id; out[b.id] = a.id; }
  });
  return out;
}

function seenRow(o: ImageObject, plan: Plan, partner: ImageObject | undefined): HTMLElement {
  const row = button(null, 'dws-v2-seen-row', function () { api.selectIds([o.id]); }), img = el('img', 'dws-v2-seen-img'), t = el('span', 'dws-v2-seen-text');
  img.alt = '';
  img.loading = 'lazy';
  img.src = api.core.viewUrl(o.key);
  row.appendChild(img);
  t.appendChild(el('span', 'dws-v2-seen-label', labelOf(plan, o.id)));
  t.appendChild(el('span', 'dws-v2-seen-why', reasonOf(o, plan, partner)));
  row.appendChild(t);
  return row;
}

/** '컴퓨터가 본 것' 목록. */
function renderSeen({ sheet, plan }: ReadyView): void {
  const box = els.seen, partner = partnersOf(plan), imgs = sheet.objects.filter(function (o) { return o.type === 'image'; });
  if (!box) { return; }
  box.textContent = '';
  if (!imgs.length) { box.appendChild(el('span', 'dws-v2-seen-empty', '아직 그림이 없어요')); return; }
  imgs.slice(0, SEEN_MAX).forEach(function (o) { box.appendChild(seenRow(o, plan, imgs.find(function (x) { return x.id === partner[o.id]; }))); });
  if (imgs.length > SEEN_MAX) { box.appendChild(el('span', 'dws-v2-seen-empty', '그 밖 ' + (imgs.length - SEEN_MAX) + '장')); }
}

function renderToggles(box: HTMLElement, view: View): void {
  box.textContent = '';
  TOGGLES.forEach(function ([name, label]) {
    const on = view.settings[name] !== false, row = button(null, 'dws-v2-toggle', function () { api.setSetting(name, !on); });
    row.setAttribute('role', 'switch');
    row.setAttribute('aria-checked', on ? 'true' : 'false');
    row.appendChild(el('span', 'dws-v2-toggle-label', label));
    row.appendChild(el('span', 'dws-v2-switch' + (on ? ' dws-v2-switch-on' : '')));
    box.appendChild(row);
  });
}

/** 고정 풀기 단추. 고정된 것이 있을 때만 몇 개인지와 함께 보인다. */
function renderUnpin(plan: Plan | null, can: boolean): void {
  const { unpin, unpinMenu } = els;
  if (!unpin) { return; }
  const fixed = plan ? Object.keys(plan.g.fixed).length : 0, pins = plan ? Object.keys(plan.g.pins).length : 0;
  unpin.hidden = !(fixed || pins) || !can;
  unpin.textContent = '고정 풀고 모두 다시 (고정 ' + [fixed ? fixed + '장' : '', pins ? '글자 ' + pins : ''].filter(Boolean).join(' · ') + ')';
  if (unpinMenu) { unpinMenu.hidden = unpin.hidden; unpinMenu.textContent = unpin.textContent; }
}

/** 시트가 있을 때만 그리는 것. */
function renderPlan(view: ReadyView): void {
  const { summary, templates, styles, detail } = els;
  if (summary) { renderSummary(summary, view); }
  if (templates) { renderTemplates(templates, view); }
  if (styles) { renderStyles(styles, view); }
  if (!detail || !detail.hidden) { renderSeen(view); }   // 접혀 있으면 펼 때 그린다. 작은 그림을 매번 다시 만들지 않게 한다
}

export function render(view: View): void {
  if (!els.summary) { return; }
  last = view;
  const ready = isReady(view) ? view : null, can = api.core.canSave(), hasImage = !!ready && ready.sheet.objects.some(function (o) { return o.type === 'image'; });
  if (!ready) { [els.summary, els.templates, els.seen].forEach(function (n) { if (n) { n.textContent = ''; } }); }
  els.relayouts.forEach(function (b) { b.disabled = !hasImage || !can; });
  renderUnpin(ready && ready.plan, can);
  if (els.toggles) { renderToggles(els.toggles, view); }
  if (ready) { renderPlan(ready); }
}
