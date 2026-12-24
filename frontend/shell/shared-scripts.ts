/** 다른 공용 스크립트가 window 에 올려 둔 것들. 여기서는 읽기만 한다. */

interface BigPhoto {
  view_url?: string;
  filename?: string;
  key?: string;
}

interface UploadRequest {
  orderId: number;
  files: File[];
  folder: string;
  category: string;
  useDirectUpload: boolean;
}

interface Modal {
  show(): void;
  hide(): void;
}

declare global {
  interface Window {
    fomsShowToast?: (text: string) => void;
    fomsUploadOrderAttachmentsBatch?: (request: UploadRequest) => Promise<{ ok?: number } | undefined>;
    GlobalImageViewer?: { open?: (photos: BigPhoto[], index: number) => void; close(): void };
    bootstrap?: {
      Modal?: {
        new (element: Element): Modal;
        getInstance(element: Element): Modal | null;
        getOrCreateInstance?: (element: Element) => Modal;
      };
    };
  }
}

export function toast(text: string): void {
  if (typeof window.fomsShowToast === 'function') window.fomsShowToast(text);
  else window.alert(text);
}

/** 확대할 수 있는 공통 사진 창을 사진 창 위에 띄운다. */
export function openBigPhotos(photos: BigPhoto[], index: number): void {
  window.GlobalImageViewer?.open?.(photos, index);
}

export function isBigPhotoOpen(): boolean {
  return Boolean(window.GlobalImageViewer && document.querySelector('#global-image-viewer[aria-hidden="false"]'));
}

export function closeBigPhoto(): void {
  window.GlobalImageViewer?.close();
}

export function showModal(element: Element): void {
  const Modal = window.bootstrap?.Modal;
  if (!Modal) return;
  const modal = Modal.getOrCreateInstance ? Modal.getOrCreateInstance(element) : new Modal(element);
  modal.show();
}

export function hideModal(element: Element): void {
  window.bootstrap?.Modal?.getInstance(element)?.hide();
}
