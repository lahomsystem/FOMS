/** 주문 상세 화면이 함께 쓰는 형. */

export type OrderId = number | string;

/** 서버가 주는 첨부 하나. */
export interface Attachment {
  id?: number | string;
  filename?: string | null;
  file_type?: string | null;
  category?: string | null;
  view_url?: string | null;
  download_url?: string | null;
  thumbnail_view_url?: string | null;
  mid_url?: string | null;
  storage_key?: string | null;
  /** 새 도면으로 바뀐 옛 도면. */
  is_superseded?: boolean;
  /** 도면팀이 마지막으로 전달한 도면의 순번. 아니면 비어 있다. */
  drawing_final_rank?: number | null;
}

/** 도면팀이 전달한 도면 하나. 옛 주문에는 칸이 비어 있거나 통째로 빈 것이 섞여 있다. */
export type DrawingFile = {
  key?: string | null;
  filename?: string | null;
  view_url?: string | null;
  download_url?: string | null;
} | null;

/** 영어로 저장된 값을 화면에 보일 우리말로 바꾸는 표. */
export type Labels = Record<string, string>;

export type AttachmentsByOrder = Record<OrderId, Attachment[]>;

/** 사진을 크게 보는 공통 창에 넘기는 것. */
export interface ViewerFile {
  view_url?: string | null;
  download_url?: string | null;
  filename?: string | null;
  file_type?: string | null;
  key?: string;
}

/** 사진을 크게 보는 공통 창. `ask('GlobalImageViewer')` 로 찾는다. */
export interface ImageViewer {
  open(files: ViewerFile[], index: number): void;
}
