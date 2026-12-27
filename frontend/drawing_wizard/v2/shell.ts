/**
 * 새 화면(v2)의 조각들을 마법사에 잇고, 언제 칸에 놓을지를 정한다.
 * - '자동 배치' 일 때만 저절로 놓는다. 그림을 올리거나 지우거나 여백을 자르거나 종류가 바뀌었을 때, 틀이나 규칙을 바꿨을 때다. 시트를 열기만
 *   해서는 옮기지 않는다. 다른 시트에 올린 묶음은 그 시트를 열 때 놓는다.
 * - 사람이 한 일과 그 뒤의 배치는 되돌리기 한 번으로 돌아간다. 바뀐 것이 없으면 되돌리기를 남기지 않는다.
 * - 실측 사진은 시트마다 한 번 저절로 골라 넣는다. AI 가 세부 종류는 몰라도 칸은 짐작했으면 양식의 `v2_ai` 에 적어 그 칸에 놓는다.
 * - 사람이 종류를 고르면 손으로 옮겨 고정한 것을 풀어 새 칸으로 보낸다. 손으로 옮기거나 키운 그림은 고정하고 나머지가 비켜 간다.
 */
import type { ImageObject, PartLabel, Sheet } from '../core/types';
import * as chrome from './chrome';
import * as left from './left';
import * as paper from './paper';
import { byId, every } from './parts';
import { apply, build, diff, nowPct, splitGroups } from './plan';
import * as right from './right';
import { clashes, formatGuess, isFixed, moved, parseGuess, release } from './slots';
import * as text from './text';
import type { ArrangeOptions, BaseSizes, CoreEvent, Family, Guess, IdSet, Mode, Percents, Plan, Scored, Template, V2Api, V2Core, V2Settings } from './types';

const SET_KEY = 'foms.dws.v2.settings';
const MODE_KEY = 'foms.dws.v2.mode';
const WAIT = 450;
/** `init` 이 넣는다. */
let core!: V2Core;
const settings: V2Settings = { lowToUnsorted: true, photoFirst: true, sameScale: true, lockMoved: true };
let mode: Mode = 'auto';
let last: Plan | null = null;
let baseCache: { key: string; val: BaseSizes } = { key: '', val: {} };
let refreshTimer = 0;
let arrangeTimer = 0;
const autoPhoto: IdSet = {};
let awaitingPhoto = false;
let arrangedOn = ''; // 마지막으로 그림을 옮긴 시트. 알림 띠의 [되돌리기]가 이 시트에서만 보인다
let gone: { n: number; ids: IdSet } = { n: 0, ids: {} }; // 지운 그림. 다음 배치의 알림에 쓰고, 그 사이 되돌렸는지 가린다
const batched: IdSet = {}; // 묶음 배치가 끝난 그림. 뒤늦게 온 AI 이름표인지 가린다
const waiting: IdSet = {}; // 다른 시트를 보는 동안 묶음 올리기가 끝난 시트

function read(key: string): string | null { try { return window.localStorage.getItem(key); } catch { return null; } }

function write(key: string, v: string): void { try { window.localStorage.setItem(key, v); } catch { /* 저장이 막힌 브라우저에서는 이 창에서만 쓴다 */ } }

function settingNames(): (keyof V2Settings)[] { return Object.keys(settings) as (keyof V2Settings)[]; }

function loadSettings(): void {
  try {
    const saved = JSON.parse(read(SET_KEY) || '{}') as Partial<Record<keyof V2Settings, unknown>>;
    settingNames().forEach(function (k) { const v = saved[k]; if (typeof v === 'boolean') { settings[k] = v; } });
  } catch { /* 읽지 못하면 처음 값을 쓴다 */ }
  mode = read(MODE_KEY) === 'free' ? 'free' : 'auto';
}

