/** 계산기 화면이 함께 쓰는 값. 화면을 열 때마다 모듈이 새로 실려 처음 값으로 돌아간다. */
import type { EstimateItem, Id, Product } from './base/types';

/** 추가 옵션이나 비고의 묶음. 비고에는 값이 없다. */
export interface ChoiceCategory {
  id?: Id;
  name?: string | null;
  options?: { id?: Id; name?: string | null; price?: number | string | null }[] | null;
}

type ProductsListener = (products: Product[]) => void;

const estimates: EstimateItem[] = [];
const productsListeners: ProductsListener[] = [];
let products: Product[] = [];
let editingEstimateId: string | null = null;
let databaseEstimateId: Id | null = null;
let loadingEstimate = false;

/** 늘 같은 배열이다. 받은 쪽이 바로 넣고 빼도 화면 전체에 보인다. */
export function getEstimates(): EstimateItem[] {
  return estimates;
}

export function setEstimates(next: readonly EstimateItem[]): void {
  // 지금 배열을 그대로 넘기기도 하므로 비우기 전에 옮겨 담는다.
  estimates.splice(0, estimates.length, ...next);
}

export function getProducts(): Product[] {
  return products;
}

export function setProducts(next: Product[]): void {
  products = next;
  for (const listener of productsListeners) {
    // 받는 쪽이 넘어져도 제품 고르기 칸은 이어서 채워져야 한다.
    try {
      listener(products);
    } catch (error) {
      console.error('제품 목록에 맞춰 화면을 다시 채우지 못했습니다:', error);
    }
  }
}

/** 제품 목록이 새로 들어올 때마다 부른다. */
export function onProductsChange(listener: ProductsListener): void {
  productsListeners.push(listener);
}

/** 목록에서 골라 고치고 있는 견적. 새로 적는 중이면 null 이다. */
export function getEditingEstimateId(): string | null {
  return editingEstimateId;
}

export function setEditingEstimateId(id: string | null): void {
  editingEstimateId = id;
}

/** 서버에 저장된 견적을 열었을 때 그 번호. 저장하면 이 견적을 고친다. */
export function getDatabaseEstimateId(): Id | null {
  return databaseEstimateId;
}

export function setDatabaseEstimateId(id: Id | null): void {
  databaseEstimateId = id;
}

/** 견적을 입력 칸에 옮겨 적는 중인지. 그동안 누른 것은 받지 않는다. */
export function isLoadingEstimate(): boolean {
  return loadingEstimate;
}

export function setLoadingEstimate(loading: boolean): void {
  loadingEstimate = loading;
}

/** 서버가 화면에 실어 둔 추가 옵션. */
export function optionCategories(): ChoiceCategory[] {
  return choicesFromPage('optionCategories');
}

/** 서버가 화면에 실어 둔 비고. */
export function noteCategories(): ChoiceCategory[] {
  return choicesFromPage('noteCategories');
}

function choicesFromPage(name: 'optionCategories' | 'noteCategories'): ChoiceCategory[] {
  const text = document.querySelector<HTMLElement>('.wdcalculator-container')?.dataset[name];
  return text ? (JSON.parse(text) as ChoiceCategory[]) : [];
}
