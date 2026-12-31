/**
 * 도면 전달 창의 칸과, 서버가 심어 둔 주문 자료를 읽는다.
 *
 * 셸이 화면을 갈아 끼우면 창도 새로 오므로, 찾은 칸을 들고 있지 않고 쓸 때마다 찾는다.
 */
import { fileKeys, isImage, keepPreviews, previewOf } from './files';

export interface Item {
  ref: string;
  name: string;
  /** 시공일. 제품마다 시공일이 다른 주문에만 있다. */
  day?: string;
}

interface OldFile {
  key?: string;
  filename?: string | null;
  sheet_id?: string | null;
}

/** 서버가 준 제품 목록과, 도면 · 마법사 시트마다 이미 정해진 제품. 제품이 하나뿐인 주문에는 없다. */
interface ItemLink {
  items: Item[];
  files: Record<string, string[] | undefined>;
  sheets?: Record<string, string[] | undefined>;
}

interface Config {
  order_id?: number;
  drawing_status?: string;
  drawing_files?: (OldFile | null)[] | null;
  item_link?: ItemLink | null;
}

/** 그림 한 장. `small` 은 목록에 놓는 작은 그림이다. 그림 파일이 아니면 `isPicture` 가 거짓이다. */
export interface Picture {
  big: string;
  small: string;
  isPicture: boolean;
}

/** 지금 도면 한 장. */
export interface Old extends Picture {
  key: string;
  number: number;
  /** 제품 이름. 제품을 모르면 파일 이름이다. */
  name: string;
  sheetId: string;
  refs: string[];
}

/** 이번에 보내는 도면 한 장. 올린 파일이거나 전달 대기 중인 마법사 시트다. */
export interface Sending extends Picture {
  id: string;
  name: string;
  /** 올린 파일의 차례. 마법사 시트에는 없다. */
  fileIndex?: number;
  sheetId?: string;
  /** 마법사 시트가 아는 제품. */
  refs: string[];
}

/** 전달 모드. 빈 글이면 아직 고르지 않은 것이다. */
export type Mode = '' | 'APPEND' | 'REPLACE' | 'REPLACE_ALL' | 'KEEP';

const configs = new WeakMap<Element, Config>();

function byId<T extends HTMLElement>(id: string): T | null {
  return document.getElementById(id) as T | null;
}

export function config(): Config {
  const source = byId('erp-drawing-workbench-config');
  if (!source) return {};
  const known = configs.get(source);
  if (known) return known;
  const read = JSON.parse(source.textContent || '{}') as Config;
  configs.set(source, read);
  return read;
}

export const transferModal = (): HTMLElement | null => byId('dwTransferModal');

export function inModal<T extends HTMLElement>(selector: string): T | null {
  return transferModal()?.querySelector<T>(selector) ?? null;
}

/** 비교 칸이 들어갈 자리. */
export const root = (): HTMLElement | null => inModal('[data-dc-root]');

export const items = (): Item[] => config().item_link?.items ?? [];

export const itemName = (ref: string): string => items().find((item) => item.ref === ref)?.name ?? '';

export function mode(): Mode {
  return (byId<HTMLSelectElement>('dw-transfer-mode')?.value ?? 'APPEND').toUpperCase() as Mode;
}

export function setMode(next: Mode): void {
  const select = byId<HTMLSelectElement>('dw-transfer-mode');
  if (!select || select.value === next) return;
  select.value = next;
  select.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 지금 도면. key 가 없는 것은 바꿀 수 없지만 번호는 센다. */
export function olds(): Old[] {
  const { drawing_files: files, item_link: link } = config();
  return (files ?? []).flatMap((file, index) => {
    if (!file?.key) return [];
    const { key } = file;
    const fileName = file.filename || String(key.split('/').pop());
    const refs = link?.files[key] ?? [];
    return [{
      key,
      number: index + 1,
      name: refs.map(itemName).filter(Boolean).join(', ') || fileName,
      sheetId: file.sheet_id ?? '',
      refs,
      big: `/api/files/view/${key}`,
      small: `/api/files/thumb/${key}?w=640`,
      isPicture: isImage(fileName),
    }];
  });
}

function sheets(): Sending[] {
  const known = config().item_link?.sheets ?? {};
  const cards = Array.from(transferModal()?.querySelectorAll<HTMLElement>('.dw-pending-card') ?? []);
  return cards.filter((card) => card.querySelector<HTMLInputElement>('.dw-pending-checkbox')?.checked).map((card) => {
    const sheetId = card.dataset.sheetId ?? '';
    const picture = card.querySelector('img');
    const src = picture?.src ?? '';
    return { id: `s:${sheetId}`, name: picture?.alt || '마법사 도면', sheetId, refs: known[sheetId] ?? [], big: src, small: src, isPicture: true };
  });
}

function uploads(): Sending[] {
  const files = Array.from(byId<HTMLInputElement>('dw-transfer-files')?.files ?? []);
  const keys = fileKeys(files);
  keepPreviews(keys);
  return files.map((file, fileIndex) => {
    const key = String(keys[fileIndex]);
    const src = previewOf(key, file);
    return { id: `f:${key}`, name: file.name, fileIndex, refs: [], big: src, small: src, isPicture: isImage(file.name) };
  });
}

/** 이번에 보내는 도면. 서버가 놓는 차례대로 마법사 시트가 앞이다. */
export const sendings = (): Sending[] => [...sheets(), ...uploads()];

/** 전달 대기 시트를 이번 전달에서 뺀다. 손으로 푼 것처럼 알려 다른 칸도 따라 바뀌게 한다. */
export function uncheckSheet(sheetId: string): void {
  transferModal()?.querySelectorAll<HTMLInputElement>('.dw-pending-checkbox').forEach((box) => {
    if (box.value !== sheetId || !box.checked) return;
    box.checked = false;
    box.dispatchEvent(new Event('change', { bubbles: true }));
  });
}
