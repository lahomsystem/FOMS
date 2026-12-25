/** 공지에 붙일 사진 칸. 고르거나 끌어 놓은 사진을 한 장씩 올리고, 차례를 바꾸고, 뺀다. */
import type { NoticePhoto, render } from '../gallery';
import { readNotice } from './notice';
import { el, need } from './parts';

/** 저장할 때 서버로 보내는 사진. */
export interface SavedPhoto {
  key: string;
  thumb_key?: string;
  name?: string;
  width?: number;
  height?: number;
  size?: number;
}

export interface Photo extends SavedPhoto {
  preview_url: string;
  thumb_url: string;
}

/** 올리는 동안 줄에 먼저 세워 두는 자리. */
interface Uploading {
  pending: true;
  name: string;
}

type Slot = Photo | Uploading;

const MAX_BYTES = 15 * 1024 * 1024;
const OK_EXT = /\.(jpe?g|png|webp|heic|heif)$/i;

const isUploading = (slot: Slot): slot is Uploading => 'pending' in slot && slot.pending;

function iconButton(label: string, iconName: string, action: string, index: number, isOff: boolean): HTMLButtonElement {
  const button = el('button', 'foms-notice-upload__btn');
  button.type = 'button';
  button.setAttribute('aria-label', label);
  button.setAttribute('data-image-action', action);
  button.setAttribute('data-image-index', String(index));
  button.disabled = isOff;
  const icon = el('i', `fas ${iconName}`);
  icon.setAttribute('aria-hidden', 'true');
  button.appendChild(icon);
  return button;
}

function drawUploading(slot: Uploading): HTMLElement {
  const row = el('li', 'foms-notice-upload is-pending');
  row.appendChild(el('span', 'foms-notice-upload__spinner', '올리는 중…'));
  row.appendChild(el('span', 'foms-notice-upload__name', slot.name));
  return row;
}

/** 누르면 받는 사람과 같은 사진 창이 뜨는 작은 사진. */
function drawThumb(photo: Photo, at: number, all: NoticePhoto[]): HTMLElement {
  const box: HTMLElement & { __fomsImages?: NoticePhoto[] } = el('div', 'foms-notice-thumbs foms-notice-upload__thumb');
  box.setAttribute('data-foms-notice-images', '');
  const thumb = el('button', 'foms-notice-thumb');
  thumb.type = 'button';
  thumb.setAttribute('data-foms-notice-thumb', '');
  thumb.setAttribute('data-index', String(at));
  thumb.setAttribute('aria-label', `사진 ${at + 1} 크게 보기`);
  const img = el('img', 'foms-notice-thumb__img');
  img.alt = '';
  img.src = photo.thumb_url;
  thumb.appendChild(img);
  box.appendChild(thumb);
  // 사진 창이 이 이름에서 넘겨 볼 사진들을 읽는다.
  box.__fomsImages = all;
  return box;
}

function drawTools(at: number, count: number): HTMLElement {
  const tools = el('span', 'foms-notice-upload__tools');
  tools.appendChild(iconButton('앞으로', 'fa-arrow-left', 'left', at, at === 0));
  tools.appendChild(iconButton('뒤로', 'fa-arrow-right', 'right', at, at === count - 1));
  tools.appendChild(iconButton('사진 빼기', 'fa-xmark', 'remove', at, false));
  return tools;
}

/** 사진 한 장을 올린다. 올리지 못하면 까닭을 담아 던진다. */
async function send(url: string, file: File): Promise<Photo> {
  const body = new FormData();
  body.append('image', file, file.name);
  const response = await fetch(url, { method: 'POST', credentials: 'same-origin', body, headers: { Accept: 'application/json' } });
  const answer = await response.json().catch(() => null) as { success?: unknown; data?: Photo; error?: string } | null;
  if (!response.ok || !answer?.success || !answer.data) {
    throw new Error(answer?.error || `사진을 올리지 못했어요(${response.status}).`);
  }
  return answer.data;
}

export class Photos {
  private readonly field: HTMLElement;
  private readonly input: HTMLInputElement;
  private readonly drop: HTMLElement;
  private readonly listBox: HTMLElement;
  private readonly statusBox: HTMLElement;
  private readonly countBox: HTMLElement;
  private readonly uploadUrl: string;
  private readonly max: number;
  private readonly slots: Slot[];

  constructor(private readonly root: HTMLElement) {
    this.field = need(root, '[data-notice-images-field]');
    this.input = need(this.field, '[data-images-input]');
    this.drop = need(this.field, '[data-images-drop]');
    this.listBox = need(this.field, '[data-images-list]');
    this.statusBox = need(this.field, '[data-images-status]');
    this.countBox = need(this.field, '[data-images-count]');
    this.uploadUrl = this.field.getAttribute('data-upload-url') || '/api/admin/notices/images';
    this.max = Number(this.field.getAttribute('data-max')) || 5;
    const { images } = readNotice(root);
    this.slots = (Array.isArray(images) ? images : [])
      .filter((photo) => photo?.key && photo.thumb_url && photo.preview_url)
      .slice(0, this.max);
  }

  start(): void {
    this.field.addEventListener('click', (event) => {
      const button = (event.target as Element).closest('[data-image-action]');
      if (button) this.change(button);
    });
    this.input.addEventListener('change', () => { void this.add(this.input.files); });
    this.watchDrop();
    this.draw();
  }

