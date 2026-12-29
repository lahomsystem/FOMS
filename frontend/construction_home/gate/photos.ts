/** 시공 전 · 시공 후 사진을 올리고 증빙에 넣는다. */

import { Refused } from '../../shell/api';
import { uploadPhotos } from '../../shell/bridges/photos';
import type { UploadOptions } from '../../shell/bridges/photos';
import { ask } from '../../shell/hub';
import { photoBox, pickedProduct } from './products';
import { errorText, registerEvidence } from './save';
import { applyEvidence, SHEET, showError } from './state';
import { addThumb, finishThumb } from './thumbs';

/** 안드로이드에서는 사진이 아닌 형식을 하나 섞어야 삼성 갤러리에서 만든 앨범까지 고를 수 있다. */
const ALBUM_ACCEPT = /Android/i.test(navigator.userAgent || '') ? 'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*';
/** 주문 화면에서 올리는 사진과 같은 품질. */
const QUALITY = 0.8;
const NOT_READY = '사진을 올릴 준비가 안 됐습니다. 화면을 새로 고친 뒤 다시 올려 주세요.';
const FAILED = '사진 업로드에 실패했습니다. 다시 시도하세요.';

/** 공용 올리기가 한 장을 끝낼 때마다 알려 주는 것 가운데 여기서 보는 칸. */
interface FileDone {
  entry?: { originalFile?: File } | null;
  result?: { success?: boolean; attachment?: { id?: number | string } | null; message?: unknown; error?: unknown } | null;
}

export function prepareAlbumInputs(sheet: HTMLElement): void {
  sheet.querySelectorAll('[data-foms-cgate-album]').forEach((input) => input.setAttribute('accept', ALBUM_ACCEPT));
}

function isVideo(file: File): boolean {
  return /^video\//.test(file.type || '') || /\.(mp4|mov|avi|mkv|webm)$/i.test(file.name || '');
}

function directUploadOn(): boolean {
  return document.getElementById('foms-construction-config')?.getAttribute('data-foms-direct-upload') === 'true';
}

function previewUrl(file: File): string {
  try {
    return URL.createObjectURL(file);
  } catch {
    return ''; // 미리보기를 못 만들어도 사진은 올린다.
  }
}

/** 한 번에 고른 사진 묶음. 올라온 차례로 하나씩 증빙에 넣는다. 한 주문의 기록을 한꺼번에 고치면 서로 덮어쓴다. */
class PhotoBatch {
  private readonly tiles: (HTMLElement | null)[];
  private readonly settled: boolean[];
  private queue: Promise<void> = Promise.resolve();

  constructor(
    private readonly sheet: HTMLElement, private readonly orderId: string, private readonly kind: string, private readonly files: File[],
    private readonly product: string,
  ) {
    const thumbs = photoBox(sheet, kind, product);
    this.tiles = files.map((file) => thumbs && addThumb(thumbs, kind, { video: isVideo(file), src: previewUrl(file), full: '', name: file.name, attId: '' }));
    this.settled = files.map(() => false);
  }

  /** 실패한 사진은 미리 붙여 둔 그림만 뺀다. 나머지는 그대로 올라간다. */
  private fail(index: number, error: unknown): void {
    this.settled[index] = true;
    this.tiles[index]?.remove();
    showError(this.sheet, errorText(error, FAILED));
  }

  private async register(index: number, result: NonNullable<FileDone['result']>): Promise<void> {
    const id = result.success ? result.attachment?.id : undefined;
    if (!id) throw new Refused(String(result.message || result.error || ''), 0);
    const evidence = await registerEvidence(this.orderId, this.kind, id, this.product);
    const tile = this.tiles[index];
    if (tile) finishThumb(tile, String(id));
    applyEvidence(this.sheet, evidence);
  }

  readonly onFileDone = (info: unknown): void => {
    const { entry, result } = info as FileDone;
    const index = this.files.findIndex((file) => file === entry?.originalFile);
    if (index < 0) return;
    this.settled[index] = true;
    this.queue = this.queue
      .then(() => this.register(index, result ?? {}))
      .catch((error: unknown) => this.fail(index, error));
  };

  /** 올리기가 통째로 멈췄으면 아직 답이 없는 사진을 모두 실패로 본다. */
  failRest(error: unknown): void {
    this.settled.forEach((done, index) => { if (!done) this.fail(index, error); });
  }
}

async function addPhotos(sheet: HTMLElement, kind: string, files: File[], product: string): Promise<void> {
  const orderId = sheet.getAttribute('data-order-id');
  if (!orderId || !files.length) return;
  showError(sheet, '');
  if (typeof ask('fomsUploadOrderAttachmentsBatch') !== 'function') {
    showError(sheet, NOT_READY);
    return;
  }
  const batch = new PhotoBatch(sheet, orderId, kind, files, product);
  const options: UploadOptions & { quality: number } = {
    orderId,
    files,
    folder: `orders/${orderId}/construction`,
    category: 'construction',
    quality: QUALITY,
    useDirectUpload: directUploadOn(),
    onFileDone: batch.onFileDone,
  };
  try {
    await uploadPhotos(options);
  } catch (error) {
    batch.failRest(error);
  }
}

/** 사진을 고르면 바로 올린다. 같은 사진을 다시 골라도 알아차리도록 칸을 비운다. */
export function onPhotoPicked(event: Event): void {
  const input = (event.target as Element).closest<HTMLInputElement>('[data-foms-cgate-input]');
  const sheet = input?.closest<HTMLElement>(SHEET);
  if (!input || !sheet) return;
  void addPhotos(sheet, input.getAttribute('data-foms-cgate-input') ?? '', Array.from(input.files ?? []), pickedProduct(sheet, input));
  input.value = '';
}
