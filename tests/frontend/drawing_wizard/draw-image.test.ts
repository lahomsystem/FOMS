/** 그림을 올려 놓고, 끌어다 놓고, 자르는 일이 옛것과 같은지 본다. */
import { readFileSync } from 'node:fs';
import { expect, test, vi } from 'vitest';
import { cut, json, page as webPage, type Reply } from '../support/server';
import { drawing, sameInBoth, type Hands } from './both-wizards';
import { watch } from './draw-kit';
import { answered, API } from './old-wizard';

const PHOTO = 'application/x-dws-photo';
const PART = { label: '정면·도어', src: 'ai', ai: '정면·도어', conf: 0.72 };
const PICTURE = { id: 'g', type: 'image', key: 'a/b.png', x: 500, y: 300, w: 100, h: 80, natural_w: 200, natural_h: 160 };
const v2 = (objects: object[], can = true): Parameters<typeof sameInBoth>[0] => ({ ui: 'v2', loaded: { ...drawing(objects).loaded, can_save: can } });

/** 아직 window 에서 찾는 조각은 옛것과 새것에 똑같이 비워 둔다. 종류 가리기는 이 시험이 볼 일이 아니다. */
function withoutParts(): void {
  ['FomsPartAI', 'FomsPartMemory', 'FomsPartBadges', 'FomsPartPair', 'FomsPartTextSize', 'FomsPartArrange'].forEach((name) => { Reflect.deleteProperty(window, name); });
}

const append = FormData.prototype.append as (...given: unknown[]) => void;

/** 올린 파일을 글로 적어 두고 차례대로 답한다. 마지막 답은 되풀이한다. */
function answerUploads(hands: Hands, ...replies: Reply[]): string[] {
  const sent: string[] = [];
  vi.spyOn(FormData.prototype, 'append').mockImplementation(function (this: FormData, ...given: unknown[]) {
    sent.push(given.map((one) => (one instanceof File ? `${one.name}|${one.type}|${one.size}` : String(one))).join(','));
    append.apply(this, given);
  });
  let turn = 0;
  hands.page.server.on(`POST ${API}/asset`, (one) => replies[Math.min(turn++, replies.length - 1)]!(one));
  return sent;
}
let made = 0;
const uploaded = (more: object = {}): Reply => () => { made += 1; return json({ success: true, data: { key: `새-${made}.png`, ...more } }); };
const file = (name: string, type = 'image/png', size = 0): File => {
  const one = new File(['점'], name, { type });
  if (size) Object.defineProperty(one, 'size', { value: size });
  return one;
};
const toasts = (): Element[] => [...document.querySelectorAll('.dws-toast')];

test('그림의 크기와 놓을 데가 무엇이든 옛것과 같은 자리에 놓인다', async () => {
  const sizes = [[400, 300], [3000, 900], [900, 3000], [2, 4000], [0, 0], [4000, 1]] as const;
  const places = [undefined, null, { x: 10, y: 10 }, { x: 1470, y: 1035 }, { x: 700.5, y: 500.5 }, { x: NaN, y: 3 }];
  await sameInBoth(v2([]), (hands) => {
    withoutParts();
    return watch(hands, sizes.flatMap(([width, height]) => places.flatMap((pos) => [[], [0, 480], [3], [-2, 480], [60]].map((rest) => async () => {
      hands.page.brush.sizeOf = () => ({ width, height });
      hands.state.sheets[0]!.objects.length = 0;
      hands.call('placeImageFromKey', '사진 1.png', pos, ...rest);
      await answered();
      return hands.state.sheets[0]!.objects;
    }))));
  });
});

test('놓지 못할 때도 옛것과 같은 알림만 남는다', async () => {
  const seen = await sameInBoth(v2([]), (hands) => {
    withoutParts();
    const place = async (key: string, during: () => void = () => undefined): Promise<void> => { hands.call('placeImageFromKey', key); during(); await answered(); };
    return watch(hands, [
      () => place(''), async () => { hands.page.brush.broken = () => true; await place('깨짐'); hands.page.brush.broken = () => false; },
      () => place('k', () => { hands.state.sheets.length = 0; }), () => place('k'),
    ]);
  });
  expect(seen[1]).toContain('이미지를 불러오지 못했습니다.');
  await sameInBoth(v2([], false), (hands) => watch(hands, [async () => { hands.call('placeImageFromKey', 'k'); await answered(); }]));
});

