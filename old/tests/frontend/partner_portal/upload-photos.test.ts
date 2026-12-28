import { beforeAll, beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import zoneTemplate from '../../../templates/partner_portal/partials/photo_zone.html?raw';
import { bindPhotos, commonJobs, filesOf } from '../../../frontend/partner_portal/upload/photos';
import { need, press, textOf, textsOf } from '../support/screen';

const MB = 1024 * 1024;
const PHOTOS = 'image/*,video/*,.heic,.heif';
const COMMON = '[data-pp-photo-zone="common"]';
const DRAFT = '[data-pp-photo-zone="draft"]';
const FIRST = '.pp-item:nth-child(1) [data-pp-photo-zone]';
const SECOND = '.pp-item:nth-child(2) [data-pp-photo-zone]';
const NOTE = '[data-pp-photo-note]';

/** 사진 칸 조각을 서버가 그린 것처럼 만든다. */
function zoneHtml(kind: string, accept: string, camera = true): string {
  const macro = zoneTemplate.slice(zoneTemplate.indexOf('%}') + 2, zoneTemplate.indexOf('{% endmacro'));
  return macro.replace(/\{% if camera %\}([\s\S]*?)\{% endif %\}/, camera ? '$1' : '')
    .replace(/\{\{ zone \}\}/g, kind).replace(/\{\{ accept \}\}/g, accept).replace(/\{\{ (title|empty) \}\}/g, '사진');
}

const card = (name: string) => `<div class="pp-item"><input data-k="product_name" value="${name}">
  <button type="button" data-pp-remove-item></button>${zoneHtml('item', PHOTOS)}</div>`;

/** 넓은 화면인지에 따라 붙여넣은 사진이 가는 칸이 다르다. */
function open({ items = ['싱크대', ''], common = true, wide = false } = {}): HTMLElement {
  const page = document.createElement('main');
  page.innerHTML = `<div data-pp-items>${items.map(card).join('')}</div>
    ${common ? zoneHtml('common', PHOTOS) : ''}${zoneHtml('draft', 'image/*,.pdf,.dwg,.dxf,.zip', false)}<p>빈 곳</p>`;
  document.body.append(page);
  media.matches = wide;
  onTestFinished(() => { page.remove(); });
  return page;
}

function fileOf(name: string, type = 'image/jpeg', size?: number): File {
  const file = new File([name], name, { type });
  if (size !== undefined) Object.defineProperty(file, 'size', { value: size });
  return file;
}

/** 파일 고르는 창에서 고른 것. */
function pick(root: HTMLElement, zone: string, files: File[], input = '[data-pp-photo-input]'): HTMLInputElement {
  const box = need<HTMLInputElement>(need(root, zone), input);
  Object.defineProperty(box, 'files', { value: files, configurable: true });
  box.dispatchEvent(new Event('change', { bubbles: true }));
  return box;
}

/** 붙여넣기 · 끌어다 놓기처럼 파일이 딸려 오는 일. 화면이 받아 갔으면 참이다. */
function bring(target: Element, type: string, carrier: object): boolean {
  const event = Object.assign(new Event(type, { bubbles: true, cancelable: true }), carrier);
  target.dispatchEvent(event);
  return event.defaultPrevented;
}

const paste = (target: Element, files: File[]) => bring(target, 'paste', { clipboardData: { files } });
const drag = (target: Element, type: 'dragover' | 'drop', files: File[], types = ['Files']) => bring(target, type, { dataTransfer: { files, types } });

const names = (root: HTMLElement, zone: string) => filesOf(root.querySelector(zone)).map((file) => file.name);

function link(root: HTMLElement, index: number, value: string): void {
  const select = root.querySelectorAll<HTMLSelectElement>(`${COMMON} [data-pp-photo-link]`)[index]!;
  select.value = value;
  select.dispatchEvent(new Event('change', { bubbles: true }));
}

const media = { matches: false };
const urls = { made: [] as string[], freed: [] as string[] };

beforeAll(() => {
  window.matchMedia = (() => media) as never;
  bindPhotos();
});

beforeEach(() => {
  urls.made = [];
  urls.freed = [];
  vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => {
    const url = `blob:${(file as File).name}`;
    urls.made.push(url);
    return url;
  });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { urls.freed.push(url); });
  return () => { vi.restoreAllMocks(); };
});

