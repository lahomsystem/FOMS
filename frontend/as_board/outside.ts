/** 다른 구역과 공용 스크립트가 내놓은 것을 찾는다. 늦게 실릴 수 있으므로 쓸 때마다 찾는다. */
import { ask } from '../shell/hub';

/** 올리기 전의 사진 차례를 정하는 칸. */
export interface FileOrder {
  setFiles(files: File[]): void;
  addFiles(files: File[]): void;
  getFiles(): File[];
  clear(): void;
}

interface FileOrderMaker {
  mount(box: Element, options: object): FileOrder;
}

export interface UploadProgress {
  done: number;
  total: number;
}

export interface FileDone {
  entry: { originalFile: File };
  result?: { success?: boolean; message?: string };
}

export interface UploadRequest {
  orderId: string;
  files: File[];
  folder: string;
  category: string;
  asLogId: string | number;
  asKind: string;
  sortOrders: number[];
  useDirectUpload: boolean;
  onPrepareProgress?: (progress: UploadProgress) => void;
  onUploadProgress?: (progress: UploadProgress) => void;
  onFileDone?: (done: FileDone) => void;
}

export interface UploadResult {
  ok: number;
  total: number;
}

export interface PushResult {
  success?: boolean;
  cancelled?: boolean;
  files_count?: number;
  error?: string;
  message?: string;
}

export interface MapRequest {
  modalEl: HTMLElement;
  ref: { lat: number; lng: number; address: string };
  target: { lat: number; lng: number; address: string; name: string };
  scoreText: string;
}

interface Shown {
  show(): void;
}

interface Bootstrap {
  Modal: { new (element: Element): Shown };
  Toast: { new (element: Element, options: { delay: number }): Shown };
}

export const fileOrderMaker = (): FileOrderMaker | null => ask('fomsAsAttachmentOrder');

/** 여러 장을 한 번에 올리는 공용 도구. */
export const uploader = (): ((request: UploadRequest) => Promise<UploadResult>) | null => ask('fomsUploadOrderAttachmentsBatch');

/** 사진을 붙일 AS 기록을 마련하는 공용 도구. */
export const anchorMaker = (): ((orderId: string) => Promise<{ asLogId: string | number; nextSort: number }>) | null =>
  ask('fomsEnsureAsUploadAnchor');

/** AS방에 보낼 글을 보여 주고, 확인하면 보내는 창. */
export const pushConfirm = (): ((request: { orderId: string; changeNote?: string }) => Promise<PushResult | undefined>) | null =>
  ask('fomsConfirmAndSendAsPush');

/** 사진을 크게 보여 주는 창. */
export const imageViewer = (): { open(photos: object[], index: number): void } | null => ask('GlobalImageViewer');

export const scheduleMap = (): { open(request: MapRequest): void } | null => ask('FOMS_SCHEDULE_MAP');

/** [사진] [도면] 단추에서 고른 값. 단추를 다루는 공용 스크립트가 없으면 사진(빈 글)이다. */
export function asKindOf(root: Element | null): string {
  return ask<(root: Element | null) => string>('fomsAsKindValue')?.(root) ?? '';
}

export function newModal(element: Element): Shown {
  return new (bootstrap().Modal)(element);
}

/** 부트스트랩이 아직 실리지 않았으면 null 이다. */
export function newToast(element: Element, delay: number): Shown | null {
  const maker = ask<Bootstrap>('bootstrap')?.Toast;
  return maker ? new maker(element, { delay }) : null;
}

function bootstrap(): Bootstrap {
  const found = ask<Bootstrap>('bootstrap');
  if (!found) throw new Error('창을 띄우는 공용 스크립트가 아직 없습니다.');
  return found;
}
