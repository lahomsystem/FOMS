/**
 * 그림마다 붙는 종류 딱지를 그린다. 딱지 층은 줌이 걸린 스테이지 안에 있어 도면 좌표를 그대로 쓴다.
 */
import type { AnnoNode, Box, ImageObject, Sheet, SheetObject, Size } from '../core/types';
import { badgeScale, hasInk, inkGrid, place, type BadgeItem, type BadgeSpot, type Ink, type SeenPicture } from './badge-spot';
import { badgeInfo, type BadgeInfo, type BadgeKind } from './badge-text';
import type { Picture } from './pixels';
import { init as initStatus, nextUnsorted, paint, progress as setProgress, scrollShift, waiting, type ProgressOptions } from './status';

export interface BadgeOptions {
  /** 줌 배율이 걸린 스테이지. */
  host: HTMLElement;
  /** 캔버스를 스크롤하는 칸. */
  scroller?: HTMLElement | null;
  /** 이 요소 바로 앞에 칩을 둔다. */
  anchor?: HTMLElement | null;
  getSheet(): Sheet | null;
  nodeFor(id: string): AnnoNode | null;
  threshold?(): number;
  canSave?(): boolean;
  select?(id: string): void;
  selectedId?(): string | null;
  zoom?(): number;
  /** 하나만 골랐을 때 그 그림. */
  soloId?(): string | null;
  /** 딱지가 덮지 않을 양식 칸. */
  zones?(): Box[];
}

/** 화면에 붙인 딱지 하나. */
interface Badge {
  el: HTMLElement;
  pre: HTMLElement;
  label: HTMLElement;
  text: string;
  kind: BadgeKind;
  /** 긴 글의 폭. 0 이면 아직 재지 않았다. */
  fullW: number;
  shortW: number;
  h: number;
  spot: BadgeSpot | null;
  /** 이 그림 하나만 골랐다. */
  picked: boolean;
}

/** 딱지를 붙이는 판. */
interface Board { opt: BadgeOptions; layer: HTMLElement; size: Size | null }

/** 그림을 읽어 나가는 형편. 처음 보는 그림은 `left` 장까지만 재고, 남으면 `more` 가 참이다. */
interface Reading { left: number; more: boolean }

const OFF_KEY = 'foms.drawingWizard.partBadgesOff';
const EVENTS = ['x', 'y', 'width', 'height', 'rotation', 'scaleX', 'scaleY', 'image']
  .map(function (a) { return a + 'Change.dwspb'; }).join(' ');

let board: Board | null = null; // 화면에 이어 붙이기 전에는 없다
const badges: Record<string, Badge> = {}; // 그림 id → 딱지
const watched = new WeakSet<AnnoNode>(); // 움직임을 이미 듣고 있는 노드
let hover: string | null = null; // 마우스가 올라간 그림 id
let off = false; // 앱바 단추로 딱지를 모두 숨겼나
const queued = { all: false, raf: false };

function threshold(opt: BadgeOptions): number { return opt.threshold ? opt.threshold() : 0.5; }

/** 딱지를 보이는 화면이면 그 판. 저장할 수 없는 사람에게는 보이지 않는다. */
function activeBoard(): Board | null { return board && (!board.opt.canSave || board.opt.canSave()) ? board : null; }

function objects(opt: BadgeOptions): SheetObject[] { const s = opt.getSheet(); return ((s && s.objects) || []).filter(Boolean); }

function images(opt: BadgeOptions): ImageObject[] { return objects(opt).filter(function (x) { return x.type === 'image'; }); }

function zoomOf(opt: BadgeOptions): number { return (opt.zoom && opt.zoom()) || 1; }

function soloOf(opt: BadgeOptions): string | null { return opt.soloId ? opt.soloId() : null; }

function rectOf(node: AnnoNode): Konva.ClientRect | null {
  try { return node.getClientRect({ skipShadow: true, skipStroke: true }); } catch (e) { return null; }
}