test('여러 장을 올리면 옛것과 같은 차례 · 되돌리기 한 번 · 끝난 알림이 남는다', async () => {
  const lists = [[], ['a.png'], ['a.png', '글.txt', 'b.png'], ['글.txt'], ['', 'c.png', 'd.png', 'e.png']];
  await sameInBoth(v2([PICTURE]), async (hands) => {
    withoutParts();
    made = 0;
    const sent = answerUploads(hands, uploaded(), uploaded(), () => json({ success: false, message: '너무 큼' }, 413), uploaded());
    return watch(hands, lists.flatMap((names) => [undefined, { x: 300, y: 300 }].map((base) => async () => {
      const count = hands.call('addImagesFromFiles', names.map((name) => file(name, name.endsWith('txt') ? 'text/plain' : 'image/png')), base);
      await answered(); await answered();
      return [count, sent.splice(0), Object.values(hands.get<object>('partUploadSeq'))];
    })).concat(async () => [hands.call('addImagesFromFiles', null), hands.call('addImagesFromFiles', [null, file('종류 없음', '')])]));
  });
});

test('올리지 못하면 옛것처럼 까닭을 알리고, 다시 시도하면 이어서 놓는다', async () => {
  const refusals: Reply[] = [() => json({ success: false, message: '거절' }, 400), () => json({ success: true, data: null }), () => json({ success: true, data: { key: 'k' } }, 500), () => webPage(502), () => cut];
  const seen = await sameInBoth(v2([]), (hands) => {
    withoutParts();
    made = 0;
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const steps = refusals.map((reply) => async () => {
      const sent = answerUploads(hands, reply, uploaded());
      hands.call('addImagesFromFiles', [file('a.png')], { x: 200, y: 200 });
      await answered();
      const said = toasts().map((one) => one.textContent);
      document.querySelector<HTMLElement>('.dws-toast-retry')?.click();
      await answered(); await answered();
      vi.advanceTimersByTime(60000);
      return [said, sent, hands.state.sheets[0]!.objects.length];
    });
    return watch(hands, [
      ...steps, ...[10 * 1024 * 1024, 10 * 1024 * 1024 + 1].map((size) => async () => { hands.call('addImagesFromFiles', [file(size % 2 ? '' : '큰.png', 'image/png', size)]); await answered(); }),
      async () => { hands.state.sheets.length = 0; hands.call('addImagesFromFiles', [file('a.png'), file('b.png')]); await answered(); },
    ]);
  });
  expect(seen[0]).toContain('이미지 업로드 실패 — 거절');
});

test('여러 장 가운데 하나를 놓지 못해도 옛것처럼 묶음을 끝내고, 다시 시도한 것은 제 차례 자리에 따로 놓는다', async () => {
  const seconds: Reply[] = [() => json({ success: false, message: '거절' }, 400), () => json({ success: true, data: { key: '' } }), () => json({ success: true, data: { key: '깨짐' } })];
  const seen = await sameInBoth(v2([]), (hands) => {
    withoutParts();
    made = 0;
    hands.page.brush.broken = (src: string) => decodeURIComponent(src).includes('깨짐');
    return watch(hands, seconds.map((second) => async () => {
      hands.state.sheets[0]!.objects.length = 0;
      answerUploads(hands, uploaded(), second, uploaded());
      hands.call('addImagesFromFiles', [file('a.png'), file('b.png')], { x: 300, y: 300 });
      await answered(); await answered();
      const before = [toasts().map((one) => one.textContent), structuredClone(hands.state.sheets[0]!.objects)];
      document.querySelector<HTMLElement>('.dws-toast-retry')?.click();
      await answered(); await answered();
      vi.advanceTimersByTime(60000);
      return [before, hands.state.sheets[0]!.objects];
    }));
  });
  expect(seen[2]).toContain('이미지를 불러오지 못했습니다.');
});