/** 비율의 기준. 그림이 뜨면 치수 글자 높이를 알게 되므로 다시 잰다. */
function baseline(imgs: ImageObject[]): BaseSizes {
  const sh = core.sheet(), key = (sh ? sh.id : '') + '|' + imgs.map(function (o) {
    return [o.id, o.natural_w || o.w, o.natural_h || o.h, (o.part && o.part.label) || '', core.image(o.id) ? 1 : 0].join(':');
  }).join(';');
  if (baseCache.key !== key) { baseCache = { key: key, val: core.baseline(imgs) }; }
  return baseCache.val;
}

function buildPlan(sheet: Sheet): Plan {
  return build(sheet, { items: core.items, baseline: baseline, productText: core.productText(), settings: settings });
}

/** 지금 시트의 화면을 다시 그린다. 잇달아 불러도 한 번만 그린다. */
function refresh(): void {
  if (refreshTimer) { return; }
  refreshTimer = window.setTimeout(function () { refreshTimer = 0; refreshNow(); }, 60);
}

/** 가장 작게 줄어든 그림. 사진과 종류를 고르기 전 그림은 뺀다. */
function smallest(plan: Plan, pct: Percents): { minId: string | null; minPct: number | null } {
  let minId: string | null = null, minPct: number | null = null;
  for (const [id, p] of Object.entries(pct)) {
    const skip = plan.g.labels[id] === '사진' || plan.g.unsorted.some(function (o) { return o.id === id; });
    if (!skip && (minPct === null || p < minPct)) { minPct = p; minId = id; }
  }
  return { minId: minId, minPct: minPct };
}

function refreshNow(): void {
  const sheet = core.sheet(), plan = sheet && buildPlan(sheet), pct = sheet && plan ? nowPct(plan, sheet) : {};
  last = plan;
  const view = { sheet: sheet, plan: plan, pct: pct, ...(plan ? smallest(plan, pct) : { minId: null, minPct: null }), autoPhoto: autoPhoto,
    sheets: core.state().sheets.length, mode: mode, settings: settings, arrangedOn: arrangedOn,
    layer: byId('dws-v2-slots'), badges: byId('dws-v2-badges'), pageTotal: byId('dws-v2-pagetotal') };
  byId('dws-root')?.classList.toggle('dws-v2-laid', !!(plan && plan.laid));
  paper.render(view);
  every('.dws-v2-form [data-dws-form-key]').forEach(function (cell) { core.fitCell(cell); });   // 아래 띠의 글이 칸보다 길면 글씨만 줄인다
  left.render(view);
  right.render(view);
  chrome.render(view);
}

function hasImage(sheet: Sheet): boolean { return sheet.objects.some(function (o) { return o.type === 'image'; }); }

function hasPhoto(sheet: Sheet): boolean { return sheet.objects.some(function (o) { return o.type === 'image' && o.part?.label === '사진'; }); }

/** 실측 사진 한 장을 저절로 골라 넣는다. 시트마다 한 번이다. */
function maybeAutoPhoto(sheet: Sheet): void {
  if (!settings.photoFirst || hasPhoto(sheet) || sheet.form.v2_photo === 'done') { return; }
  const photos = core.photos().filter(core.photoVisible);
  if (!photos.length) { return; }
  sheet.form.v2_photo = 'done';
  void chrome.pickPhoto(photos).then(function (photo) {
    if (!photo || core.sheet() !== sheet) { return; }
    awaitingPhoto = true;
    return core.importPhoto(photo, null).then(function (ok) { if (!ok) { awaitingPhoto = false; } });
  });
}

function say(message: string): void { if (message) { core.toast(message); } }

/** 놓을 틀. 고른 틀에 들어가지 않으면 들어가는 틀을 쓴다. 이번에 콕 집어 고른 틀(`asked`)이면 바꾸지 않는다. */
function layoutFor({ out, pick }: Plan, asked: Template | '' | undefined): { key: Template; res: Scored } | null {
  const key = asked || pick || out.best, res = key ? out[key] : null;
  if (key && res) { return { key: key, res: res }; }
  const other = !asked && out.best ? out[out.best] : null;
  return out.best && other ? { key: out.best, res: other } : null;
}