function box(r: Konva.ClientRect): Box { return { x: r.x, y: r.y, w: r.width, h: r.height }; }

function hit(a: Box, b: Box): boolean { return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h; }

/** 다음 그림 틀에 한 번만 다시 그린다(all = 글까지, 아니면 자리만). */
function schedule(all: boolean): void {
  if (all) { queued.all = true; }
  if (queued.raf) { return; }
  queued.raf = true;
  const raf = window.requestAnimationFrame || function (f: () => void) { return setTimeout(f, 16); };
  raf(function () {
    const full = queued.all;
    queued.raf = false;
    queued.all = false;
    if (full) { render(); } else { placeAll(); }
  });
}

/** 글이 바뀐 딱지만 폭과 높이를 잰다. 읽기를 한데 모아 브라우저가 화면을 한 번만 다시 계산하게 한다. */
function measureNew(): void {
  const todo = Object.values(badges).filter(function (b) { return !b.fullW; });
  todo.forEach(function (b) { b.el.className = 'dws-pbadge dws-pbadge-' + b.kind; });   // 긴 글 모양으로
  todo.forEach(function (b) {
    b.fullW = b.el.offsetWidth || 0;
    b.shortW = b.fullW - (b.pre.offsetWidth || 0);
    b.h = b.el.offsetHeight || 0;
  });
}

/** 그림의 잉크 지도. 돌린 그림과 이번에 다 못 잰 그림은 null 이다. */
function inkOf(node: AnnoNode, reading: Reading): Ink | null {
  // 이 스테이지의 그림 노드에는 불러온 그림이나 뒤집어 그린 canvas 만 들어간다
  const src = 'image' in node && !(node.rotation() % 360) ? node.image() as Picture | undefined : null;
  if (!src) { return null; }
  if (hasInk(src)) { return inkGrid(src); }
  if (reading.left <= 0) { reading.more = true; return null; }
  reading.left -= 1;
  return inkGrid(src);
}

/** 도면 좌표로 잰 딱지 크기. k 는 화면 1px 의 도면 길이다. */
function itemOf(o: ImageObject, badge: Badge, k: number): BadgeItem {
  return { id: o.id, fw: badge.fullW * k, sw: badge.shortW * k, bh: badge.h * k, g: 6 * k, photo: !!(o.part && o.part.label === '사진') };
}

/** 읽는 순서(위 줄부터, 줄 안에서는 왼쪽부터). 먼저 놓은 딱지가 좋은 자리를 갖는다. */
function byReading(a: Box, b: Box): number { return (Math.round(a.y / 40) - Math.round(b.y / 40)) || (a.x - b.x); }

/** 정한 자리에 딱지를 둔다. 자리를 찾지 못했으면 그림 안 왼쪽 위에 둔다. */
function putBadge(badge: Badge, it: BadgeItem, r: Box, found: BadgeSpot | undefined): void {
  const g = it.g || 0, s = found || { x: Math.round(r.x + g), y: Math.round(r.y + g), w: it.fw, h: it.bh, short: false };
  badge.el.style.left = s.x + 'px';
  badge.el.style.top = s.y + 'px';
  badge.spot = s;
}