test('고른 사진은 미리보기로 보이고 수가 적힌다', () => {
  const root = open();
  expect(need(root, `${COMMON} [data-pp-photo-empty]`).hidden).toBe(false);
  const input = pick(root, COMMON, [fileOf('거실.jpg'), fileOf('주방.png', 'image/png')]);
  const photo = need<HTMLImageElement>(root, `${COMMON} img`);
  expect([photo.alt, photo.getAttribute('src'), photo.className]).toEqual(['거실.jpg', 'blob:거실.jpg', 'pp-tile__thumb']);
  expect(textsOf(root, `${COMMON} .pp-tile__name`)).toEqual(['거실.jpg', '주방.png']);
  expect(textOf(root, `${COMMON} [data-pp-photo-count]`)).toBe('2개');
  expect(need(root, `${COMMON} [data-pp-photo-empty]`).hidden).toBe(true);
  expect(need(root, `${COMMON} ${NOTE}`).hidden).toBe(true);
  expect(input.value).toBe('');
});

test('브라우저가 못 그리는 파일은 그림표로 보인다', () => {
  const root = open();
  pick(root, COMMON, [fileOf('폰.HEIC', 'image/heic'), fileOf('현장.mp4', 'video/mp4')]);
  pick(root, DRAFT, [fileOf('초안.pdf', 'application/pdf')]);
  const icons = Array.from(root.querySelectorAll('.pp-tile__thumb--file i'), (icon) => icon.className);
  expect(icons).toEqual(['fas fa-file-alt', 'fas fa-video', 'fas fa-file-alt']);
  expect(urls.made).toEqual([]);
});

test('앨범에서 고른 사진과 찍은 사진도 같은 칸에 들어간다', () => {
  const root = open();
  pick(root, FIRST, [fileOf('앨범.jpg')], '[data-pp-photo-album]');
  pick(root, FIRST, [fileOf('찍음.jpg')], '[data-pp-photo-camera]');
  expect(names(root, FIRST)).toEqual(['앨범.jpg', '찍음.jpg']);
});

test('같은 사진을 두 번 고르면 두 장으로 들어간다', () => {
  const root = open();
  const photo = fileOf('거실.jpg');
  pick(root, COMMON, [photo]);
  pick(root, COMMON, [photo]);
  expect(names(root, COMMON)).toEqual(['거실.jpg', '거실.jpg']);
});

test('빼기를 누르면 그 사진만 빠지고, 이어서 누르면 다음 사진이 빠진다', async () => {
  const root = open();
  pick(root, COMMON, [fileOf('가.jpg'), fileOf('나.jpg'), fileOf('다.jpg')]);
  const old = need(root, `${COMMON} [data-pp-photo-remove="1"]`);
  await press(root, `${COMMON} [data-pp-photo-remove="1"] i`);
  expect(names(root, COMMON)).toEqual(['가.jpg', '다.jpg']);
  old.click(); // 이미 사라진 단추
  expect(names(root, COMMON)).toEqual(['가.jpg', '다.jpg']);
  await press(root, `${COMMON} [data-pp-photo-remove="1"]`);
  await press(root, `${COMMON} [data-pp-photo-remove="0"]`);
  expect(names(root, COMMON)).toEqual([]);
  expect(textOf(root, `${COMMON} [data-pp-photo-count]`)).toBe('');
  expect(need(root, `${COMMON} [data-pp-photo-empty]`).hidden).toBe(false);
});

test('다시 그릴 때마다 앞서 만든 미리보기 주소를 놓아준다', async () => {
  const root = open();
  pick(root, COMMON, [fileOf('가.jpg'), fileOf('나.jpg')]);
  await press(root, `${COMMON} [data-pp-photo-remove="0"]`);
  expect(urls.freed.map(decodeURI)).toEqual(['blob:가.jpg', 'blob:나.jpg']);
  await press(root, `${COMMON} [data-pp-photo-remove="0"]`);
  expect(urls.freed.map(decodeURI)).toEqual(['blob:가.jpg', 'blob:나.jpg', 'blob:나.jpg']);
});

test('받지 않는 형식과 너무 큰 파일은 빼고 까닭을 보인다', () => {
  const root = open();
  pick(root, COMMON, [
    fileOf('초안.pdf', 'application/pdf'), fileOf('긴것.mp4', 'video/mp4', 50 * MB + 1), fileOf('큰것.jpg', 'image/jpeg', 20 * MB + 1),
    fileOf('큰것2.jpg', 'image/jpeg', 20 * MB + 1), fileOf('딱.jpg', 'image/jpeg', 20 * MB), fileOf('딱.mp4', 'video/mp4', 50 * MB),
  ]);
  expect(names(root, COMMON)).toEqual(['딱.jpg', '딱.mp4']);
  expect(need(root, `${COMMON} ${NOTE}`).textContent)
    .toBe('동영상 1개는 50MB를 넘어 넣지 못했습니다 · 사진 · 파일 2개는 20MB를 넘어 넣지 못했습니다 · 1개는 올릴 수 없는 형식입니다');
  expect(need(root, `${COMMON} ${NOTE}`).hidden).toBe(false);
  pick(root, COMMON, [fileOf('거실.jpg')]);
  expect([need(root, `${COMMON} ${NOTE}`).textContent, need(root, `${COMMON} ${NOTE}`).hidden]).toEqual(['', true]);
});