/** 시트를 칸에 놓는다. 놓았는지를 준다. */
function arrange(reason: string, opts: ArrangeOptions): boolean {
  const sheet = core.sheet(), removed = gone.n;
  gone = { n: 0, ids: {} };
  if (!core.canSave() || !sheet) { return false; }
  const plan = buildPlan(sheet), at = layoutFor(plan, opts.template);
  if (!at) { say(chrome.arrangeText(reason, null, plan)); return false; }
  const change = diff(sheet, at.res, at.key);
  if (change.any && opts.undo) { core.recordUndo(); }
  apply(sheet, at.res, { template: at.key });
  if (change.any) {
    arrangedOn = sheet.id;
    core.markDirty();
    core.redraw();
  }
  if (reason !== 'moved') { core.select([]); }   // 마지막에 올린 그림이 골라진 채 남으면 작은 도구 막대가 칸을 가린다. 손으로 맞추던 그림은 그대로 둔다
  if (opts.photo) { maybeAutoPhoto(sheet); }
  say(chrome.arrangeText(reason, change, plan, removed, opts.freed));
  refresh();
  return true;
}

/** 지운 뒤에 배치해도 되는지. 그 사이 되돌려 그림이 돌아왔거나 남은 그림이 없으면 하지 않는다. */
function afterRemove(sh: Sheet): boolean {
  const ok = hasImage(sh) && !sh.objects.some(function (x) { return gone.ids[x.id]; });
  if (!ok) { gone = { n: 0, ids: {} }; }
  return ok;
}

/** 잠시 뒤 배치한다. 끄는 중이거나 글을 쓰는 중이면 끝날 때까지, 그림이 뜨기 전이면 9초까지 기다린다. */
function scheduleArrange(reason: string, tries = 0): void {
  if (mode !== 'auto') { return; }
  const sid = core.sheet()?.id ?? '';
  if (arrangeTimer) { window.clearTimeout(arrangeTimer); }
  arrangeTimer = window.setTimeout(function () {
    arrangeTimer = 0;
    if (core.editing() || core.dragging() || (tries < 20 && unloaded())) { scheduleArrange(reason, tries + 1); return; }
    const sh = core.sheet();
    if (!sh || sh.id !== sid || (reason === 'removed' && !afterRemove(sh))) { return; }   // 그 사이 다른 시트로 옮겼으면 건드리지 않는다
    arrange(reason, { photo: reason === 'added' });
  }, WAIT);
}

function setSetting(name: keyof V2Settings, on: boolean): void {
  if (!(name in settings)) { return; }
  settings[name] = !!on;
  write(SET_KEY, JSON.stringify(settings));
  if (mode === 'auto' && laidNow()) { arrange('setting', { undo: true }); } else { refresh(); }
}

/** 놓는 방식을 바꾼다. 앱바 단추로 '자동 배치' 를 누르면 이미 자동이어도 다시 놓고, 화면을 열 때는 칸으로 정리하지 않은 시트만 놓는다. */
function setMode(next: string, fromUser = false): void {
  mode = next === 'free' ? 'free' : 'auto';
  write(MODE_KEY, mode);
  const root = byId('dws-root'), sh = core.sheet(), laid = laidNow();
  if (root) { root.classList.toggle('dws-v2-auto', mode === 'auto'); root.classList.toggle('dws-v2-free', mode === 'free'); }
  if (mode === 'free') { core.setTool('select'); }
  if (mode === 'auto' && sh && (fromUser || !laid) && hasImage(sh)) {
    arrange(fromUser ? 'mode' : 'open', { undo: true, photo: !laid });
  }
  refresh();
}

function sheetWith(id: string | undefined): Sheet | null {
  return core.state().sheets.find(function (sh) { return sh.objects.some(function (o) { return o.id === id; }); }) ?? null;
}