/** 딱지마다 자리를 다시 고른다. */
function placeAll(): void {
  const now = activeBoard();
  if (!now || off) { return; }
  const { opt, layer } = now, z = zoomOf(opt), k = badgeScale(z) / z;
  const pics: SeenPicture[] = [], items: BadgeItem[] = [], byId: Record<string, SeenPicture> = {};
  const blocks = ((opt.zones && opt.zones()) || []).slice(), reading: Reading = { left: 8, more: false };
  measureNew();
  objects(opt).forEach(function (o) {
    const node = opt.nodeFor(o.id), r = node ? rectOf(node) : null;
    if (!node || !r) { return; }
    if (o.type === 'text') { blocks.push(box(r)); return; }
    if (o.type !== 'image') { return; }
    const pic = byId[o.id] = { id: o.id, r: box(r), ink: inkOf(node, reading) }, badge = badges[o.id];
    pics.push(pic);
    if (badge && badge.fullW) { items.push(itemOf(o, badge, k)); }
  });
  items.sort(function (a, b) { return byReading(byId[a.id]!.r, byId[b.id]!.r); });
  const size = now.size = now.size || { w: layer.offsetWidth || 1478, h: layer.offsetHeight || 1040 };
  const spots = place(pics, items, blocks, size), solo = soloOf(opt);
  items.forEach(function (it) {
    const badge = badges[it.id]!;
    putBadge(badge, it, byId[it.id]!.r, spots[it.id]);
    badge.picked = it.id === solo;
  });
  dim();
  if (reading.more) { schedule(false); }   // 못 잰 잉크는 다음 그림 틀에
}

/** 딱지 모양을 다시 정한다. 마우스를 올린 그림이나 하나만 고른 그림에 걸친 딱지는 흐려지고, 고른 그림의 딱지는 숨는다. */
function dim(): void {
  if (!board) { return; }
  const { opt } = board, focus: Box[] = [];
  [hover, soloOf(opt)].forEach(function (id) {
    const node = id && opt.nodeFor(id), r = node && rectOf(node);
    if (r) { focus.push(box(r)); }
  });
  Object.values(badges).forEach(function (b) {
    const r = b.spot, over = !!r && focus.some(function (h) { return hit(r, h); });
    const cls = 'dws-pbadge dws-pbadge-' + b.kind + (r && r.short ? ' dws-pbadge-short' : '') +
      (b.picked ? ' dws-pbadge-sel' : '') + (over ? ' dws-pbadge-dim' : '');
    if (b.el.className !== cls) { b.el.className = cls; }
  });
}

/** 노드가 움직이거나(끌기·변형·화살표) 그림을 다 불러오면 자리를 다시, 마우스가 오르내리면 흐림만 다시. */
function watch(node: AnnoNode, id: string): void {
  if (watched.has(node)) { return; }
  watched.add(node);
  node.on(EVENTS, function () { schedule(false); });
  node.on('mouseenter.dwspb', function () { hover = id; dim(); });
  node.on('mouseleave.dwspb', function () { if (hover === id) { hover = null; dim(); } });
}

function makeBadge(layer: HTMLElement): Badge {
  const el = layer.appendChild(document.createElement('span'));
  const pre = el.appendChild(document.createElement('span'));
  pre.className = 'dws-pbadge-pre';
  const label = el.appendChild(document.createElement('span'));
  return { el, pre, label, text: '', kind: 'wait', fullW: 0, shortW: 0, h: 0, spot: null, picked: false };
}

/** 딱지에 글을 적는다. 글이 바뀌면 크기를 다시 재게 한다. */
function writeBadge(badge: Badge, info: BadgeInfo): void {
  if (badge.text === info.text && badge.kind === info.kind) { return; }
  badge.pre.textContent = info.pre;
  badge.label.textContent = info.label;
  badge.text = info.text;
  badge.kind = info.kind;
  badge.fullW = 0;
}

/** 딱지와 칩을 지금 시트에 맞춘다. */
function render(): void {
  if (!board) { return; }
  const { opt, layer } = board, list = activeBoard() ? images(opt) : [], th = threshold(opt), wait = waiting(), keep: Record<string, boolean> = {};
  let n = 0, shown = 0;
  list.forEach(function (obj) {
    const info = badgeInfo(obj.part, th, wait);
    if (info.kind === 'unsure') { n += 1; }
    const node = opt.nodeFor(obj.id);
    if (!node || info.kind === 'wait') { return; }
    writeBadge(badges[obj.id] || (badges[obj.id] = makeBadge(layer)), info);
    watch(node, obj.id);
    keep[obj.id] = true;
    shown += 1;
  });
  Object.entries(badges).forEach(function ([id, badge]) {
    if (keep[id]) { return; }
    badge.el.remove();
    delete badges[id];
  });
  paint(n, shown, off);
  placeAll();
}

