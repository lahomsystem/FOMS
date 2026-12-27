/**
 * 쓰다 만 공지를 이 탭에 잠깐 맡아 둔다.
 *
 * 휴대폰은 사진을 고르러 다른 앱에 다녀오는 사이 이 화면을 지웠다가 다시 읽는 일이 잦다. 그래서 화면을 떠나기 직전마다 적어 두고,
 * 다시 열리면 `data-notice` 에 겹쳐 고치기 화면처럼 미리 채우게 한다. 열쇠와 담는 꼴은 옛 화면과 같아 서로 되살린다.
 */
import { readNotice, type Notice } from './notice';

const TTL_MS = 30 * 60 * 1000;

function isBlank(notice: Notice): boolean {
  const { staff_all, partner_all, staff_teams, partner_org_ids } = notice.audience || {};
  const isPicked = staff_all || partner_all || staff_teams?.length || partner_org_ids?.length;
  return !notice.title && !String(notice.body || '').trim() && !notice.images?.length && !isPicked;
}

export class Draft {
  private readonly key: string;
  /** 저장했거나 일부러 떠났으면 더 적지 않는다. */
  private isDone = false;

  constructor(private readonly root: HTMLElement) {
    const isEdit = root.getAttribute('data-mode') === 'edit';
    this.key = `foms-notice-draft:${isEdit ? String(readNotice(root).id || '') : 'new'}`;
  }

  /** 맡아 둔 글이 있으면 `data-notice` 에 겹치고 알린다. 칸을 채우기 전에 부른다. */
  restore(): void {
    const saved = this.read();
    if (!saved) return;
    this.root.setAttribute('data-notice', JSON.stringify({ ...readNotice(this.root), ...saved, draft: true }));
    const box = this.root.querySelector('[data-notice-message]');
    if (!box) return;
    box.className = 'alert foms-notice-admin__message alert-info';
    box.textContent = '쓰던 내용을 되살렸어요. 확인한 뒤 저장해 주세요.';
  }

  /** 사진 칸을 눌러 다른 앱으로 넘어가기 전, 화면이 가려질 때, 떠날 때마다 적어 둔다. */
  watch(current: () => Notice): void {
    const save = (): void => this.save(current);
    this.root.addEventListener('click', (event) => {
      if ((event.target as Element).closest('a[href]')) this.clear();
      else window.setTimeout(save, 0);
    }, true);
    this.root.addEventListener('change', save);
    document.addEventListener('visibilitychange', () => { // perf-ok: 관리자 화면은 늘 문서를 새로 연다
      if (document.visibilityState === 'hidden') save();
    });
    window.addEventListener('pagehide', save); // perf-ok: 관리자 화면은 늘 문서를 새로 연다
  }

  clear(): void {
    this.isDone = true;
    try {
      window.sessionStorage.removeItem(this.key);
    } catch {
      // 브라우저가 저장소를 막아 두었으면 맡긴 것도 없다.
    }
  }

  private read(): Notice | null {
    try {
      const saved = JSON.parse(window.sessionStorage.getItem(this.key) || 'null') as { at?: unknown; data?: Notice } | null;
      if (saved?.data && Date.now() - Number(saved.at) < TTL_MS) return saved.data;
      window.sessionStorage.removeItem(this.key);
    } catch {
      // 저장소가 막혔거나 읽을 수 없는 글이면 맡긴 것이 없다고 본다.
    }
    return null;
  }

  private save(current: () => Notice): void {
    if (this.isDone) return;
    const notice = current();
    try {
      if (isBlank(notice)) window.sessionStorage.removeItem(this.key);
      else window.sessionStorage.setItem(this.key, JSON.stringify({ at: Date.now(), data: notice }));
    } catch {
      // 저장소가 꽉 찼거나 막혀도 쓰기는 그대로 된다.
    }
  }
}
