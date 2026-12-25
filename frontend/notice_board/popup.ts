/**
 * 공지 창. 확인하지 않은 공지를 한 장씩 띄우고, 확인을 눌러야 다음으로 넘어간다.
 *
 * Esc 나 바깥을 눌러서는 닫히지 않는다. 더 급한 창이나 사진 창이 위에 떠 있는 동안에는 키와 초점을 그 창에 넘긴다.
 */
import { render, type NoticePhoto } from './gallery';
import { idUrl, postJson, setBadges } from './marks';

interface Notice {
  id: number;
  title?: string;
  body?: string;
  created_by_name?: string | null;
  created_at?: string | null;
  images?: NoticePhoto[];
}

interface Summary {
  pending: Notice[];
  unread: number | null;
}

const MAX_POPUPS = 5;
/** 공지 창보다 위에 뜨는 창. */
const HIGHER = '#foms-urgent-alert, .foms-drawing-alert:not([hidden]), .foms-notice-gallery:not([hidden])';

function higherOpen(): boolean {
  return !!document.querySelector(HIGHER);
}

class NoticePopup {
  /** 맨 앞이 지금 보이는 공지다. */
  private queue: Notice[];
  private total: number;
  private index = 0;

  constructor(private readonly root: HTMLElement, private readonly ok: HTMLButtonElement, pending: Notice[]) {
    this.queue = pending.slice(0, MAX_POPUPS);
    this.total = this.queue.length;
  }

  open(): void {
    this.ok.addEventListener('click', () => { void this.confirm(); });
    document.addEventListener('focusin', this.onFocusIn, true);
    document.addEventListener('keydown', this.onKeyDown, true);
    this.root.hidden = false;
    document.documentElement.classList.add('foms-notice-open');
    this.show(this.queue[0]!);
  }

  private close(): void {
    document.removeEventListener('focusin', this.onFocusIn, true);
    document.removeEventListener('keydown', this.onKeyDown, true);
    this.root.hidden = true;
    document.documentElement.classList.remove('foms-notice-open');
  }

  private readonly onFocusIn = (ev: FocusEvent): void => {
    if (higherOpen() || this.root.contains(ev.target as Node)) return;
    this.ok.focus();
  };

  private readonly onKeyDown = (ev: KeyboardEvent): void => {
    if (higherOpen()) return;
    const isInside = this.root.contains(ev.target as Node);
    if (isInside && !['Tab', 'Escape', 'Esc'].includes(ev.key)) return;
    ev.preventDefault();
    ev.stopPropagation();
    if (isInside && ev.key === 'Tab') this.moveFocus(ev.shiftKey);
    else this.ok.focus();
  };

  /** 초점이 작은 사진과 확인 단추 사이에서만 돌게 한다. */
  private moveFocus(isBackward: boolean): void {
    const list = Array.from(this.root.querySelectorAll<HTMLElement>('[data-foms-notice-thumb], [data-foms-notice-ok]'));
    const at = list.indexOf(document.activeElement as HTMLElement);
    const next = isBackward ? (at <= 0 ? list.length - 1 : at - 1) : (at + 1) % list.length;
    (list[next] || this.ok).focus();
  }

  private write(part: string, text: string | undefined): void {
    const node = this.root.querySelector(`[data-foms-notice-${part}]`);
    if (node) node.textContent = text || '';
  }

  private writeStatus(text: string): void {
    this.write('status', text);
    this.root.querySelector('[data-foms-notice-status]')?.classList.toggle('is-error', !!text);
  }

  private show(notice: Notice): void {
    this.write('title', notice.title);
    this.write('body', notice.body);
    this.write('meta', [notice.created_by_name, notice.created_at].filter(Boolean).join(' · '));
    render(this.root.querySelector<HTMLElement>('[data-foms-notice-images]'), notice.images);
    this.write('count', this.total > 1 ? `${this.index + 1} / ${this.total}` : '');
    this.writeStatus('');
    this.ok.focus();
  }

  private advance(next: Notice[]): void {
    this.queue = next;
    if (!next[0]) { this.close(); return; }
    this.index += 1;
    this.total = Math.max(this.total, this.index + next.length);
    this.show(next[0]);
  }

  private async confirm(): Promise<void> {
    const current = this.queue[0];
    if (!current) return;
    this.ok.disabled = true;
    try {
      this.advance(await this.acknowledge(current));
    } catch (err) {
      this.writeStatus((err as Error).message);
    }
    this.ok.disabled = false;
  }

  /** 확인했다고 남기고 이어서 띄울 공지를 돌려준다. 그새 끝난 공지면 그것만 빼고 이어 간다. */
  private async acknowledge(current: Notice): Promise<Notice[]> {
    const result = await postJson<Summary>(idUrl(this.root.getAttribute('data-ack-url'), current.id));
    if (!result.ok) return this.queue.filter((notice) => String(notice.id) !== String(current.id));
    const { pending, unread } = result.data;
    if (unread != null) setBadges(unread);
    return Array.isArray(pending) ? pending : [];
  }
}

function bindPopup(root: HTMLElement, pending: Notice[]): void {
  const ok = root.querySelector<HTMLButtonElement>('[data-foms-notice-ok]');
  if (ok) new NoticePopup(root, ok, pending).open();
}

/** 확인하지 않은 공지와 안 읽음 수를 한 번에 받는다. 공지를 못 받아도 하던 일을 막지 않으려고 오류는 알리지 않는다. */
export async function loadPopup(root: HTMLElement): Promise<void> {
  const url = root.getAttribute('data-list-url');
  if (!url) return;
  try {
    const resp = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    let data: { success?: boolean; data?: Partial<Summary> | null } | null = null;
    try { data = await resp.json(); } catch (e) { data = null; }
    if (!data || !data.success || !data.data) return;
    setBadges(data.data.unread);
    const pending = Array.isArray(data.data.pending) ? data.data.pending.filter(Boolean) : [];
    if (pending.length) bindPopup(root, pending);
  } catch (e) {
    // 다음 화면을 열 때 다시 받는다.
  }
}
