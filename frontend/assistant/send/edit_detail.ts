/** '왜 고쳤나요' 칸에 사진을 받는다. 고르기 · 끌어놓기 · 붙여넣기로 받고, 올리기 전에 브라우저에서 줄여 다시 그린다. */
import { again, alive, dirty, items, onSent, render, root, safeJsonParse, saveAll, screen, sent, status, text } from './edit_save';

interface Limits {
  maxDetail: number;
  maxPhotos: number;
  maxBytes: number;
}

type Reason = 'photo_full' | 'photo_format' | 'photo_empty' | 'photo_source' | 'photo_size' | 'photo_read';
interface Size { width: number; height: number }

const TYPES: Record<string, string> = { 'image/jpeg': 'jpeg', 'image/jpg': 'jpeg', 'image/png': 'png', 'image/webp': 'webp' };
const SOURCE_MAX = 15 * 1024 * 1024; // 원본 상한 — 넘으면 화면이 거절
const LONG_EDGE = 1920;

/** 받을 사진인가 — 꼴(JPEG · PNG · WebP) · 원본 15MB · 개수. 받으면 '' , 아니면 까닭 코드. */
export function admit(meta: Pick<File, 'type' | 'size'>, count: number, limits: Pick<Limits, 'maxPhotos'>): Reason | '' {
  if (count >= (limits.maxPhotos || 5)) return 'photo_full';
  if (!TYPES[String(meta.type || '').toLowerCase()]) return 'photo_format';
  if (!(meta.size > 0)) return 'photo_empty';
  if (meta.size > SOURCE_MAX) return 'photo_source';
  return '';
}

/** 줄인 크기 — 긴 변이 longEdge 를 넘으면 비율대로 줄이고(정수), 아니면 그대로. */
export function fitBox(width: number, height: number, longEdge: number): Size {
  const edge = longEdge || LONG_EDGE;
  const w = Math.max(1, Math.round(width || 1));
  const h = Math.max(1, Math.round(height || 1));
  const scale = Math.min(1, edge / Math.max(w, h));
  return { width: Math.max(1, Math.round(w * scale)), height: Math.max(1, Math.round(h * scale)) };
}

/** 올릴 꼴 — 투명 칸이 있으면 PNG, 아니면 JPEG. */
export function outType(hasAlpha: boolean): string {
  return hasAlpha ? 'image/png' : 'image/jpeg';
}

const REASONS: Record<Reason, string> = {
  photo_full: '사진은 5장까지예요.', photo_format: 'JPEG · PNG · WebP 사진만 돼요(HEIC · GIF · PDF 안 됨).',
  photo_empty: '빈 파일이에요.', photo_source: '원본이 15MB 를 넘어요.', photo_size: '줄여도 5MB 를 넘어요.',
  photo_read: '사진을 열지 못했어요.'
};

const limits = safeJsonParse<Limits>(root?.getAttribute('data-limits'), null) || { maxDetail: 1000, maxPhotos: 5, maxBytes: 5242880 };
const photosOn = root?.getAttribute('data-photos') === '1';

function hasAlpha(ctx: CanvasRenderingContext2D, width: number, height: number): boolean {
  const pixels = ctx.getImageData(0, 0, width, height).data;
  for (let i = 3; i < pixels.length; i += 4) { if (pixels[i]! < 255) return true; }
  return false;
}

async function decode(file: File): Promise<ImageBitmap | HTMLImageElement> {
  if (typeof createImageBitmap === 'function') {
    try { return await createImageBitmap(file, { imageOrientation: 'from-image' }); } catch (err) { /* 아래 길로 */ }
  }
  return new Promise(function (resolve, reject) {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = function () { URL.revokeObjectURL(url); resolve(img); };
    img.onerror = function () { URL.revokeObjectURL(url); reject(new Error('decode')); };
    img.src = url;
  });
}

async function shrink(file: File): Promise<Blob> {
  const picture = await decode(file);
  const size = fitBox(picture.width, picture.height, LONG_EDGE);
  const canvas = document.createElement('canvas');
  canvas.width = size.width;
  canvas.height = size.height;
  const ctx = canvas.getContext('2d')!;
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';  // 기본값('낮음')은 결이 고운 사진에 바둑판 무늬를 만든다
  ctx.drawImage(picture, 0, 0, size.width, size.height);
  const type = outType(TYPES[file.type] !== 'jpeg' && hasAlpha(ctx, size.width, size.height));
  return new Promise(function (resolve, reject) {
    canvas.toBlob(function (blob) { return blob ? resolve(blob) : reject(new Error('encode')); }, type, 0.88);
  });
}

async function addFiles(files: readonly File[]): Promise<void> {
  if (!photosOn) return;
  for (let i = 0; i < files.length; i += 1) {
    const why = admit(files[i]!, alive().length, limits);
    if (why) { status('warning', REASONS[why]); continue; }
    try {
      const blob = await shrink(files[i]!);
      if (blob.size > limits.maxBytes) { status('warning', REASONS.photo_size); continue; }
      items.push({ blob: blob, type: blob.type, url: URL.createObjectURL(blob), noPersonal: false, state: 'ready', seq: null });
    } catch (err) {
      status('warning', REASONS.photo_read);
    }
  }
  render();
  if (sent) saveAll();
}

function onPaste(event: ClipboardEvent): void {
  if (!root.open || !photosOn || !event.clipboardData) return;
  const files: (File | null)[] = [];
  Array.prototype.forEach.call(event.clipboardData.items || [], function (entry: DataTransferItem) {
    if (entry.kind === 'file' && /^image\//.test(entry.type)) files.push(entry.getAsFile());
  });
  if (!files.length) return;  // 글은 글 칸으로(기본 붙여넣기)
  event.preventDefault();
  addFiles(files.filter(Boolean) as File[]);
}

function onToggle(): void {  // 접힌 칸은 높이를 못 잰다 — 펼칠 때 다시 잰다(screen.ts 의 fit)
  if (root.open && text) text.dispatchEvent(new Event('input'));
}

function onTextInput(): void {
  if (again && sent) again.classList.toggle('d-none', !dirty());
}

function acceptDrops(): void {
  const drop = root.querySelector('[data-cs-detail-drop]');
  if (!drop) return;
  drop.addEventListener('dragover', function (event) { event.preventDefault(); drop.classList.add('is-over'); });
  drop.addEventListener('dragleave', function () { drop.classList.remove('is-over'); });
  drop.addEventListener('drop', function (event) {
    event.preventDefault();
    drop.classList.remove('is-over');
    const dropped = (event as DragEvent).dataTransfer;
    addFiles(Array.from((dropped && dropped.files) || []));
  });
}

function acceptPicked(): void {
  const picker = root.querySelector<HTMLInputElement>('[data-cs-detail-file]');
  if (!picker) return;
  picker.addEventListener('change', function () {
    addFiles(Array.from(picker.files || []));
    picker.value = '';
  });
}

/** 자세한 이유 · 사진 칸을 켠다. 칸이 없는 화면에서는 아무것도 하지 않는다. */
export function startDetail(): void {
  if (!root) return;
  acceptDrops();
  acceptPicked();
  document.addEventListener('paste', onPaste);
  root.addEventListener('toggle', onToggle);
  if (text) text.addEventListener('input', onTextInput);
  if (again) again.addEventListener('click', saveAll);
  screen.addEventListener('cs-send:sent', onSent);
}
