/** 그림 자르기: 틀 움직이기 · 자른 그림의 크기 · 올리고 바꿔 끼우기 · 글쇠. */
import { expect, test, vi } from 'vitest';
import type { CropCore } from '../../../frontend/drawing_wizard/image/crop';
import { exact } from './mixed-values';
import { html, place, press, sameFrame, type Parts, type Scene } from './frame-kit';
import { answered } from './old-wizard';

const PICTURE = { id: 'p1', type: 'image', key: 'pics/a.png', x: 100, y: 50, w: 200, h: 100, rotation: 15 };
type Answer = Awaited<ReturnType<CropCore['upload']>>;

interface Desk { object: Record<string, unknown> | null; picked: string; image: { width: number; height: number } | null; upload(): Promise<unknown>; layer: Konva.Layer | null; isApplied: boolean; zoom: number }
let desk: Desk;

function crop(change: (desk: Desk, scene: Scene) => void = () => undefined): Parts {
  return {
    old: ['image-crop'],
    start: async (core) => { (await import('../../../frontend/drawing_wizard/image/crop')).initCrop(core as unknown as CropCore); },
    prepare: (scene) => {
      const container = document.body.appendChild(document.createElement('div'));
      place(container, 30, 60, 1478, 1040);
      const stage = new Konva.Stage({ container, width: 1478, height: 1040 }), layer = new Konva.Layer();
      stage.add(layer);
      layer.on('click', () => { scene.note('그림판까지'); });
      desk = { object: { ...PICTURE }, picked: 'p1', image: { width: 400, height: 300 }, layer, isApplied: true, zoom: 1, upload: () => Promise.resolve({ status: 200, data: { success: true, data: { key: 'pics/new.png' } } } satisfies Answer) };
      change(desk, scene);
      const canvas = desk.image && Object.assign(document.createElement('canvas'), desk.image);
      const { note } = scene, now = desk;
      Object.assign(scene.core, {
        selectedId: () => now.picked, find: (id: string) => (now.object?.id === id ? now.object : null), image: () => (now.image ? canvas : null), layer: () => now.layer, zoom: () => now.zoom,
        select: (ids: string[]) => { note('고름', ids); }, upload: (file: File, options: object) => { note('올림', file.name, file.type, file.size, options); return now.upload(); },
        applyCrop: (id: string, image: object, cut: object) => { note('끼움', id, image, cut); return now.isApplied; },
      });
      const bar = document.getElementById('dws-crop-bar')!;
      Object.defineProperty(bar, 'offsetWidth', { value: 260 }); Object.defineProperty(bar, 'offsetHeight', { value: 36 });
    },
  };
}

const group = (): Konva.Group | undefined => desk.layer?.findOne<Konva.Group>('.dws-crop');
const box = (): Konva.Rect => group()!.find<Konva.Rect>('Rect').find((one) => one.draggable())!;
const look = (): unknown[] => [group() ? JSON.stringify(group()) : '틀 없음', html('#dws-crop-bar')];
const fire = (node: Konva.Node, name: string): void => { (node as unknown as { fire(name: string, event: object, bubble: boolean): void }).fire(name, {}, true); };

function tap(key: string, more: KeyboardEventInit = {}, el: Element = document.body): unknown {
  const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...more });
  el.dispatchEvent(event);
  return [key, event.defaultPrevented];
}

/** 틀을 그 자리와 크기로 바꾼다. 손잡이로 늘리면 배율로 들어온다. */
function stretch(x: number, y: number, scaleX: number, scaleY: number): void {
  box().setAttrs({ x, y, scaleX, scaleY });
  fire(box(), 'transform');
}

test.each<[string, (desk: Desk, scene: Scene) => void]>([
  ['고른 것 없음', (d) => { d.picked = ''; }], ['사라짐', (d) => { d.object = null; }], ['글', (d) => { d.object!.type = 'text'; }], ['올리지 않은 그림', (d) => { d.object!.key = ''; }],
  ['잠김', (d) => { d.object!.locked = true; }], ['불러오는 중', (d) => { d.image = null; }], ['그림판 없음', (d) => { d.layer = null; }], ['볼 수만 있음', (_d, { desk: state }) => { state.canSave = false; }],
])('자를 수 없는 때: %s', async (_name, change) => {
  await sameFrame(crop(change), () => { const at = desk.layer; press('#dws-mt-crop'); desk.layer = at; return look(); });
});

test('틀은 그림 밖으로 나가지 않고, 막대는 틀을 따라다닌다', async () => {
  const seen = await sameFrame(crop(), () => {
    press('#dws-mt-crop');
    const steps = [look()];
    for (const [x, y, sx, sy] of [[10, 20, 0.5, 0.5], [-50, -50, 3, 3], [150, 80, -0.5, -0.4], [195, 98, 0.001, 0.001], [40, 10, 0.4, 0.6]] as const) { stretch(x, y, sx, sy); steps.push(look()); }
    for (const [x, y] of [[-20, -20], [900, 900], [30, 5]] as const) { box().position({ x, y }); fire(box(), 'dragmove'); steps.push(look()); }
    desk.zoom = 0.5; window.dispatchEvent(new Event('resize')); steps.push(look());
    desk.zoom = 3; window.dispatchEvent(new Event('scroll')); steps.push(look());
    place(document.querySelector('.konvajs-content')!.parentElement!, 30, -140, 1478, 1040); window.dispatchEvent(new Event('scroll')); steps.push(look());   // 틀 위에 자리가 없다
    fire(group()!, 'click'); fire(box(), 'click');
    press('#dws-mt-crop'); press('#dws-crop-cancel'); press('#dws-crop-cancel');
    window.dispatchEvent(new Event('resize'));
    return [...steps, look()];
  });
  expect(seen.join()).not.toContain('그림판까지');
});

