/** 목록의 첨부 단추가 여는 창. 분류별로 보고, 크게 보고, 지운다. */
import { setHtml } from '../../shell/html';
import { openBigPhotos, showModal } from '../../shell/shared-scripts';
import { cardsHtml, categoryOf, groupFiles, tabsHtml } from './attachment-cards';
import type { Category, Groups } from './attachment-cards';
import type { Store } from './detail-data';
import { forgetDetail, recordOpener } from './shared-parts';
import type { Attachment } from './shared-parts';

/** 창이 지금 보여 주는 것. */
interface Shown {
  orderId: number;
  groups: Groups;
  active: Category;
}

interface Deleted { success?: boolean; message?: string }

/** 고른 분류가 비었으면 도면, 실측, 시공 차례로 파일이 있는 것을 연다. */
function firstFilled(groups: Groups, wanted: Category): Category {
  const order: Category[] = [wanted, 'drawing', 'measurement', 'construction'];
  return order.find((key) => groups[key].length) ?? wanted;
}

/** 공용 미리보기는 사진과 파일을 가려 연다. 없으면 사진 창으로 바로 연다. */
function openLarge(list: readonly Attachment[], index: number): void {
  const file = list[index];
  if (!file) return;
  const open = recordOpener();
  if (open) {
    open(file, list, index);
  } else if (window.GlobalImageViewer) {
    openBigPhotos([...list], index);
  } else {
    console.error('사진 창을 찾지 못했습니다.');
    window.alert('이미지 뷰어를 불러올 수 없습니다.');
  }
}

async function readFiles(store: Store, orderId: number): Promise<Attachment[]> {
  const kept = store.attachments[orderId];
  if (kept) return kept;
  const response = await fetch(`/api/orders/${orderId}/attachments`);
  const answer = await response.json() as { attachments?: Attachment[] } | null;
  const list = answer?.attachments || [];
  store.attachments[orderId] = list;
  return list;
}

export class AttachmentWindow {
  private shown: Shown = { orderId: 0, groups: groupFiles([]), active: 'measurement' };

  constructor(private readonly root: HTMLElement, private readonly store: Store) {
    // 창 안의 단추는 그릴 때마다 새로 생기므로 바깥 두 칸에서 듣는다.
    this.tabs?.addEventListener('click', (event) => this.pressTab(event));
    this.gallery?.addEventListener('click', (event) => this.pressCard(event));
  }

  private get tabs(): HTMLElement | null {
    return this.root.querySelector('#erp-attachments-category-tabs');
  }

  private get gallery(): HTMLElement | null {
    return this.root.querySelector('#erp-attachments-category-gallery');
  }

  async open(orderId: number, wanted: Category = 'measurement'): Promise<void> {
    try {
      this.shown.orderId = orderId;
      const list = await readFiles(this.store, orderId);
      if (!list.length) {
        window.alert('첨부 파일이 없습니다.');
        return;
      }
      this.shown.groups = groupFiles(list);
      this.show(firstFilled(this.shown.groups, wanted));
      const modal = this.root.querySelector('#erpAttachmentsCategoryModal');
      if (modal) showModal(modal);
    } catch (error) {
      console.error('첨부 파일을 불러오지 못했습니다:', error);
      window.alert('첨부 파일을 불러올 수 없습니다.');
    }
  }

  private show(active: Category): void {
    this.shown.active = active;
    if (this.tabs) setHtml(this.tabs, tabsHtml(this.shown.groups, active));
    if (this.gallery) setHtml(this.gallery, cardsHtml(this.shown.groups, active));
  }

  private pressTab(event: Event): void {
    const tab = (event.target as Element).closest<HTMLElement>('[data-attachment-category]');
    if (tab) this.show(categoryOf(tab.dataset.attachmentCategory));
  }

  private pressCard(event: Event): void {
    const pressed = (event.target as Element).closest<HTMLElement>('[data-attachment-open], [data-attachment-delete]');
    if (!pressed) return;
    const list = this.shown.groups[this.shown.active];
    const { attachmentOpen, attachmentDelete } = pressed.dataset;
    if (attachmentOpen !== undefined) openLarge(list, Number(attachmentOpen));
    else void this.remove(list[Number(attachmentDelete)]?.id);
  }

  private async remove(fileId: Attachment['id']): Promise<void> {
    const { orderId, active } = this.shown;
    if (!orderId || !window.confirm('첨부 파일을 삭제하시겠습니까?')) return;
    try {
      const response = await fetch(`/api/orders/${encodeURIComponent(orderId)}/attachments/${encodeURIComponent(String(fileId))}`, { method: 'DELETE' });
      const answer = await response.json() as Deleted | null;
      if (!response.ok || !answer?.success) {
        window.alert(answer?.message || '첨부 파일 삭제에 실패했습니다.');
        return;
      }
      forgetDetail(orderId, { cache: this.store.attachments, loadGen: this.store.turns, containerPrefix: 'order-detail-content-' });
      await this.open(orderId, active);
    } catch (error) {
      console.error('첨부 파일을 지우지 못했습니다:', error);
      window.alert('첨부 파일 삭제 중 오류가 발생했습니다.');
    }
  }
}
