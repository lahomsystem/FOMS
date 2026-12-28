/** 끝난 집에 사진을 더 올린다. 이미 올라온 사진은 그대로 두고 뒤에 붙인다. */
import { announceChange } from './screen-life';
import { toast } from '../../shell/shared-scripts';
import { state } from './state';
import type { ViewerOrder } from './types';

/** 이 가짜 형식이 있어야 안드로이드에서 삼성 갤러리의 앨범이 보인다. */
const ANDROID_GALLERY = ',application/x-foms-gallery';

/** 갤러리에서 고르게 한다. data-foms-no-capture 가 없으면 폰에서 카메라만 열린다. */
export function pickPhotos(order: ViewerOrder | null, onDone: () => void): void {
  if (!order || typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return;
  const input = document.createElement('input');
  input.type = 'file';
  input.multiple = true;
  input.accept = `image/*,video/*${/android/i.test(navigator.userAgent || '') ? ANDROID_GALLERY : ''}`;
  input.setAttribute('data-foms-no-capture', '');
  input.hidden = true;
  document.body.appendChild(input);
  input.addEventListener('change', () => {
    const files = Array.from(input.files || []);
    input.remove();
    if (files.length) void upload(order.id, files, onDone);
  });
  input.click();
}

async function upload(orderId: number, files: File[], onDone: () => void): Promise<void> {
  const buttons = document.querySelectorAll<HTMLButtonElement>(`[data-viewer-upload], [data-cmp-upload="${orderId}"]`);
  buttons.forEach((button) => { button.disabled = true; });
  toast(`사진 ${files.length}장을 올리는 중입니다`);
  const saved = await send(orderId, files);
  if (saved !== null) onDone();
  if (saved) await announceChange();
  buttons.forEach((button) => { button.disabled = false; });
}

/** 올라간 장수. 올리다가 오류가 나면 null. */
async function send(orderId: number, files: File[]): Promise<number | null> {
  try {
    const result = await window.fomsUploadOrderAttachmentsBatch?.({
      orderId,
      files,
      folder: `orders/${orderId}/attachments`,
      category: 'construction',
      useDirectUpload: state.directUpload,
    });
    const saved = result?.ok || 0;
    toast(saved === files.length
      ? `사진 ${saved}장을 더 올렸습니다`
      : `사진 ${files.length}장 가운데 ${saved}장만 올라갔습니다`);
    return saved;
  } catch (error) {
    console.error('completion photo upload error', error);
    toast('사진을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.');
    return null;
  }
}
