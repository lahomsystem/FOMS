/** 아래에서 올라오는 세부 창을 여닫고, 누른 줄의 세부를 받아 넣는다. */
import { Html, html, setHtml } from '../../shell/html';

const LOCKED = 'ship-ph-lock';
const SCROLLER = '.ship-ph-sheet__scroll';

const versionIn = (part: Element): string | null => part.querySelector('[data-version]')?.getAttribute('data-version') ?? null;

export const phoneOf = (node: Element | null): HTMLElement | null => node?.closest<HTMLElement>('[data-ship-ph]') ?? null;
export const shownPhone = (): HTMLElement | null => document.querySelector<HTMLElement>('[data-ship-ph]');
export const drawerOf = (phone: HTMLElement): HTMLElement | null => phone.querySelector<HTMLElement>('[data-ship-ph-drawer]');
export const isOpen = (phone: HTMLElement | null): phone is HTMLElement => phone?.classList.contains('is-drawer') ?? false;

/** 세부 창 위에 다른 서랍이나 창이 떠 있는지. 떠 있으면 키와 손짓은 그쪽 몫이다. */
export const isCovered = (): boolean => document.querySelector('.offcanvas.show, .modal.show') !== null;

/** 서버가 그려 준 조각을 받는다. */
export async function fetchPart(url: string): Promise<Html> {
  const response = await fetch(url, {
    credentials: 'same-origin',
    headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'text/html' },
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return new Html(await response.text());
}

function toggle(phone: HTMLElement, opened: boolean): void {
  phone.classList.toggle('is-drawer', opened);
  drawerOf(phone)?.setAttribute('aria-hidden', String(!opened));
  document.documentElement.classList.toggle(LOCKED, opened);
}

function markOpen(phone: HTMLElement, opened: HTMLElement | null): void {
  for (const row of phone.querySelectorAll('[data-ship-ph-row]')) row.classList.toggle('is-open', row === opened);
}

function showMessage(phone: HTMLElement, text: string, retry?: () => void): void {
  const body = phone.querySelector('[data-ship-ph-body]');
  if (!body) return;
  const again = retry ? html`<br><button type="button" class="ship-ph-btn">다시 불러오기</button>` : null;
  setHtml(body, html`<p class="ship-ph-drw__msg" role="status">${text}${again}</p>`);
  if (retry) body.querySelector('button')?.addEventListener('click', retry);
}

export class Drawer {
  private row: HTMLElement | null = null;
  /** 몇 번째 받기인지. 늦게 온 답이 새로 연 창을 덮지 않게 견준다. */
  private turn = 0;

  open(phone: HTMLElement, row: HTMLElement): void {
    this.row = row;
    markOpen(phone, row);
    toggle(phone, true);
    void this.load(phone, row);
  }

  /**
   * 패킹 창을 닫은 뒤에 부른다. 패킹도 주문의 판 번호를 올리므로, 그대로 두면 이어서 고른 시공자와 상차가 거절된다.
   * 번호만 베끼지 않고 세부를 새로 끼워 그사이 남이 고친 것도 보이게 한다. 고르다 만 상차나 열린 이름판이 있으면 손대지 않는다.
   */
  async freshen(): Promise<void> {
    const { row, turn } = this;
    const body = shownPhone()?.querySelector('[data-ship-ph-body]');
    const held = body && versionIn(body);
    if (!row || !body || held == null) return;
    try {
      const part = await fetchPart(String(row.dataset.shipPhSheet));
      if (turn !== this.turn || body.querySelector('[data-load-orig]') || document.querySelector('.foms-ship-names')) return;
      const next = document.createElement('div');
      setHtml(next, part);
      if (!(Number(versionIn(next)) > Number(held))) return; // 그사이 저장했으면 그대로 둔다
      const top = body.querySelector(SCROLLER)?.scrollTop ?? 0;
      setHtml(body, part);
      const scroller = body.querySelector(SCROLLER);
      if (scroller) scroller.scrollTop = top;
    } catch (error) {
      console.error('패킹한 뒤 휴대폰 출고 세부를 다시 받지 못했습니다.', error);
    }
  }

  /** 닫고, 눌렀던 줄로 초점을 돌려준다. */
  close(phone = shownPhone()): void {
    if (!isOpen(phone)) return;
    toggle(phone, false);
    markOpen(phone, null);
    const { row } = this;
    this.forget();
    if (row?.isConnected) row.focus({ preventScroll: true });
  }

  /** 화면이나 조각이 바뀌었다. 받던 것을 버리고, 열린 창이 없으면 뒤 화면이 다시 움직이게 한다. */
  reset(): void {
    this.forget();
    if (!isOpen(shownPhone())) document.documentElement.classList.remove(LOCKED);
  }

  private forget(): void {
    this.row = null;
    this.turn += 1;
  }

  private async load(phone: HTMLElement, row: HTMLElement): Promise<void> {
    this.turn += 1;
    const { turn } = this;
    showMessage(phone, '불러오는 중이에요…');
    try {
      const part = await fetchPart(String(row.dataset.shipPhSheet));
      if (turn === this.turn) this.fill(phone, part);
    } catch (error) {
      console.error('휴대폰 출고 세부를 불러오지 못했습니다.', error);
      if (turn === this.turn) showMessage(phone, '세부를 못 불러왔어요.', () => { if (this.row) void this.load(phone, this.row); });
    }
  }

  private fill(phone: HTMLElement, part: Html): void {
    const body = phone.querySelector('[data-ship-ph-body]');
    if (!body) return;
    setHtml(body, part);
    body.querySelector<HTMLElement>('[data-ship-ph-close]')?.focus({ preventScroll: true });
  }
}
