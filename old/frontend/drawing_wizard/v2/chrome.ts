/**
 * 화면 둘레. 자유 배치와 자동 배치 단추, 더 보기 메뉴, 알림 띠, 끌어 놓는 칸, 화면 크기, 저장 상태의 자리, 실측 사진 고르기를 맡는다.
 * - 사람이 누른 배치는 늘 결과를 말한다. 결과가 같으면 화면도 그대로라, 말하지 않으면 단추가 안 되는 것처럼 보인다. 저절로 한 배치는
 *   그림을 옮겼거나 놓을 자리가 없을 때만 말한다.
 * - 알림 띠는 지금 종이가 낡아 다시 놓기만 해도 충분히 커지면, 시트를 나누기보다 다시 배치하기를 먼저 권한다.
 */
import type { MeasurePhoto } from '../core/types';
import { el } from '../el';
import { CROWD_PCT, MIN_TEXT } from './layout-base';
import { button, byId, every, isReady, percent, pictureCount, shownLayout, templateName, type ReadyView, type View } from './parts';
import { afterPct, type diff } from './plan';
import type { Mode, Plan, V2Api } from './types';

/** `init` 이 넣는다. */
let api!: V2Api;
let els!: ReturnType<typeof findEls>;
const ZOOMS = [50, 70, 100, 150];
/** 사람이 누른 배치. 늘 결과를 말한다. */
const TALK = new Set(['button', 'mode', 'banner', 'unpin', 'unpick', 'style', 'size']);
/** 놓을 자리가 없을 때만 말하는 배치. */
const FAIL = new Set(['removed', 'added', 'batch', 'late', 'trimmed', 'moved', 'text', 'pin']);
const UNDO = ' · 되돌리기 Ctrl+Z';

function findEls() {
  return {
    banner: byId('dws-v2-banner'), drop: byId('dws-v2-drop'), zoom: byId<HTMLSelectElement>('dws-v2-zoom'), more: byId('dws-v2-more'),
    moreMenu: byId('dws-v2-more-menu'), sub: byId('dws-customer'), wrap: byId('dws-stage-wrap'),
  };
}

function closeMore(): void {
  if (els.moreMenu) { els.moreMenu.hidden = true; }
  if (els.more) { els.more.setAttribute('aria-expanded', 'false'); }
}

/** 메뉴 항목이 가리키는 원래 단추를 눌러 준다. 처리와 잠금은 그 단추의 것을 그대로 따른다. */
function pressFor(item: Element): void {
  closeMore();
  const target = byId<HTMLButtonElement>(item.getAttribute('data-v2-for') ?? '');
  if (target && !target.disabled) { target.click(); }
}

