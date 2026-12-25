/**
 * 전달 창에서 어느 제품 도면인지 물을 줄을 고른다.
 *
 * 올린 파일은 늘 한 줄씩이고, 전달한 뒤에도 남는 지금 도면은 제품이 정해지지 않은 것만 묻는다.
 */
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
}

interface Config {
  item_link?: LinkView | null;
  drawing_files?: (CurrentFile | null)[] | null;
  drawing_status?: string;
}

export interface Linked extends Config {
  item_link: LinkView;
}

/** `id` 는 올린 파일이면 `u:` 와 파일 열쇠, 지금 도면이면 `c:` 와 도면 key 다. */
export interface Row {
  id: string;
  name: string;
  src: string;
  refs: string[];
  /** 바꾸는 도면의 제품을 이어받아 묻지 않는 줄. */
  auto?: boolean;
  /** 올린 파일의 차례. 지금 도면에는 없다. */
  index?: number;
}

interface FixPicks {
  fileKeys(files: File[]): string[];
}

interface WorkbenchFix {
  active(): boolean;
  picked(): string[];
}

/** 직원이 창에서 고른 것. 창을 열 때마다 비운다. */
export interface Choices {
  /** 줄마다 직원이 고른 제품. */
  chosen: Map<string, string[]>;
  /** '다른 제품이면 바꾸기' 를 누른 줄. */
  opened: Set<string>;
}

const IMAGE = /\.(jpe?g|png|gif|webp)$/i;

/** 올린 파일마다 미리 보기 주소. */
const urls = new Map<string, string>();

function byId<T extends HTMLElement>(id: string): T | null {
  return document.getElementById(id) as T | null;
}

function config(): Config {
  try {
    return (JSON.parse(byId('erp-drawing-workbench-config')?.textContent || '{}') || {}) as Config;
  } catch {
    return {};
  }
}

const fixPicks = (): FixPicks | null => ask<FixPicks>('FomsFixPicks');

/** 물어야 하는 주문이면 서버가 적어 둔 값, 아니면 null. */
export function linked(): Linked | null {
  const now = config();
  return now.item_link && fixPicks() ? now as Linked : null;
}

/** 보내는 방식. 빈 글이면 아직 고르지 않은 것이다. */
export function mode(): string {
  const select = byId<HTMLSelectElement>('dw-transfer-mode');
  return select ? String(select.value).toUpperCase() : 'APPEND';
}

function uploads(): File[] {
  const files = byId<HTMLInputElement>('dw-transfer-files')?.files;
  return mode() === 'KEEP' || !files ? [] : Array.from(files);
}

function checked(selector: string): string[] {
  return Array.from(document.querySelectorAll<HTMLInputElement>(selector), (box) => box.value);
}

/** 생산 · 시공 단계에서 파일마다 고른 '바꿀 도면'. 그 밖의 단계에서는 null 이다. */
function pickedTargets(): string[] | null {
  const fix = ask<WorkbenchFix>('FomsWorkbenchFix');
  return fix?.active() ? fix.picked() : null;
}

function targets(): string[] {
  return mode() === 'REPLACE' ? checked('#dw-transfer-target-cards .drawing-target-checkbox:checked') : [];
}

type Kept = CurrentFile & { key: string };

/** 보낸 뒤에도 남는 지금 도면. */
function remaining(now: Linked): Kept[] {
  const files = (now.drawing_files ?? []).filter((file): file is Kept => Boolean(file?.key));
  const how = mode();
  if (how === 'KEEP') return files;
  if (how === 'REPLACE_ALL' || !how) return [];
  const sheets = checked('#dw-transfer-pending-cards .dw-pending-checkbox:checked');
  const picks = pickedTargets();
  // 도면이 한 장뿐인 주문의 수정본은 그 장을 바꾼다.
  if (!picks && how === 'APPEND' && now.drawing_status === 'RETURNED' && files.length === 1) return [];
  const gone = targets().concat(picks ?? []);
  return files.filter((file) => !gone.includes(file.key) && !(file.sheet_id && sheets.includes(file.sheet_id)));
}

/** 바꾸는 도면의 제품. 하나로 정해지지 않으면 빈 목록이라 직원에게 묻는다. */
function inherited(view: LinkView, index: number): string[] {
  const picks = pickedTargets();
  const replaced = picks ? [picks[index]] : targets();
  const refs = new Set(replaced.flatMap((key) => view.files[String(key)] ?? []));
  return refs.size === 1 ? [...refs] : [];
}

function previewOf(key: string, file: File): string {
  if (!urls.has(key) && IMAGE.test(file.name)) urls.set(key, URL.createObjectURL(file));
  return urls.get(key) ?? '';
}

export function uploadRows(view: LinkView, { chosen, opened }: Choices): Row[] {
  const files = uploads();
  const keys = fixPicks()?.fileKeys(files) ?? [];
  return files.map((file, index) => {
    const key = String(keys[index]);
    const id = `u:${key}`;
    const usual = inherited(view, index);
    const mine = chosen.get(id);
    return { id, name: file.name, src: previewOf(key, file), refs: mine ?? usual, auto: !mine && usual.length === 1 && !opened.has(id), index };
  });
}

export function currentRows(now: Linked, { chosen }: Choices): Row[] {
  return remaining(now).filter(({ key }) => chosen.has(`c:${key}`) || !now.item_link.files[key]?.length).map(({ key, filename }) => {
    const name = filename || String(key.split('/').pop());
    return { id: `c:${key}`, name, src: IMAGE.test(name) ? `/api/files/view/${key}` : '', refs: chosen.get(`c:${key}`) ?? [] };
  });
}

/** 뺀 파일의 미리 보기를 놓아준다. '기존 유지' 에서는 파일 칸이 숨기만 하므로 그대로 둔다. */
export function forgetPreviews(rows: Row[]): void {
  if (mode() === 'KEEP') return;
  [...urls].filter(([key]) => !rows.some((row) => row.id === `u:${key}`)).forEach(([key, url]) => {
    URL.revokeObjectURL(url);
    urls.delete(key);
  });
}