test('한 칸에는 50개까지만 들어간다', () => {
  const root = open();
  pick(root, COMMON, Array.from({ length: 52 }, (_, i) => fileOf(`${i}.jpg`)));
  expect(names(root, COMMON)).toHaveLength(50);
  expect(need(root, `${COMMON} ${NOTE}`).textContent).toBe('2개는 한 칸 50개를 넘어 넣지 못했습니다');
});

test('형식이 비어 있는 파일은 이름 끝으로 가린다', () => {
  const root = open();
  pick(root, COMMON, [fileOf('폰.HEIC', ''), fileOf('도면.dwg', '')]);
  pick(root, DRAFT, [fileOf('도면.DWG', ''), fileOf('메모.txt', 'text/plain')]);
  expect([names(root, COMMON), names(root, DRAFT)]).toEqual([['폰.HEIC'], ['도면.DWG']]);
});

test('공통 사진을 제품에 붙이고 다시 공통으로 돌린다', async () => {
  const root = open();
  pick(root, COMMON, [fileOf('가.jpg'), fileOf('나.jpg')]);
  expect(textsOf(root, `${COMMON} .pp-tile:first-child option`)).toEqual(['제품 연결', '1. 싱크대', '2. 미입력']);
  link(root, 0, '1');
  expect([names(root, COMMON), names(root, SECOND)]).toEqual([['나.jpg'], ['가.jpg']]);
  link(root, 0, '');
  expect(names(root, COMMON)).toEqual(['나.jpg']);
  expect(need(root, `${SECOND} [data-pp-photo-unlink]`).title).toBe('공통으로 이동');
  await press(root, `${SECOND} [data-pp-photo-unlink]`);
  expect([names(root, COMMON), names(root, SECOND)]).toEqual([['나.jpg', '가.jpg'], []]);
});

test('제품 연결 목록은 열 때 지금 제품 이름으로 바뀐다', () => {
  const root = open();
  pick(root, COMMON, [fileOf('가.jpg')]);
  need<HTMLInputElement>(root, '.pp-item:nth-child(2) [data-k]').value = ' 붙박이장 ';
  need(root, `${COMMON} [data-pp-photo-link]`).dispatchEvent(new Event('focusin', { bubbles: true }));
  expect(textsOf(root, `${COMMON} option`)).toEqual(['제품 연결', '1. 싱크대', '2. 붙박이장']);
});

test('제품이 없거나 공통 칸이 없으면 옮기는 단추가 없고, 초안 도면에는 늘 없다', () => {
  const noItems = open({ items: [] });
  pick(noItems, COMMON, [fileOf('가.jpg')]);
  pick(noItems, DRAFT, [fileOf('나.jpg')]);
  expect(noItems.querySelector('[data-pp-photo-link]')).toBeNull();
  noItems.remove();
  const noCommon = open({ common: false });
  pick(noCommon, FIRST, [fileOf('가.jpg')]);
  pick(noCommon, DRAFT, [fileOf('나.jpg')]);
  expect(noCommon.querySelector('[data-pp-photo-unlink], [data-pp-photo-link]')).toBeNull();
});

test('제품 카드를 빼면 그 사진이 공통으로 돌아간다', () => {
  const root = open();
  const remove = need(root, '.pp-item [data-pp-remove-item]');
  remove.addEventListener('click', () => remove.closest('.pp-item')!.remove());
  pick(root, FIRST, [fileOf('가.jpg')]);
  remove.click();
  expect(names(root, COMMON)).toEqual(['가.jpg']);
  expect(textOf(root, `${COMMON} [data-pp-photo-count]`)).toBe('1개');
});

test('하나 남은 제품 카드는 빠지지 않으므로 사진도 그대로 있다', async () => {
  const root = open({ items: ['싱크대'] });
  pick(root, FIRST, [fileOf('가.jpg')]);
  await press(root, '[data-pp-remove-item]');
  expect([names(root, FIRST), names(root, COMMON)]).toEqual([['가.jpg'], []]);
});