test('그림이 있는 시트에 여러 장을 올리면 옛것처럼 자동 배치를 권하기만 하고, 여백을 자르지 말라는 표시도 보낸다', async () => {
  await sameInBoth(drawing([PICTURE]), (hands) => {
    withoutParts();
    made = 0;
    vi.setSystemTime(new Date('2026-03-11T03:00:00Z'));
    const sent = answerUploads(hands, uploaded());
    return watch(hands, [
      async () => { hands.call('addImagesFromFiles', [file('a.png'), file('b.png')]); await answered(); await answered(); },
      ...[undefined, {}, { noTrim: true }].map((opts) => async () => [await hands.call('uploadAsset', file(''), opts), sent.splice(0)]),
    ]);
  });
});

/** 끌고 온 것. `broken` 이면 무엇인지 꺼내지 못한다. */
function drag(type: string, types: string[] | null, more: { key?: string; files?: File[]; broken?: boolean; x?: number } = {}): MouseEvent {
  const evt = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: more.x ?? 210, clientY: 120 });
  const getData = (): string => { if (more.broken) throw new Error('막힘'); return more.key ?? ''; };
  Object.defineProperty(evt, 'dataTransfer', { value: types && { types, files: more.files ?? [], dropEffect: 'none', getData } });
  return evt;
}

test('끌어다 놓는 동안의 모습과 놓은 뒤의 일이 옛것과 같다', async () => {
  const photos = [{ key: '사진', filename: '사진.jpg', item_index: null, thumb_url: '/t' }];
  const kinds = [['Files'], [PHOTO], ['Files', PHOTO], ['text/plain'], [], null];
  await sameInBoth({ ui: 'v2', loaded: { ...drawing([]).loaded, measure_photos: photos } }, async (hands) => {
    withoutParts();
    made = 0;
    answerUploads(hands, uploaded());
    hands.page.server.on(`POST ${API}/import-attachment`, () => json({ success: true, data: { key: '옮긴 사진.jpg' } }));
    const anno = document.getElementById('dws-anno')!, zone = document.getElementById('dws-canvas')!;
    // 옛것은 화면을 열 때 이미 이어 두었다. 새것은 여는 조각이 아직 없어 여기서 잇는다.
    zone.dispatchEvent(drag('dragenter', ['Files']));
    if (zone.className.includes('dws-dropzone-active')) zone.dispatchEvent(drag('dragleave', ['Files']));
    else hands.call('bindCanvasDnd');
    const put = async (evt: MouseEvent): Promise<unknown> => {
      zone.dispatchEvent(evt);
      await answered(); await answered();
      return [evt.defaultPrevented, (evt as DragEvent).dataTransfer?.dropEffect, zone.className, hands.state.sheets[0]!.objects, hands.page.server.requests.filter((one) => one.path.startsWith(API)).slice(-1).map((one) => [one.path, one.body])];
    };
    const at = (left: number, width: number) => (): DOMRect => ({ left, top: 20, width, height: width }) as DOMRect;
    anno.getBoundingClientRect = at(10, 1000);
    return watch(hands, [
      ...kinds.flatMap((types) => [
        ...['dragenter', 'dragenter', 'dragover', 'dragleave', 'dragleave', 'dragleave', 'dragenter'].map((type) => () => put(drag(type, types))),
        () => put(drag('drop', types, { key: '사진', files: [file('끌어온.png')] })), () => put(drag('dragleave', types)),
      ]),
      ...['dragenter', 'drop', 'dragenter', 'dragleave'].map((type) => () => put(drag(type, ['Files']))),   // 놓은 뒤에는 나갔다는 알림이 오지 않는다
      () => put(drag('drop', [PHOTO], { key: '없는 사진' })), () => put(drag('drop', [PHOTO], { key: '사진', broken: true })),
      () => put(drag('drop', ['Files'], { files: [file('밖.png')], x: 9000 })),
      () => { anno.getBoundingClientRect = at(10, 0); return put(drag('drop', ['Files'], { files: [file('가운데.png')] })); },
    ]);
  });
});

const BOXES = [{ x: 10, y: 20, w: 40.4, h: 30.6 }, { x: 0, y: 0, w: 0, h: 9000 }, null];
const FRESH = [{ key: '새.png', width: 80, height: 60 }, { key: '새.png' }, { key: '' }, null];