  isBusy(): boolean {
    return this.slots.some(isUploading);
  }

  /** 다 올라간 사진. */
  saved(): Photo[] {
    return this.slots.filter((slot): slot is Photo => !isUploading(slot));
  }

  /** 공지와 함께 저장할 값. 보는 주소는 뺀다. */
  values(): SavedPhoto[] {
    return this.saved().map(({ key, thumb_key, name, width, height, size }) => ({ key, thumb_key, name, width, height, size }));
  }

  private watchDrop(): void {
    const { drop } = this;
    ['dragenter', 'dragover'].forEach((name) => drop.addEventListener(name, (event) => {
      event.preventDefault();
      drop.classList.add('is-dragover');
    }));
    ['dragleave', 'drop'].forEach((name) => drop.addEventListener(name, () => drop.classList.remove('is-dragover')));
    drop.addEventListener('drop', (event) => {
      event.preventDefault();
      void this.add(event.dataTransfer?.files);
    });
  }

  private say(text: string, isError = false): void {
    this.statusBox.textContent = text;
    this.statusBox.classList.toggle('is-error', isError);
  }

  private forGallery(): NoticePhoto[] {
    return this.saved().map((photo) => ({ url: photo.preview_url, thumb_url: photo.thumb_url, name: photo.name }));
  }

  private draw(): void {
    this.listBox.textContent = '';
    const saved = this.saved();
    this.slots.forEach((slot) => {
      this.listBox.appendChild(isUploading(slot) ? drawUploading(slot) : this.drawRow(slot, saved.indexOf(slot), saved.length));
    });
    this.countBox.textContent = `${this.slots.length} / ${this.max}`;
    this.drop.classList.toggle('is-full', this.slots.length >= this.max);
    this.drawPreview();
  }

  private drawRow(photo: Photo, at: number, count: number): HTMLElement {
    const row = el('li', 'foms-notice-upload');
    row.appendChild(drawThumb(photo, at, this.forGallery()));
    row.appendChild(el('span', 'foms-notice-upload__name', photo.name));
    row.appendChild(drawTools(at, count));
    return row;
  }

  /** 휴대폰 미리보기 안의 사진 줄. */
  private drawPreview(): void {
    const gallery = (window as Window & { FomsNoticeGallery?: { render: typeof render } }).FomsNoticeGallery;
    this.root.querySelectorAll<HTMLElement>('[data-preview-images]').forEach((box) => {
      if (gallery) gallery.render(box, this.forGallery());
      else box.hidden = true;
    });
  }

  /** 받지 않을 사진이면 까닭을 준다. */
  private refusal(file: File): string {
    if (this.slots.length >= this.max) return `사진은 ${this.max}장까지 올릴 수 있어요.`;
    if (!OK_EXT.test(file.name) && !file.type.startsWith('image/')) return `${file.name}: JPG · PNG · WEBP · HEIC 사진만 올릴 수 있어요.`;
    return file.size > MAX_BYTES ? `${file.name}: 한 장에 15MB 까지 올릴 수 있어요.` : '';
  }

  private async add(files: FileList | null | undefined): Promise<void> {
    if (!files?.length) return;
    const problems = new Set<string>();
    const jobs: { file: File; slot: Uploading }[] = [];
    Array.from(files).forEach((file) => {
      const why = this.refusal(file);
      if (why) {
        problems.add(why);
        return;
      }
      const slot: Uploading = { pending: true, name: file.name };
      this.slots.push(slot);
      jobs.push({ file, slot });
    });
    this.draw();
    this.say(jobs.length ? '사진을 올리는 중이에요…' : '');
    // 여러 장을 한꺼번에 보내지 않고 차례로 올린다.
    for (const { file, slot } of jobs) {
      const why = await this.upload(file, slot);
      if (why) problems.add(why);
      this.draw();
    }
    const done = jobs.length ? '사진을 올렸어요. 저장을 눌러야 공지에 붙어요.' : '';
    this.say(Array.from(problems).join(' ') || done, problems.size > 0);
    this.input.value = '';
  }

  /** 세워 둔 자리를 올린 사진으로 바꾼다. 실패하면 자리를 치우고 까닭을 준다. */
  private async upload(file: File, slot: Uploading): Promise<string> {
    try {
      const photo = await send(this.uploadUrl, file);
      this.slots.splice(this.slots.indexOf(slot), 1, photo);
      return '';
    } catch (error) {
      this.slots.splice(this.slots.indexOf(slot), 1);
      return `${file.name}: ${(error as Error).message || '사진을 올리지 못했어요.'}`;
    }
  }

  private change(button: Element): void {
    const action = button.getAttribute('data-image-action');
    const saved = this.saved();
    const index = Number(button.getAttribute('data-image-index'));
    const photo = saved[index];
    if (!photo) return;
    const at = this.slots.indexOf(photo);
    if (action === 'remove') {
      this.slots.splice(at, 1);
      this.say('사진을 뺐어요. 저장을 눌러야 반영돼요.');
    } else {
      const other = saved[index + (action === 'left' ? -1 : 1)];
      if (!other) return;
      this.slots[this.slots.indexOf(other)] = photo;
      this.slots[at] = other;
    }
    this.draw();
  }
}