function writeGuess(sh: Sheet, map: Record<string, Guess>): void {
  const text = formatGuess(map, sh.objects);
  if (text) { sh.form.v2_ai = text; } else { delete sh.form.v2_ai; }
}

/** AI 가 짐작한 칸을 양식에 적어 둔다. 이름표는 미분류인데 칸의 확신은 충분할 때만 적고, 그 밖에는 적어 둔 것을 지운다. */
function rememberGuess({ id, fam, famConf = -1 }: CoreEvent): void {
  const sh = id ? sheetWith(id) : null, o = sh && sh.objects.find(function (x) { return x.id === id; });
  if (!id || !sh || !o) { return; }
  const map = parseGuess(sh.form.v2_ai), code = new Map<string | undefined, Family>([['front', 'f'], ['iso', 'i'], ['detail', 'd']]).get(fam);
  const isUnsure = o.type === 'image' && o.part?.label === '미분류' && o.part.src === 'ai';
  if (isUnsure && code && famConf >= core.threshold()) { map[id] = { fam: code, conf: famConf }; }
  else if (!map[id]) { return; }
  else { delete map[id]; }
  writeGuess(sh, map);
}

/** 사람이 종류를 고른 그림의 칸 짐작을 지운다. `unpin` 이면 손으로 옮긴 고정도 풀어 다음 배치가 옮기게 한다. */
function freeLabeled(ids: string[], unpin: boolean): void {
  ids.forEach(function (id) {
    const sh = sheetWith(id), o = sh && sh.objects.find(function (x) { return x.id === id; });
    if (!sh || !o || o.type !== 'image') { return; }
    if (unpin && !o.locked && moved(o)) { release([o], [id]); }
    const map = parseGuess(sh.form.v2_ai);
    if (map[id]) { delete map[id]; writeGuess(sh, map); }
  });
}

/** 틀을 고른다. 빈 글자면 고른 틀만 풀고 추천 틀로 놓는다. */
function pickTemplate(t: Template | ''): void {
  const sh = core.sheet();
  if (!sh || (t !== 'band' && t !== 'column' && t !== '')) { return; }
  core.recordUndo();
  sh.form.v2_pick = t;
  arrange(t ? 'template' : 'unpick', { template: t });
}

function split(): void {
  const sheet = core.sheet(), groups = sheet && splitGroups(buildPlan(sheet));
  if (!groups) { core.toast('나눌 그림이 모자라요 — 큰 그림이나 상세가 두 개 이상이어야 해요'); return; }
  const [made] = core.split(groups, function (fresh) {
    const at = layoutFor({ ...buildPlan(fresh), pick: '' }, '');
    if (at) { apply(fresh, at.res, { template: at.key }); }
  });
  if (!made) { core.toast('시트는 10장까지예요 — 나눌 수 없어요'); return; }
  arrange('split', {});
  core.toast('그림 ' + groups[0].length + '장을 새 시트 "' + made.name + '"로 옮겨 칸에 놓았어요 · 되돌리기: 이 시트에서 Ctrl+Z');
}

/** 고정을 모두 풀고 다시 놓는다. 고른 틀과 고정한 글자도 푼다. */
function unpinAll(): void {
  const sh = core.sheet();
  if (!sh) { return; }
  core.recordUndo();
  release(sh.objects, sh.objects.filter(moved).map(function (o) { return o.id; }));
  sh.form.v2_pick = '';
  delete sh.form.v2_pin;
  arrange('unpin', {});
}

function laidNow(): boolean { return !!core.sheet()?.form.v2_layout; }

function unloaded(): boolean { return !!core.sheet()?.objects.some(function (x) { return x.type === 'image' && !core.image(x.id); }); }