function wireMore(): void {
  const { more, moreMenu } = els;
  if (!more || !moreMenu) { return; }
  more.addEventListener('click', function (e) {
    e.stopPropagation();
    const open = moreMenu.hidden;
    moreMenu.hidden = !open;
    more.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  document.addEventListener('click', function (e) {
    const at = e.target as Element, item = at.closest('[data-v2-for]');
    if (item) { pressFor(item); return; }
    if (!at.closest('.dws-v2-more')) { closeMore(); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { closeMore(); } });
}

function wireDrop(): void {
  const d = els.drop;
  if (!d) { return; }
  d.addEventListener('click', function () { api.core.pickFiles(); });
  d.addEventListener('dragover', function (e) { e.preventDefault(); e.stopPropagation(); d.classList.add('dws-v2-drop-on'); });
  d.addEventListener('dragleave', function () { d.classList.remove('dws-v2-drop-on'); });
  d.addEventListener('drop', function (e) {
    e.preventDefault();
    e.stopPropagation();
    d.classList.remove('dws-v2-drop-on');
    const files = e.dataTransfer && e.dataTransfer.files;
    if (files && files.length) { api.core.addFiles(files); }
  });
}

function wireZoom(): void {
  const z = els.zoom;
  if (!z) { return; }
  z.addEventListener('change', function () {
    if (z.value === 'fit') { api.core.fitZoom(); } else if (z.value !== 'cur') { api.core.setZoom(parseInt(z.value, 10) / 100); }
    api.refresh();
  });
}

export function init(given: V2Api): void {
  api = given;
  els = findEls();
  const chip = byId('dws-save-status'), holder = byId('dws-v2-tabstatus');
  if (chip && holder) { holder.appendChild(chip); }   // 저장 상태는 탭 줄 오른쪽에 둔다
  every('[data-v2-mode]').forEach(function (b) {
    b.addEventListener('click', function () { api.setMode(b.getAttribute('data-v2-mode') as Mode, true); });
  });
  wireMore();
  wireDrop();
  wireZoom();
  if (els.wrap && window.ResizeObserver) { new window.ResizeObserver(function () { fitWidths(); renderZoom(); }).observe(els.wrap); }   // Ctrl 을 누르고 휠로 확대해도 따라간다
}

/** 끌어 놓는 칸과 범례의 폭을 종이 폭에 맞춘다. */
function fitWidths(): void {
  const w = els.wrap ? els.wrap.offsetWidth : 0;
  if (!w) { return; }
  [els.drop, document.querySelector<HTMLElement>('.dws-v2-legend')].forEach(function (n) { if (n) { n.style.width = w + 'px'; } });
}

/** 배치가 건드리지 않은 것을 덧붙이는 글. */
function keptText(fixed: number, stay: number, freed: number): string {
  return (freed ? ' · 서로 겹친 고정 그림 ' + freed + '장은 풀어 다시 놓았어요' : '') +
    (fixed ? ' · 고정된 그림 ' + fixed + '장은 그 자리에 두었어요([고정 풀고 모두 다시])' : '') +
    (stay ? ' · 그림 밖 메모 ' + stay + '개는 비켜 놓았어요' : '');
}

function noRoomText(fixed: number, stay: number): string {
  if (fixed) { return '칸에 놓을 자리가 없어요 — 고정된 그림 ' + fixed + '장이 자리를 차지해요 · [고정 풀고 모두 다시]'; }
  return '칸에 놓을 자리가 없어요 — ' + (stay ? '그림 밖 메모 ' + stay + '개가 자리를 차지해요 · 옮기거나 지워 주세요' : '그림을 줄이거나 시트를 2장으로 나눠 주세요');
}

/** 저절로 한 배치의 글. 사람이 누른 배치면 null 이다. */
function quietText(reason: string, n: number, removed: number): string | null {
  switch (reason) {
    case 'removed': return n ? (removed ? '그림 ' + removed + '장을 빼고 ' : '') + '남은 그림을 다시 놓았어요' + UNDO : '';
    case 'moved': return n ? '옮긴 그림을 비켜 나머지 ' + n + '장을 다시 놓았어요' + UNDO : '';
    case 'pin': return '옮긴 글자를 고정했어요 — 다시 배치해도 그 자리예요' + (n ? ' · 그림 ' + n + '장은 비켜 놓았어요' : '') + ' · 풀기 [고정 풀고 모두 다시]';
    default: return TALK.has(reason) ? null : '';
  }
}

/** 배치 결과를 알리는 글. 말하지 않을 때는 빈 글자다. `d` 가 null 이면 놓을 자리가 없었다. `removed` 는 지운 그림, `freed` 는 겹쳐서 고정을 푼 그림의 수다. */
export function arrangeText(reason: string, d: ReturnType<typeof diff> | null, plan: Plan, removed = 0, freed = 0): string {
  const fixed = Object.keys(plan.g.fixed).length;
  if (!d) { return TALK.has(reason) || FAIL.has(reason) ? noRoomText(fixed, plan.stay) : ''; }
  const quiet = quietText(reason, d.n, removed), kept = keptText(fixed, plan.stay, freed);
  if (quiet !== null) { return quiet; }
  if (reason === 'unpick') { return '추천 틀(' + templateName(plan.out.best) + ')로 ' + (d.any ? '다시 놓았어요' + UNDO : '이미 놓여 있어요') + kept; }
  return d.any ? movedText(reason, d.n) + kept : '이미 칸에 맞게 놓여 있어요' + kept + (plan.pick ? ' · 고른 틀: ' + templateName(plan.pick) : '');
}

function movedText(reason: string, n: number): string {
  return (n ? '그림 ' + n + '장을 칸에 맞춰 ' + (reason === 'banner' ? '정리했어요' : '다시 놓았어요') : '칸에 맞춰 정리했어요') + UNDO;
}

/** 알림 띠에 적을 것. `act` 는 단추의 글과 할 일이고, 도면을 고칠 수 있을 때만 보인다. */
interface Notice { tone: string; strong: string; rest: string; act?: [label: string, run: () => void] }

/** 그림이나 글자가 작을 때의 알림. 작지 않으면 null. */
function crowdedNotice(view: ReadyView): Notice | null {
  const minText = shownLayout(view.plan)?.minText ?? Infinity, low = view.minPct ?? Infinity, isTiny = minText < MIN_TEXT, isSmall = low < CROWD_PCT;
  if (!isSmall && !isTiny) { return null; }
  const strong = isSmall ? '가장 작은 그림이 ' + percent(low) + '예요' : '치수 글자가 ' + Math.floor(minText) + 'px 로 작아요';
  return (isTiny ? null : growNotice(view, strong)) ?? { tone: 'orange', strong: strong, rest: '시트 2장으로 나누면 그림이 커져요', act: ['시트 2장으로 나누기', function () { api.split(); }] };
}

/** 다시 배치하기만 해도 충분히 커질 때의 알림. 아니면 null. */
function growNotice(view: ReadyView, strong: string): Notice | null {
  const after = afterPct(view.plan, view.pct);
  if (after === null || after < CROWD_PCT) { return null; }
  return { tone: 'blue', strong: strong, rest: '다시 자동 배치하면 ' + percent(after) + '로 커져요 — 시트를 나누지 않아도 돼요',
    act: ['다시 자동 배치', function () { api.arrange('button', { undo: true, photo: true }); }] };
}

function noticeOf(view: ReadyView, hasImage: boolean): Notice {
  const { g, laid } = view.plan;
  if (!hasImage) { return { tone: 'gray', strong: '그림을 끌어 놓으세요', rest: '아래 칸에 스케치업 그림을 끌어 놓거나 붙여넣으면 종류를 알아보고 칸에 넣어요' }; }
  if (!laid) {
    return { tone: 'blue', strong: '예전 화면에서 놓은 그대로예요', rest: '칸으로 정리하면 칸마다 이름이 붙고 그림이 커져요',
      act: ['칸으로 정리하기', function () { api.arrange('banner', { undo: true, photo: true }); }] };
  }
  return crowdedNotice(view) ?? { tone: 'green', strong: '그림 ' + pictureCount(g) + '장' + (g.photo.length ? ' + 실측 사진 ' + g.photo.length + '장' : ''),
    rest: '컴퓨터가 종류를 알아보고 칸에 넣었어요 · 확인 필요 ' + g.unsorted.length + '장' };
}

function renderBanner(view: View): void {
  const b = els.banner;
  if (!b) { return; }
  b.textContent = '';
  b.className = 'dws-v2-banner dws-ui';
  b.hidden = !isReady(view);
  if (!isReady(view)) { return; }
  const { sheet, plan } = view, hasImage = sheet.objects.some(function (o) { return o.type === 'image'; }), { tone, strong, rest, act } = noticeOf(view, hasImage);
  b.classList.add('dws-v2-banner-' + tone);
  b.appendChild(el('strong', 'dws-v2-banner-strong', strong));
  b.appendChild(el('span', 'dws-v2-banner-text', rest));
  b.title = strong + ' — ' + rest;   // 탭 줄이 좁으면 설명이 줄어든다. 마우스를 올리면 다 보인다
  if (!api.core.canSave()) { return; }
  if (act) { b.appendChild(button(act[0], 'dws-v2-banner-btn dws-v2-banner-main', act[1])); }
  if (hasImage && plan.laid && view.arrangedOn === sheet.id) { b.appendChild(button('되돌리기', 'dws-v2-banner-btn', function () { api.core.undo(); })); }
}

function renderZoom(): void {
  const z = els.zoom;
  if (!z) { return; }
  const pct = Math.round(api.core.zoom() * 100), cur = z.querySelector('option[value="cur"]');
  if (cur) { cur.textContent = '화면 ' + pct + '%'; }
  z.value = ZOOMS.indexOf(pct) >= 0 ? String(pct) : 'cur';
}

export function render(view: View): void {
  renderBanner(view);
  renderZoom();
  fitWidths();
  every('[data-v2-mode]').forEach(function (b) {
    const on = b.getAttribute('data-v2-mode') === view.mode;
    b.classList.toggle('dws-v2-mode-on', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  if (els.sub && view.sheet) {
    const f = view.sheet.form, bits = [String(f.product_name || '').trim(), f.construction_date ? '시공 ' + String(f.construction_date).trim() : '']
      .filter(Boolean);
    els.sub.textContent = '(' + api.core.customer() + ')' + (bits.length ? ' ' + bits.join(' · ') : '');
  }
}

/** 사진의 색이 얼마나 다채롭고 밝기가 얼마나 퍼져 있는지. 가로 사진에는 덤을 준다. 다채로움은 Hasler–Süsstrunk 의 셈이다. */
function colorScore(img: HTMLImageElement): number {
  const c = document.createElement('canvas'), W = 48, H = 48, n = W * H;
  c.width = W;
  c.height = H;
  const x = c.getContext('2d')!;   // 없으면 여기서 멈추고, 부른 쪽이 못 읽은 사진으로 친다
  x.drawImage(img, 0, 0, W, H);
  const d = x.getImageData(0, 0, W, H).data;
  let srg = 0, syb = 0, qrg = 0, qyb = 0, sl = 0, ql = 0;
  for (let i = 0; i < d.length; i += 4) {
    const r = d[i]!, g = d[i + 1]!, b = d[i + 2]!, rg = r - g, yb = 0.5 * (r + g) - b, l = 0.299 * r + 0.587 * g + 0.114 * b;
    srg += rg; syb += yb; qrg += rg * rg; qyb += yb * yb; sl += l; ql += l * l;
  }
  const mrg = srg / n, myb = syb / n, ml = sl / n;
  const cf = Math.sqrt(Math.max(0, qrg / n - mrg * mrg) + Math.max(0, qyb / n - myb * myb)) + 0.3 * Math.sqrt(mrg * mrg + myb * myb);
  return cf / 100 + Math.sqrt(Math.max(0, ql / n - ml * ml)) / 64 + (img.naturalWidth > img.naturalHeight ? 0.3 : 0);
}

/** 사진 한 장의 점수. 지금 제품의 사진에는 덤을 준다. 읽지 못하거나 6초 안에 뜨지 않으면 -1 이다. */
function scorePhoto(p: MeasurePhoto, productIndex: number | null): Promise<number> {
  return new Promise(function (resolve) {
    const img = new Image(), timer = window.setTimeout(function () { resolve(-1); }, 6000);
    function finish(v: number): void { window.clearTimeout(timer); resolve(v); }
    img.onload = function () {
      try {
        finish(colorScore(img) + (productIndex != null && p.item_index === productIndex ? 0.5 : 0));
      } catch { finish(-1); }   // 다른 곳의 그림이라 점을 읽을 수 없다
    };
    img.onerror = function () { finish(-1); };
    img.src = p.thumb_url || '';
  });
}

/** 실측 사진 가운데 방이 가장 잘 보일 것 같은 한 장. 앞의 열두 장만 본다. */
export function pickPhoto(photos: MeasurePhoto[]): Promise<MeasurePhoto | null> {
  const list = photos.filter(function (p) { return p && p.key && p.thumb_url; }).slice(0, 12), idx = api.core.sheet()?.product_index ?? null;
  return Promise.all(list.map(function (p) { return scorePhoto(p, idx); })).then(function (scores) {
    let best = -1, at = -1;
    scores.forEach(function (s, i) { if (s > best) { best = s; at = i; } });
    return list[at] ?? null;
  });
}