function layerClass(): string { return 'dws-pbadges dws-ui' + (off ? ' dws-pbadges-off' : ''); }

/** 앱바 딱지 단추. 딱지를 모두 숨기거나 다시 보이고, 이 브라우저에 기억해 둔다. */
function toggleOff(): void {
  off = !off;
  try { window.localStorage.setItem(OFF_KEY, off ? '1' : '0'); } catch (e) { /* 사생활 보호 모드 등 */ }
  if (board) { board.layer.className = layerClass(); }
  schedule(true);
}

/** 그림이 캔버스 칸 안에 보이게 스크롤한다(위쪽은 미니 막대 자리를 남긴다). */
function reveal(opt: BadgeOptions, node: AnnoNode): void {
  const sc = opt.scroller, r = rectOf(node);
  if (!sc || !r) { return; }
  const hr = opt.host.getBoundingClientRect(), cr = sc.getBoundingClientRect();   // 딱지 층은 숨겨져 있을 수 있다
  const z = (opt.zoom && opt.zoom()) || (hr.width / (opt.host.offsetWidth || 1)) || 1;
  const x0 = hr.left + r.x * z, y0 = hr.top + r.y * z;
  sc.scrollLeft += scrollShift(x0, x0 + r.width * z, cr.left + 24, cr.right - 24);
  sc.scrollTop += scrollShift(y0, y0 + r.height * z, cr.top + 64, cr.bottom - 24);
}

/** '미분류 N장 ›' 칩을 누르면 읽는 순서로 다음 미분류 그림을 고르고 화면에 보이게 한다. */
function goNext(): void {
  const now = activeBoard();
  if (!now) { return; }
  const { opt } = now, th = threshold(opt), wait = waiting(), items: { id: string; x: number; y: number; node: AnnoNode; unsure: boolean }[] = [];
  images(opt).forEach(function (obj) {
    const node = opt.nodeFor(obj.id), r = node ? rectOf(node) : null;
    if (node && r) { items.push({ id: obj.id, x: r.x, y: r.y, node: node, unsure: badgeInfo(obj.part, th, wait).kind === 'unsure' }); }
  });
  const id = nextUnsorted(items, opt.selectedId ? opt.selectedId() : null);
  if (!id) { schedule(true); return; }
  items.forEach(function (it) { if (it.id === id) { reveal(opt, it.node); } });
  if (opt.select) { opt.select(id); }
}

/** 다음 그림 틀에 딱지와 칩을 다시 그린다. */
export function refresh(): void { schedule(true); }

/** 지난번에 딱지를 숨겨 두었나. */
function wasOff(): boolean {
  try { return window.localStorage.getItem(OFF_KEY) === '1'; } catch (e) { return false; }
}

/** 딱지 층과 칩을 화면에 이어 붙인다. 두 번 부르면 처음 것이 그대로 남는다. */
export function init(opts: BadgeOptions): void {
  if (board) { return; }
  off = wasOff();
  const layer = document.createElement('div');
  layer.className = layerClass();
  layer.setAttribute('aria-hidden', 'true');
  opts.host.appendChild(layer);
  board = { opt: opts, layer: layer, size: null };
  initStatus(opts.anchor || document.getElementById('dws-save-status'), { next: goNext, eye: toggleOff, changed: refresh });
  if (window.ResizeObserver && opts.host.parentElement) {   // 줌이 바뀌면 딱지가 도면에서 차지하는 크기도 바뀐다
    new window.ResizeObserver(function () { schedule(false); }).observe(opts.host.parentElement);
  }
  schedule(true);
}

/** 몇 장까지 알아봤는지 칩에 알린다. 다 알아봤으면 칩을 숨긴다. */
export function progress(done: number, total: number, opts?: ProgressOptions): void {
  if (setProgress(done, total, opts)) { schedule(true); }
}
