import type { Id, Product } from '../base/types';

/** 옛 견적은 제품 번호를 글로 저장하기도 했다. 숫자로 같거나 글로 같은 첫 제품을 찾는다. */
export function findProduct(products: readonly (Product | null)[] | null | undefined, productId: Id | null | undefined): Product | null {
  if (productId == null || productId === '') return null;
  const same = (row: Product | null) =>
    !!row && (Number(row.id) === Number(productId) || String(row.id) === String(productId));
  return (products || []).find(same) || null;
}
