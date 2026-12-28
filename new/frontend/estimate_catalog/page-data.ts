/** 서버가 화면에 실어 보낸 제품 · 추가 옵션 · 비고 자료. 처음 찾을 때 한 번만 읽는다. */
import { showToast } from './toast';

/** 옛 자료에는 글로 적힌 번호와 번호가 없는 것이 섞여 있다. */
export type Id = number | string | null | undefined;

export interface CatalogProduct {
  id: number;
  name: string;
  category?: string | null;
  brand?: string | null;
  pricing_type: string;
  price_1m?: number | null;
  price_30cm?: number | null;
  price_1cm?: number | null;
  coupon_type?: string | null;
  coupon_value?: number | null;
  quote_rule?: string | null;
  quote_min_mm?: number | null;
}

export interface CatalogOption {
  id?: Id;
  name: string;
  price?: number | null;
}

export interface CatalogCategory {
  id: Id;
  name: string;
  options?: CatalogOption[] | null;
}

function readList<T>(elementId: string): T[] {
  try {
    return JSON.parse(document.getElementById(elementId)?.textContent || '[]') || [];
  } catch (error) {
    console.error(`${elementId} 자료를 읽지 못했습니다`, error);
    showToast('데이터를 불러오는 중 오류가 발생했습니다. 새로고침 후 다시 시도해주세요.', false);
    return [];
  }
}

let productList: CatalogProduct[] | undefined;
let optionList: CatalogCategory[] | undefined;
let noteList: CatalogCategory[] | undefined;

export function products(): CatalogProduct[] {
  return (productList ??= readList<CatalogProduct>('initial-products'));
}

export function optionCategories(): CatalogCategory[] {
  return (optionList ??= readList<CatalogCategory>('initial-categories'));
}

export function noteCategories(): CatalogCategory[] {
  return (noteList ??= readList<CatalogCategory>('initial-notes-categories'));
}

export function setNoteCategories(list: CatalogCategory[]): void {
  noteList = list;
}

/** 글로 적힌 번호도 숫자로 보고 찾는다. */
export function findById<T extends { id?: Id }>(list: readonly T[], id: number): T | undefined {
  return list.find((one) => one && (typeof one.id === 'string' ? parseInt(one.id, 10) : one.id) === id);
}
