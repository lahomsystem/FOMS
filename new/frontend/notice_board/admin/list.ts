/** 관리자 공지 목록. 줄을 그리고, 물어본 뒤에 지운다. */
import { ask, el, need, showMessage } from './parts';
import { drawRow, type NoticeItem } from './row';

/** 쓰기 화면이 저장하고 목록으로 넘어오면서 남기는 글. */
const SAVED_TEXT = 'foms-notice-flash';

const REFUSED = '처리하지 못했습니다';

/** 서버는 공지를 목록 그대로 주기도 하고 `items` 에 담아 주기도 한다. */
function itemsIn(data: unknown): NoticeItem[] {
  if (Array.isArray(data)) return data as NoticeItem[];
  const items = (data as { items?: unknown } | null | undefined)?.items;
  return Array.isArray(items) ? items as NoticeItem[] : [];
}

class ListScreen {
  private readonly body: HTMLElement;
  private readonly apiUrl: string;
  private readonly pageBase: string;

  constructor(private readonly root: HTMLElement) {
    this.body = need(root, '[data-notice-list-body]');
    this.apiUrl = root.getAttribute('data-api-url') || '/api/admin/notices';
    this.pageBase = root.getAttribute('data-page-base') || '/admin/notices';
  }

  start(): void {
    this.body.addEventListener('click', (event) => {
      const button = (event.target as Element).closest<HTMLButtonElement>('[data-notice-delete]');
      if (button) void this.remove(button);
    });
    this.showSavedText();
    void this.load();
  }

  /** 저장했다는 글을 한 번만 보인다. */
  private showSavedText(): void {
    try {
      const text = window.sessionStorage.getItem(SAVED_TEXT);
      if (!text) return;
      window.sessionStorage.removeItem(SAVED_TEXT);
      showMessage(this.root, 'success', text);
    } catch {
      // 브라우저가 저장소를 막아 두면 글만 안 보인다.
    }
  }

  private showEmpty(text: string): void {
    this.body.textContent = '';
    this.body.appendChild(el('p', 'foms-notice-empty', text));
  }

  private draw(items: NoticeItem[]): void {
    if (!items.length) {
      this.showEmpty('아직 쓴 공지가 없어요. [공지 쓰기]를 눌러 첫 공지를 올려 보세요.');
      return;
    }
    this.body.textContent = '';
    items.forEach((item) => this.body.appendChild(drawRow(item, this.pageBase)));
  }

  private async load(): Promise<void> {
    const answer = await ask(this.apiUrl, 'GET', REFUSED);
    if (!answer.ok) {
      this.showEmpty('공지를 불러오지 못했어요.');
      showMessage(this.root, 'danger', answer.error);
      return;
    }
    this.draw(itemsIn(answer.data));
  }

  private async remove(button: HTMLButtonElement): Promise<void> {
    const title = button.getAttribute('data-notice-title') || '이 공지';
    if (!window.confirm(`"${title}" 공지를 지울까요? 받는 사람 화면에서도 사라져요.`)) return;
    button.disabled = true;
    const answer = await ask(`${this.apiUrl}/${button.getAttribute('data-notice-delete')}`, 'DELETE', REFUSED);
    if (!answer.ok) {
      button.disabled = false;
      showMessage(this.root, 'danger', answer.error);
      return;
    }
    showMessage(this.root, 'success', '공지를 지웠어요.');
    void this.load();
  }
}

export function startList(root: HTMLElement): void {
  new ListScreen(root).start();
}