test.each([['pics/a.png', 1], ['pics/B.JPEG', 1], ['pics/a.jpg', 0], [`pics/a.webp`, 1]])('자른 그림을 올려 바꿔 끼운다: %s', async (key, isApplied) => {
  const seen = await sameFrame(crop((d) => { Object.assign(d.object!, { key }); d.isApplied = !!isApplied; }), async ({ page }) => {
    press('#dws-mt-crop'); stretch(20.3, 10.7, 0.5, 0.25);
    page.brush.drawn.length = 0;
    press('#dws-crop-apply');
    const waiting = [look(), page.brush.drawn.filter((line) => line.startsWith('drawImage')), tap('Enter')];
    press('#dws-crop-apply'); press('#dws-mt-crop');
    await answered();
    return [waiting, look()];
  });
  expect(seen.some((line) => line.includes('"끼움","p1",{"key":"pics/new.png","width":200,"height":75}'))).toBe(true);
  expect(seen.filter((line) => line.includes('"올림"'))).toHaveLength(1);
});

test('처음 크기가 없는 그림과 두 번 눌러 자르기', async () => {
  await sameFrame(crop((d) => { Object.assign(d.object!, { w: 0, h: '', x: null, rotation: undefined }); }), async () => { press('#dws-mt-crop'); const first = look(); stretch(0, 0, 0.5, 0.5); fire(box(), 'dblclick'); await answered(); return [first, look()]; });
  await sameFrame(crop(), async () => { press('#dws-mt-crop'); stretch(0, 0, 0.99, 1); fire(group()!.find<Konva.Rect>('Rect')[0]!, 'dblclick'); await answered(); return look(); });
  await sameFrame(crop(), async () => { press('#dws-mt-crop'); stretch(0.4, 0.4, 0.998, 0.996); press('#dws-crop-apply'); await answered(); return look(); });
});

test.each<[string, () => Promise<unknown>]>([
  ['거절', () => Promise.resolve({ status: 400, data: { success: false, message: '너무 커요' } })], ['까닭 없음', () => Promise.resolve({ status: 200, data: { success: false } })], ['답 없음', () => Promise.resolve({ status: 500, data: null })],
  ['key 없음', () => Promise.resolve({ status: 200, data: { success: true, data: {} } })], ['끊김', () => Promise.reject(new Error('끊김'))],
])('올리지 못하면 틀을 남기고 알린다: %s', async (_name, upload) => {
  await sameFrame(crop((d) => { d.upload = upload; }), async () => {
    press('#dws-mt-crop'); stretch(20, 10, 0.5, 0.5); press('#dws-crop-apply'); await answered();
    const left = look();
    press('#dws-crop-cancel');
    return [left, look()];
  });
});

test('그림이 사라지거나 만들지 못하면', async () => {
  await sameFrame(crop(), async () => { press('#dws-mt-crop'); stretch(20, 10, 0.5, 0.5); desk.image = null; press('#dws-crop-apply'); await answered(); return look(); });
  await sameFrame(crop(), async () => {
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => { done(null); });
    press('#dws-mt-crop'); stretch(20, 10, 0.5, 0.5); press('#dws-crop-apply'); await answered();
    return look();
  });
});

test('다른 시트로 가거나 그림이 지워지면 틀을 걷는다', async () => {
  await sameFrame(crop(), ({ emit }) => {
    emit('sheet'); emit('render'); press('#dws-mt-crop'); emit('render');
    const kept = look();
    desk.object = null; emit('render');
    const gone = look();
    desk.object = { ...PICTURE }; press('#dws-mt-crop'); emit('sheet');
    return [kept, gone, look()];
  });
});

test('자르는 동안에는 다른 단축키를 막는다', async () => {
  const seen = await sameFrame(crop(), async ({ note }) => {
    document.addEventListener('keydown', (event) => { note('마법사까지', event.key); });
    const field = document.body.appendChild(document.createElement('input')), free = document.body.appendChild(document.createElement('div'));
    Object.defineProperty(free, 'isContentEditable', { value: true });
    const steps: unknown[] = [tap('Enter'), tap('Delete')];
    press('#dws-mt-crop'); stretch(20, 10, 0.5, 0.5);
    steps.push(tap('a'), tap('Delete'), tap('Backspace'), tap('s', { ctrlKey: true }), tap('z', { metaKey: true }), tap('Enter', {}, field), tap('Backspace', {}, field), tap('Delete', {}, free), look());
    steps.push(tap('Escape', {}, field), look());
    press('#dws-mt-crop'); stretch(20, 10, 0.5, 0.5);
    steps.push(tap('Enter')); await answered();
    return [...steps, look()];
  });
  expect(seen).toContain(exact(['마법사까지', 'Backspace']));
});

test('자르기 단추가 없는 화면', async () => {
  await sameFrame(crop(() => { document.getElementById('dws-mt-crop')!.remove(); }), ({ emit }) => { emit('sheet'); return look(); });
  await sameFrame(crop(() => { document.getElementById('dws-crop-apply')!.remove(); document.getElementById('dws-crop-cancel')!.remove(); }), async () => { press('#dws-mt-crop'); stretch(20, 10, 0.5, 0.5); tap('Enter'); await answered(); return look(); });
});
