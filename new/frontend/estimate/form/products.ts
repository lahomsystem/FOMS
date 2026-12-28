/** 제품 목록 받아 오기. */

import type { Product } from '../base/types';
import { setProducts } from '../state';
import { baseRows } from './base-row-read';
import { ensureBaseRows, updateProductOptions } from './base-rows';

interface ProductsAnswer {
  success?: boolean;
  products?: Product[] | null;
}

function showProducts(products: Product[]): void {
  setProducts(products);
  updateProductOptions();
  if (!baseRows().length) ensureBaseRows();
}

/** 받은 목록을 돌려준다. 받지 못하면 null 이고 화면은 그대로 둔다. */
export async function loadProducts(): Promise<Product[] | null> {
  try {
    const response = await fetch('/api/wdcalculator/products');
    const answer = await response.json() as ProductsAnswer;
    // 거절당하면 제품 고르기 칸이 빈 채로 남아 직원이 바로 알 수 있으므로 따로 알리지 않는다.
    if (!answer.success) return null;
    const products = Array.isArray(answer.products) ? answer.products : [];
    showProducts(products);
    return products;
  } catch (error) {
    console.error('Error loading products:', error);
    return null;
  }
}
