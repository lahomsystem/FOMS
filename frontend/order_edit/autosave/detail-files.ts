/** 주문 상세에 보여 줄 첨부를 서버 답에서 꺼내고, 그림인지와 열어도 되는 주소인지 가린다. */

/** 서버가 준 첨부 하나. 여기서 읽는 칸만 적는다. */
export interface DetailFile {
  id?: number | string | null;
  filename?: string | null;
  file_type?: string | null;
  key?: string | null;
  storage_key?: string | null;
  view_url?: string | null;
  small_url?: string | null;
  thumbnail_view_url?: string | null;
  download_url?: string | null;
  item_index?: number | string | null;
}

/** 첨부 목록을 묻고 받은 답. 목록만 올 때도 있다. */
export type FilesAnswer = DetailFile[] | { success?: boolean; message?: string; attachments?: DetailFile[] | null } | null | undefined;

export type OrderId = number | string;

/** 옛 화면 스크립트가 window 에 걸어 두고 함께 쓰는 것. */
interface OldPage {
  escapeHtml?: (text: unknown) => string;
  safeJsonFetch?: (url: string, fallback: FilesAnswer) => Promise<FilesAnswer>;
  openAttachmentPreviewModal?: (id: number, viewUrl: string, downloadUrl: string, filename: string, fileType: string) => void;
  /** 주문마다 상세를 몇 번째 여는지. */
  __orderDetailLoadGen?: Record<OrderId, unknown>;
  __attachmentsCache?: Record<OrderId, DetailFile[]>;
  __attachmentsCacheAt?: Record<OrderId, number>;
  /** 주문마다, 품목마다 크게 넘겨 볼 그림. */
  __orderDetailImageGroups?: Record<OrderId, DetailFile[][]>;
  __drawingGatewayImageGroups?: Record<string, DetailFile[]>;
  __FOMS_MAIN_ATTACH_STRIP_BOUND?: boolean;
}

/** 화면을 옮기면 옛 스크립트가 값을 새로 걸기도 한다. 따로 담아 두지 말고 쓸 때마다 여기서 읽는다. */
export const page: Window & OldPage = window;

/** 꼭 있어야 하는 것을 꺼낸다. 없으면 옛 화면처럼 그 자리에서 멈춘다. */
export function needed<K extends keyof OldPage>(name: K): NonNullable<OldPage[K]> {
  const found = (page as OldPage)[name];
  if (found === undefined || found === null) throw new ReferenceError(`${name} is not defined`);
  return found;
}

export const escaped = (text: unknown): string => needed('escapeHtml')(text);

export function parseAttachmentsPayload(attachments: FilesAnswer): DetailFile[] {
  if (!attachments) return [];
  if (Array.isArray(attachments)) return attachments;
  if (Array.isArray(attachments.attachments)) return attachments.attachments;
  if (attachments.success !== false && attachments.attachments) return attachments.attachments;
  if (attachments.success === false) {
    console.warn('Attachments API returned error:', attachments.message || 'Unknown error');
  }
  return [];
}

export function orderDetailIsImageFile(file: DetailFile): boolean {
  if ((file.file_type || '').toLowerCase() === 'image') return true;
  return /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/.test(String(file.filename || '').toLowerCase());
}

/** 우리 서버 주소와 http 주소만 그대로 돌려준다. `javascript:` 같은 것은 빈 글이 된다. */
export function sanitizeAttachmentUrl(url: string | null | undefined): string {
  const address = String(url || '').trim();
  if (!address) return '';
  if (address.startsWith('/') || address.startsWith('./') || address.startsWith('../')) return address;
  if (/^https?:\/\//i.test(address)) return address;
  console.warn('Rejected attachment URL scheme:', address);
  return '';
}