test.each([true, false])('자른 그림을 옛것과 같은 자리에 놓는다(고칠 수 있음: %s)', async (can) => {
  const pictures = [
    PICTURE, { ...PICTURE, rotation: 30, flipX: true, flipY: true }, { ...PICTURE, rotation: 90, part: { ...PART, arr: [500, 300, 100, 80] } }, { ...PICTURE, part: { ...PART, arr: [499, 301, 100, 80] } },
    { ...PICTURE, part: { ...PART, arr: [498, 300, 100, 80] } }, { ...PICTURE, locked: true }, { id: 'g', type: 'rect', x: 1, y: 300, w: 10, h: 10 },
  ];
  const seen = await sameInBoth(v2([], can), (hands) => {
    withoutParts();
    (new Function(readFileSync('static/js/drawing/v2-slots.js', 'utf8')) as () => void)();   // 화면은 늘 싣지만 runOld 는 wizard.js 까지만 싣는다
    return watch(hands, pictures.flatMap((picture) => FRESH.flatMap((data) => BOXES.map((box) => () => {
      hands.state.sheets[0]!.objects = [{ rotation: 0, ...structuredClone(picture) }] as never;
      hands.call('rebuildAnno');
      return [hands.call('applyImageCrop', 'g', data, box), hands.state.sheets[0]!.objects];
    }))).concat(() => [hands.call('applyImageCrop', '없음', FRESH[0], BOXES[0]), []]));
  });
  expect(seen[0]).toContain(can ? '[true,' : '[false,');
});

test('여백을 자르는 동안과 자른 뒤가 옛것과 같다', async () => {
  const asset = { key: '새.png', width: 50, height: 100, trimmed: true };
  const replies: [Reply, Reply?][] = [
    [uploaded(asset)], [uploaded({ ...asset, width: 0, height: 0 })], [uploaded({ trimmed: false })], [() => json({ success: false, message: '거절' }, 400)], [() => json({ success: false }, 500)],
    [() => json({ success: true, data: null })], [() => cut], [uploaded(asset), () => json({}, 404)],
    [uploaded(asset), () => () => new Response(new Blob(['그림']))], [() => json({ success: true, data: asset }, 201)],
  ];
  await sameInBoth(v2([]), (hands) => {
    withoutParts();
    made = 0;
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const trimBtn = document.getElementById('dws-mt-trim') as HTMLButtonElement;
    const trim = async ([reply, source]: [Reply, Reply?], picture: object, during: () => void = () => undefined): Promise<unknown> => {
      const sent = answerUploads(hands, reply);
      hands.page.server.on(`GET ${API}/asset-raw`, source ?? (() => () => new Response(new Blob(['그림'], { type: 'image/webp' }))));
      hands.state.sheets[0]!.objects = [{ rotation: 0, ...structuredClone(picture) }] as never;
      hands.call('rebuildAnno'); hands.call('selectById', 'g');
      hands.call('trimSelectedImage');
      const busy = trimBtn.disabled;
      during();
      await answered(); await answered();
      return [busy, trimBtn.disabled, sent, hands.state.sheets[0]?.objects, hands.page.server.requests.slice(-2).map((one) => [one.method, one.path, one.query]), warned.mock.calls.map((one) => String(one[1]))];
    };
    const laid = { ...PICTURE, part: { ...PART, arr: [500, 300, 100, 80] } };
    return watch(hands, [
      ...replies.map((reply) => () => trim(reply, PICTURE)), () => trim(replies[0]!, laid), () => trim(replies[0]!, { ...laid, x: 510 }), () => trim(replies[0]!, { ...PICTURE, key: 'a/' }), () => trim(replies[0]!, { ...PICTURE, key: '' }),
      () => trim(replies[1]!, { ...PICTURE, natural_w: 0, natural_h: 0 }),
      () => trim(replies[0]!, { id: 'g', type: 'rect', x: 1, y: 300, w: 10, h: 10 }), () => trim(replies[0]!, PICTURE, () => { hands.call('removeObject', 'g'); }),
    ]);
  });
  await sameInBoth(v2([PICTURE], false), (hands) => watch(hands, [() => { hands.call('selectById', 'g'); hands.call('trimSelectedImage'); return hands.page.server.requests.filter((one) => one.path.endsWith('asset-raw')); }]));
});