test('붙여넣은 사진은 커서가 있는 칸이나 그 제품 카드로 간다', () => {
  const root = open();
  expect(paste(need(root, DRAFT), [fileOf('도면.png', 'image/png')])).toBe(true);
  paste(need(root, '.pp-item:nth-child(2) [data-k]'), [fileOf('제품.png', 'image/png')]);
  paste(need(root, 'p'), [fileOf('현장.png', 'image/png')]);
  expect([names(root, DRAFT), names(root, SECOND), names(root, COMMON)]).toEqual([['도면.png'], ['제품.png'], ['현장.png']]);
});

test('넓은 화면에서 제품이 하나만 보이면 붙여넣은 사진이 그 제품으로 간다', () => {
  const root = open({ wide: true });
  paste(need(root, 'p'), [fileOf('현장.jpg')]);
  need(root, '.pp-item').classList.add('erp-item-row--md-hidden');
  paste(need(root, 'p'), [fileOf('제품.jpg')]);
  expect([names(root, COMMON), names(root, SECOND)]).toEqual([['현장.jpg'], ['제품.jpg']]);
});

test('글을 붙여넣거나 받을 칸이 없으면 브라우저에 맡긴다', () => {
  const root = open({ items: [], common: false });
  expect(paste(need(root, DRAFT), [])).toBe(false);
  expect(paste(need(root, 'p'), [fileOf('현장.jpg')])).toBe(false);
});

test('끌고 있는 칸만 밝아지고, 놓으면 들어간다', () => {
  const root = open();
  const lit = () => Array.from(root.querySelectorAll('.pp-drop--over'), (zone) => zone.getAttribute('data-pp-photo-zone'));
  drag(need(root, COMMON), 'dragover', []);
  drag(need(root, COMMON), 'dragover', []);
  expect(lit()).toEqual(['common']);
  drag(need(root, DRAFT), 'dragover', []);
  expect(lit()).toEqual(['draft']);
  expect(drag(need(root, DRAFT), 'drop', [fileOf('초안.pdf', 'application/pdf')])).toBe(true);
  expect([lit(), names(root, DRAFT)]).toEqual([[], ['초안.pdf']]);
});

test('칸 밖에 떨어뜨린 파일은 막고, 파일이 아닌 것은 브라우저에 맡긴다', () => {
  const root = open();
  drag(need(root, COMMON), 'dragover', []);
  expect(drag(need(root, 'p'), 'drop', [fileOf('가.jpg')])).toBe(true);
  expect(root.querySelector('.pp-drop--over')).toBeNull();
  expect(drag(need(root, 'p'), 'dragover', [], ['text/plain'])).toBe(false);
  expect(commonJobs()).toEqual([]);
});

/** 단추를 눌렀을 때 열리는 파일 칸. */
async function openedBy(root: HTMLElement, zone: string, button: string): Promise<string[]> {
  const opened: string[] = [];
  need(root, zone).querySelectorAll('input[type=file]').forEach((input) => {
    vi.spyOn(input as HTMLInputElement, 'click').mockImplementation(() => { opened.push(input.getAttributeNames().find((name) => name.startsWith('data-'))!); });
  });
  await press(need(root, zone), button);
  return opened;
}

test('앨범 단추는 안드로이드에서만 기기 갤러리를 여는 칸을 쓴다', async () => {
  const root = open();
  expect(await openedBy(root, COMMON, '[data-pp-photo-pick]')).toEqual(['data-pp-photo-input']);
  expect(await openedBy(root, COMMON, '[data-pp-photo-shoot]')).toEqual(['data-pp-photo-camera']);
});

test('안드로이드의 초안 도면 칸은 늘 쓰던 칸을 연다', async () => {
  const root = open();
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Mozilla/5.0 (Linux; Android 16)');
  expect(await openedBy(root, COMMON, '[data-pp-photo-pick]')).toEqual(['data-pp-photo-album']);
  expect(await openedBy(root, DRAFT, '[data-pp-photo-pick]')).toEqual(['data-pp-photo-input']);
});

test('올릴 목록은 공통 사진이 먼저, 초안 도면이 나중이다', () => {
  const root = open();
  const [photo, draft] = [fileOf('현장.jpg'), fileOf('초안.pdf', 'application/pdf')];
  pick(root, DRAFT, [draft]);
  pick(root, COMMON, [photo]);
  pick(root, FIRST, [fileOf('제품.jpg')]);
  expect(commonJobs()).toEqual([[photo, 'photo'], [draft, 'draft']]);
});

test('돌려받은 파일 목록을 고쳐도 칸은 그대로다. 칸이 없으면 빈 목록이다', () => {
  const root = open();
  pick(root, COMMON, [fileOf('가.jpg')]);
  filesOf(need(root, COMMON)).pop();
  expect(names(root, COMMON)).toEqual(['가.jpg']);
  expect(filesOf(null)).toEqual([]);
});
