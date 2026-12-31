/** 전달한 뒤에도 남는 지금 도면 가운데 어느 제품 것인지 물을 줄을 고른다. */
import { ask } from '../../shell/hub';

interface CurrentFile {
  key?: string;
  filename?: string;
  sheet_id?: string;
}

interface Item {
  ref: string;
  name: string;
  day: string;
}

/** 서버가 준 제품 목록과, 도면마다 이미 정해진 제품. */
export interface LinkView {
  items: Item[];
  files: Record<string, string[] | undefined>;
  /** 제품마다 시공일이 다른 주문. 그 밖의 주문은 남는 도면을 묻지 않는다. */
  split?: boolean;
}

interface Config {
  item_link?: LinkView | null;
  drawing_files?: (CurrentFile | null)[] | null;
}

export interface Linked extends Config {
  item_link: LinkView;
}

export interface Row {
  key: string;
  name: string;
  src: string;
  refs: string[];
}

/** 새 도면이 바꾸는 지금 도면을 아는 칸(drawing_base). */
interface Compare {
  targets(): string[];
}

/** 직원이 창에서 고른 제품. 도면 key 로 적고, 창을 열 때마다 비운다. */
export type Chosen = Map<string, string[]>;

const IMAGE = /\.(jpe?g|png|gif|webp)$/i;

/** 물어야 하는 주문이면 서버가 적어 둔 값, 아니면 null. */
export function linked(): Linked | null {
  const now = JSON.parse(document.getElementById('erp-drawing-workbench-config')?.textContent || '{}') as Config;
  return now.item_link?.split ? now as Linked : null;
}

/** 전달한 뒤에도 남는 지금 도면. 전체 교체와 전달 모드를 고르기 전에는 없다. */
function remaining({ drawing_files: files }: Linked): (CurrentFile & { key: string })[] {
  const mode = document.querySelector<HTMLSelectElement>('#dw-transfer-mode')?.value ?? 'APPEND';
  if (mode === 'REPLACE_ALL' || !mode) return [];
  const gone = mode === 'KEEP' ? [] : ask<Compare>('FomsTransferCompare')?.targets() ?? [];
  return (files ?? []).filter((file): file is CurrentFile & { key: string } => Boolean(file?.key && !gone.includes(file.key)));
}

export function currentRows(now: Linked, chosen: Chosen): Row[] {
  return remaining(now).filter(({ key }) => chosen.has(key) || !now.item_link.files[key]?.length).map(({ key, filename }) => {
    const name = filename || String(key.split('/').pop());
    return { key, name, src: IMAGE.test(name) ? `/api/files/view/${key}` : '', refs: chosen.get(key) ?? [] };
  });
}
