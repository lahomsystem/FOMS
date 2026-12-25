/** 확인을 눌러야만 닫히는 공지 창. 아직 확인하지 않은 공지를 한 건씩 보인다. 차례는 서버가 정한다. */
import { ask } from '../../shell/hub';
import { need } from '../statement/dom';

interface Notice {
  id: number | string;
  /** 협력사에게만 보낸 공지와 모두에게 보낸 공지는 확인을 적는 주소가 다르다. */
  source: string;
  title?: string;
  message?: string;
  by?: string;
  at?: string;
  images?: unknown[];
}

interface Gallery {
  render(box: HTMLElement, images: unknown[] | undefined): void;
}

const NOT_SAVED = '확인을 저장하지 못했습니다. 다시 눌러 주세요.';

const sourceOf = (notice: Notice): 'notice' | 'partner' => (notice.source === 'notice' ? 'notice' : 'partner');

function parseQueue(raw: string | null): Notice[] {
  try {
    const value: unknown = JSON.parse(raw || '[]');
    return Array.isArray(value) ? value as Notice[] : [];
  } catch {
    return [];
  }
}

/** 차례를 못 읽어도 화면에 이미 그려진 첫 공지는 확인할 수 있어야 한다. */
function queueOf(root: HTMLElement, ok: HTMLElement): Notice[] {
  const queue = parseQueue(root.getAttribute('data-pp-notice-queue'));
  if (queue.length) return queue;
  return [{ source: ok.getAttribute('data-pp-notice-source')!, id: ok.getAttribute('data-pp-notice-id')! }];
}

/** 사진 창이 위에 열려 있으면 사진 창이 제 안에 초점을 가두므로 여기서는 손대지 않는다. */
const galleryOpen = (): boolean => Boolean(document.querySelector('.foms-notice-gallery:not([hidden])'));

function renderImages(root: HTMLElement, notice: Notice): void {
  const box = need(root, '[data-foms-notice-images]');
  const gallery = ask<Gallery>('FomsNoticeGallery');
  if (gallery) gallery.render(box, notice.images);
  else box.hidden = true;
}

/** 사진과 확인 단추 사이만 돈다. */
function cycleFocus(root: HTMLElement, back: boolean): void {
  const stops = Array.from(root.querySelectorAll<HTMLElement>('[data-foms-notice-thumb], [data-pp-notice-ok]'));
  const at = stops.indexOf(document.activeElement as HTMLElement);
  const next = back ? Math.max(at, 0) - 1 + stops.length : at + 1;
  stops[next % stops.length]!.focus();
}

/** 초점이 창 밖으로 나가지 않게 하고 Esc 를 막는다. 돌려준 함수를 부르면 그만둔다. */
function trapFocus(root: HTMLElement, ok: HTMLElement): () => void {
  const onFocusIn = (ev: FocusEvent): void => {
    if (!galleryOpen() && !root.contains(ev.target as Node)) ok.focus();
  };
  const onKeyDown = (ev: KeyboardEvent): void => {
    const inside = root.contains(ev.target as Node);
    if (galleryOpen() || (inside && !['Tab', 'Escape', 'Esc'].includes(ev.key))) return;
    ev.preventDefault();
    ev.stopPropagation();
    if (inside && ev.key === 'Tab') cycleFocus(root, ev.shiftKey);
    else ok.focus();
  };
  document.addEventListener('focusin', onFocusIn, true);
  document.addEventListener('keydown', onKeyDown, true);
  return () => {
    document.removeEventListener('focusin', onFocusIn, true);
    document.removeEventListener('keydown', onKeyDown, true);
  };
}

function show(root: HTMLElement, notice: Notice, place: string): void {
  const ok = need(root, '[data-pp-notice-ok]');
  ok.setAttribute('data-pp-notice-id', String(notice.id));
  ok.setAttribute('data-pp-notice-source', sourceOf(notice));
  need(root, '[data-pp-notice-title]').textContent = notice.title || '';
  need(root, '[data-pp-notice-body]').textContent = notice.message || '';
  need(root, '[data-pp-notice-meta]').textContent = notice.by ? [notice.by, notice.at].filter(Boolean).join(' · ') : '';
  need(root, '[data-pp-notice-count]').textContent = place;
  renderImages(root, notice);
  ok.focus();
}

async function acknowledge(root: HTMLElement, notice: Notice): Promise<void> {
  const base = root.getAttribute(sourceOf(notice) === 'notice' ? 'data-pp-notice-new-url' : 'data-pp-notice-url')!;
  const url = base.replace('/notices/0/', `/notices/${encodeURIComponent(notice.id)}/`);
  const response = await fetch(url, { method: 'POST', credentials: 'same-origin' });
  const body = await response.json().catch(() => null) as { success?: boolean; error?: unknown } | null;
  // 이미 끝난 공지는 서버가 거절한다. 붙들고 있으면 창이 안 닫히므로 다음으로 넘어간다.
  const gone = response.status >= 400 && response.status < 500;
  if (!gone && !(response.ok && body?.success)) throw new Error(String(body?.error || NOT_SAVED));
}

export function bindNotice(root: HTMLElement): void {
  const ok = need<HTMLButtonElement>(root, '[data-pp-notice-ok]');
  const status = need(root, '[data-pp-notice-status]');
  const queue = queueOf(root, ok);
  const release = trapFocus(root, ok);
  let index = 0;
  document.body.classList.add('pp-notice-open');
  renderImages(root, queue[0]!);
  ok.focus();

  const next = (): void => {
    index += 1;
    const notice = queue[index];
    if (notice) { show(root, notice, `${index + 1} / ${queue.length}`); return; }
    release();
    root.remove();
    document.body.classList.remove('pp-notice-open');
  };

  ok.addEventListener('click', async () => {
    ok.disabled = true;
    status.textContent = '';
    status.classList.remove('pp-status--error');
    try {
      await acknowledge(root, queue[index]!);
      next();
    } catch (error) {
      status.textContent = (error as Error).message;
      status.classList.add('pp-status--error');
    }
    ok.disabled = false;
  });
}
