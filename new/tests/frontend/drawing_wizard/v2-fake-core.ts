/** 새 화면이 받는 마법사 본체를 흉내 낸다. 시트를 고치는 일은 하지 않고, 부른 것을 차례대로 적는다. */
import type { MeasurePhoto, PartLabel, Product, Sheet, SheetObject } from '../../../frontend/drawing_wizard/core/types';
import type { V2Core } from '../../../frontend/drawing_wizard/v2/core-types';
import type { CoreEvent, PlanContext } from '../../../frontend/drawing_wizard/v2/types';

/** 시험이 바꾸는 값. */
export interface Now {
  ui: 'v1' | 'v2';
  sheet: Sheet | null;
  sheets: Sheet[];
  canSave: boolean;
  editing: boolean;
  dragging: boolean;
  zoom: number;
  products: Product[];
  photos: MeasurePhoto[];
  /** 아직 뜨지 않은 그림. */
  unloaded: string[];
  /** 자재표의 빈칸을 넣고 받는 id. */
  presets: string[];
  imported: boolean;
  /** 나눈 시트를 더 만들 수 없다. */
  isFull: boolean;
  context: Pick<PlanContext, 'items' | 'baseline' | 'productText'>;
}

export function fakeCore(first: Sheet | null) {
  /** 되돌리기를 남길 때마다의 시트. 고치기 전에 남겨야 되돌아간다. */
  const undos: string[] = [];
  const log: unknown[] = [], listeners: Record<string, ((event?: CoreEvent) => void)[]> = {};
  const note = (name: string) => (...args: unknown[]): void => { log.push([name, ...args]); };
  const now: Now = {
    ui: 'v2', sheet: first, sheets: first ? [first] : [], canSave: true, editing: false, dragging: false, zoom: 1, products: [], photos: [], unloaded: [],
    presets: [], imported: true, isFull: false,
    context: { items: (imgs) => imgs.map((o, order) => ({ id: o.id, nw: o.natural_w, nh: o.natural_h, tx: 20, order })), baseline: () => ({}), productText: '' },
  };
  const tell = (name: string, event?: CoreEvent): void => { (listeners[name] ?? []).forEach((listener) => { listener(event); }); };
  let made = 0;
  const core: V2Core = {
    get ui() { return now.ui; },
    state: () => ({ sheets: now.sheets }), sheet: () => now.sheet, products: () => now.products, photos: () => now.photos,
    photoVisible: (photo) => photo.item_index !== 9, customer: () => 'CLAUDE-TEST-손님', productText: () => now.context.productText,
    canSave: () => now.canSave, editing: () => now.editing, dragging: () => now.dragging, viewUrl: (key) => `/view/${key}`,
    recordUndo: () => { log.push(['되돌리기 남김']); undos.push(JSON.stringify(now.sheet)); }, markDirty: note('고침'), redraw: note('다시 그림'), undo: note('되돌림'), select: note('골라 둠'), setTool: note('도구'),
    on: (name, listener) => { (listeners[name] ??= []).push(listener); },
    setPartLabel: (id: string, label: PartLabel) => { log.push(['종류', id, label]); },
    fitCell: (cell) => { log.push(['글씨 맞춤', cell.getAttribute('data-dws-form-key')]); },
    addFiles: (files) => { log.push(['파일', files.length]); }, pickFiles: note('파일 고르기'),
    importPhoto: (photo, at) => { log.push(['사진 올림', photo.key, at]); return Promise.resolve(now.imported); },
    image: (id) => (now.unloaded.includes(id) ? null : {}), hatch: (o) => (o.w % 7 ? (o.w % 10) / 10 : null), threshold: () => 0.6,
    items: (imgs) => now.context.items(imgs), baseline: (imgs) => { log.push(['기준', imgs.length]); return now.context.baseline(imgs); },
    split: (groups, place) => {
      const from = now.sheet;
      log.push(['나눔', groups]);
      if (!from || now.isFull) return [];
      return groups.map((ids) => {
        const sheet: Sheet = { ...from, id: `n${made += 1}`, name: `나눈 ${made}`, form: { ...from.form }, objects: from.objects.filter(({ id }) => ids.includes(id)) };
        from.objects = from.objects.filter(({ id }) => !ids.includes(id));
        place(sheet);
        now.sheets.push(sheet);
        return sheet;
      });
    },
    addPresets: () => { log.push(['빈칸 넣음']); return now.presets; },
    rid: (prefix) => `${prefix}${made += 1}`, normalize: (o) => ({ ...o }) as unknown as SheetObject, toast: note('알림'),
    zoom: () => now.zoom, setZoom: note('확대'), fitZoom: note('폭 맞춤'),
  };
  return { core, log, now, tell, undos };
}
