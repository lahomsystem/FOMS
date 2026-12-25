/** 사진 칸마다 고른 파일을 들고 있으면서 미리보기를 그린다. 파일은 주문이 저장될 때까지 브라우저에만 있다. */

type ZoneKind = 'item' | 'common' | 'draft';

const picked = new WeakMap<Element, File[]>();
/** 미리보기가 붙들고 있는 주소. 다시 그릴 때 놓아주지 않으면 사진이 메모리에 쌓인다. */
const previews = new WeakMap<Element, string[]>();

/** 칸에 고른 파일. 돌려준 목록을 고치면 칸의 것이 바뀐다. 고친 뒤에는 `render` 를 부른다. */
export function pickedIn(zone: Element): File[] {
  const files = picked.get(zone) ?? [];
  picked.set(zone, files);
  return files;
}

export function zoneOf(root: ParentNode | null | undefined, kind: ZoneKind): HTMLElement | null {
  return root?.querySelector<HTMLElement>(`[data-pp-photo-zone="${kind}"]`) ?? null;
}

/** 화면에 있는 제품 카드. */
export function cards(): HTMLElement[] {
  return Array.from(document.querySelectorAll<HTMLElement>('[data-pp-items] .pp-item'));
}

function cardName(card: HTMLElement, i: number): string {
  const input = card.querySelector<HTMLInputElement>('[data-k="product_name"]');
  return `${i + 1}. ${input?.value.trim() || '미입력'}`;
}

function icon(name: string): HTMLElement {
  const mark = document.createElement('i');
  mark.className = `fas ${name}`;
  return mark;
}

function button(look: string, attribute: string, index: number, iconName: string, title: string): HTMLButtonElement {
  const made = document.createElement('button');
  made.type = 'button';
  made.className = `btn btn-sm ${look}`;
  made.setAttribute(attribute, String(index));
  made.title = title;
  made.setAttribute('aria-label', title);
  made.append(icon(iconName));
  return made;
}

function optionOf(text: string, value: string): HTMLOptionElement {
  const option = document.createElement('option');
  option.textContent = text;
  option.value = value;
  return option;
}

/** "제품 연결" 목록을 지금 있는 제품으로 채운다. 제품 이름과 수가 그사이 바뀌므로 열 때마다 부른다. */
export function fillLinks(select: HTMLSelectElement): void {
  select.textContent = '';
  select.append(optionOf('제품 연결', ''), ...cards().map((card, i) => optionOf(cardName(card, i), String(i))));
}

function linkSelect(index: number): HTMLSelectElement {
  const select = document.createElement('select');
  select.className = 'form-select form-select-sm pp-tile__link';
  select.setAttribute('data-pp-photo-link', String(index));
  select.setAttribute('aria-label', '제품 연결');
  fillLinks(select);
  return select;
}

/** 브라우저가 그릴 수 있는 사진인지 본다. HEIC 는 PC 브라우저가 못 그린다. */
function isDrawable(file: File): boolean {
  return file.type.startsWith('image/') && !/\.(heic|heif)$/i.test(file.name);
}

function thumb(file: File, urls: string[]): HTMLElement {
  if (isDrawable(file)) {
    const photo = document.createElement('img');
    photo.className = 'pp-tile__thumb';
    photo.alt = file.name;
    photo.src = URL.createObjectURL(file);
    urls.push(photo.src);
    return photo;
  }
  const mark = document.createElement('span');
  mark.className = 'pp-tile__thumb pp-tile__thumb--file';
  mark.append(icon(file.type.startsWith('video/') ? 'fa-video' : 'fa-file-alt'));
  return mark;
}

function nameLine(file: File): HTMLElement {
  const name = document.createElement('div');
  name.className = 'small text-truncate flex-grow-1 pp-tile__name';
  name.title = file.name;
  name.textContent = file.name;
  return name;
}

function tile(zone: HTMLElement, file: File, index: number, urls: string[]): HTMLElement {
  const kind = zone.getAttribute('data-pp-photo-zone');
  const made = document.createElement('div');
  made.className = 'pp-tile border rounded bg-white p-1 d-flex align-items-center gap-1';
  made.append(thumb(file, urls), nameLine(file));
  if (kind === 'common' && cards().length) made.append(linkSelect(index));
  if (kind === 'item' && zoneOf(document, 'common')) {
    made.append(button('btn-outline-secondary', 'data-pp-photo-unlink', index, 'fa-unlink', '공통으로 이동'));
  }
  made.append(button('btn-outline-danger', 'data-pp-photo-remove', index, 'fa-times', '빼기'));
  return made;
}

export function render(zone: HTMLElement): void {
  const files = pickedIn(zone);
  const urls: string[] = [];
  previews.get(zone)?.forEach((url) => URL.revokeObjectURL(url));
  previews.set(zone, urls);
  const gallery = zone.querySelector('[data-pp-photo-gallery]')!;
  gallery.textContent = '';
  gallery.append(...files.map((file, i) => tile(zone, file, i, urls)));
  zone.querySelector<HTMLElement>('[data-pp-photo-empty]')!.hidden = files.length > 0;
  zone.querySelector('[data-pp-photo-count]')!.textContent = files.length ? `${files.length}개` : '';
}
