/** 주문에 사진과 도면을 올리는 공용 스크립트(upload-progress.js)와 사진 칸 준비(as-photo-input.js). */

interface Progress {
  /** 끝난 장수. 올리는 중에는 소수로 온다. */
  done: number;
  total: number;
}

export interface UploadOptions {
  orderId: number | string;
  files: File[];
  /** 없으면 'measurement'. */
  category?: string;
  /** 없으면 주문의 첨부 자리에, 도면이면 도면 자리에 둔다. */
  folder?: string;
  itemIndex?: number | null;
  /** 이 파일들이 딸린 AS 기록. */
  asLogId?: number | string | null;
  /** AS 기록에 도면으로 붙일 때. */
  asKind?: 'drawing' | '';
  /** 보이는 차례. `files` 와 길이가 같아야 한다. */
  sortOrders?: number[] | null;
  /** 최종 도면이 이미 있는데도 올리겠다고 직원이 확인했다. */
  ackDrawingFinal?: boolean;
  /** 우리 서버를 거치지 않고 저장소에 바로 올린다. */
  useDirectUpload?: boolean;
  pngToJpeg?: boolean;
  mobile?: boolean;
  compressConcurrency?: number;
  uploadConcurrency?: number;
  onPrepareProgress?: (progress: Progress) => void;
  onUploadProgress?: (progress: Progress) => void;
  onFileDone?: (progress: Progress) => void;
}

/** 파일 하나의 답. 못 올렸으면 null 이거나 까닭이 들어 있다. */
interface FileResult {
  success?: boolean;
  message?: string;
  error?: unknown;
  [name: string]: unknown;
}

export interface UploadResult {
  /** 올라간 장수. */
  ok: number;
  total: number;
  results: (FileResult | null)[];
  /** 하나도 올리지 않고 그만둔 까닭. */
  error?: string;
}

interface PhotoScripts {
  fomsUploadOrderAttachmentsBatch?: (options: UploadOptions) => Promise<UploadResult>;
  fomsPrepAsPhotoInput?: (input: HTMLInputElement) => void;
}

const scripts = (): PhotoScripts => window as unknown as PhotoScripts;

/** 일부만 올라가도 던지지 않는다. 올리는 스크립트가 실리지 않았으면 아무것도 보내지 않고 null 을 돌려준다. */
export async function uploadPhotos(options: UploadOptions): Promise<UploadResult | null> {
  const upload = scripts().fomsUploadOrderAttachmentsBatch;
  return typeof upload === 'function' ? upload(options) : null;
}

/** 사진 칸을 비우고, 카메라만 열리지 않게 갤러리도 고를 수 있게 한다. */
export function prepPhotoInput(input: HTMLInputElement): void {
  scripts().fomsPrepAsPhotoInput?.(input);
}