/** 같이 올린 그림이 모두 놓였다. 다른 시트에 올린 것이면 그 시트를 열 때 배치한다. */
function onBatch(d?: CoreEvent): void {
  const ids = (d && d.ids) || [], sh = core.sheet(), on = ids.length ? sheetWith(ids[ids.length - 1]) : null;
  ids.forEach(function (id) { batched[id] = true; });
  if (mode !== 'auto') { refresh(); return; }
  if (on && sh && on !== sh) { waiting[on.id] = true; return; }
  arrange('batch', { photo: true });
}

function onSheet(): void {
  const sh = core.sheet();
  if (sh && waiting[sh.id] && mode === 'auto') { delete waiting[sh.id]; arrange('batch', { photo: true }); }
}

function onAdded(d?: CoreEvent): void {
  if (awaitingPhoto && d && d.id) { autoPhoto[d.id] = true; awaitingPhoto = false; }
  if (d && !d.batch) { scheduleArrange('added'); }
}

function onRemoved(d?: CoreEvent): void {
  if (!d || !d.images || mode !== 'auto' || !laidNow()) { return; }
  gone.n += d.images;
  (d.ids || []).forEach(function (id) { gone.ids[id] = true; });
  scheduleArrange('removed');
}

/** 손으로 옮겨 고정된 그림을 나머지가 비켜 가게 한다. 그 그림과 겹친 다른 고정 그림은 고정을 푼다. 살짝 밀린 것은 고정이 아니다. */
function onMoved(d?: CoreEvent): void {
  const objs = core.sheet()?.objects ?? [], ids = (d && d.ids) || [];
  if (mode !== 'auto' || !settings.lockMoved || !laidNow()) { return; }
  if (!objs.some(function (o) { return ids.indexOf(o.id) >= 0 && o.type === 'image' && isFixed(o, settings); })) { return; }
  release(objs, clashes(objs, settings, ids));
  scheduleArrange('moved');
}

function onLabels(d?: CoreEvent): void {
  if (!d) { return; }
  const byUser = d.by === 'user';
  if (d.by === 'ai') { rememberGuess(d); }
  if (byUser) { freeLabeled(d.ids || (d.id ? [d.id] : []), mode === 'auto'); }
  const here = !d.id || sheetWith(d.id) === core.sheet(), isLate = !!d.id && !!batched[d.id];   // 묶음 배치 뒤에 온 AI 이름표도 보고 있는 시트의 것이면 다시 놓는다
  if (byUser || (here && (!d.batch || isLate))) { scheduleArrange('labels'); }
}

function wire(): void {
  ['render', 'sheet', 'loaded', 'change'].forEach(function (name) { core.on(name, refresh); });
  core.on('batch', onBatch);
  core.on('sheet', onSheet);
  core.on('added', onAdded);
  core.on('removed', onRemoved);
  ['trimmed', 'orderbox'].forEach(function (name) { core.on(name, function () { if (laidNow()) { scheduleArrange(name); } }); });
  core.on('moved', onMoved);
  core.on('labels', onLabels);
  core.on('arrange', function (d) { const late = !!(d && d.fromUpload); arrange(late ? 'late' : 'button', { undo: !late, photo: true }); });
}

/** 새 화면을 시작한다. `core/core.ts` 의 창구를 받고, 예전 화면이면 아무 일도 하지 않는다. */
export function init(given: V2Core): void {
  if (given.ui !== 'v2') { return; }
  core = given;
  loadSettings();
  const api: V2Api = {
    core: core, refresh: refresh, arrange: arrange, plan: function () { return last; },
    settings: function () { return settings; }, setSetting: setSetting, mode: function () { return mode; }, setMode: setMode,
    relabel: function (id: string, label: PartLabel) { core.setPartLabel(id, label); }, selectIds: function (ids) { core.select(ids); },
    split: split, pickTemplate: pickTemplate, unpinAll: unpinAll
  };
  chrome.init(api);
  left.init(api);
  right.init(api);
  text.init(api);
  wire();
  setMode(mode);
}
