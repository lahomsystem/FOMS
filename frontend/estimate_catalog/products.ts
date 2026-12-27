/** 제품 더하기 · 고치기 · 지우기. */
import { field, onEachClick, readIds, scrollToForm } from './fields';
import { formatWhileTyping } from './numbers';
import { products } from './page-data';
import { clearProductForm, fillProductForm, readProductForm, showPriceFields, showQuoteMin } from './product-form';
import { reloadSoon, saveThenReload, sendDelete } from './send';

const PRODUCTS_URL = '/api/wdcalculator/products';

let editingId: number | null = null;

function saveProduct(event: Event): void {
  event.preventDefault();
  const product = readProductForm(editingId);
  if (product) void saveThenReload(PRODUCTS_URL, product);
}

function editProduct(button: HTMLButtonElement): void {
  const id = parseInt(button.dataset.productId!, 10);
  const product = products().find((one) => one.id === id);
  if (!product) return;
  editingId = id;
  fillProductForm(product);
  scrollToForm('productForm', {});
}

function deleteProduct(button: HTMLButtonElement, event: MouseEvent): void {
  event.preventDefault();
  event.stopPropagation();
  const name = button.closest('tr')?.querySelector('td:nth-child(2) strong')?.textContent || '이 제품';
  if (!confirm(`정말 "${name}" 제품을 삭제하시겠습니까?\n삭제된 제품은 복구할 수 없습니다.`)) return;
  const ids = readIds('제품', [button.dataset.productId]);
  if (!ids) return;
  void sendDelete({
    url: `${PRODUCTS_URL}/${ids[0]}`,
    button,
    done: '제품이 삭제되었습니다.',
    failed: '제품 삭제에 실패했습니다.',
    after: reloadSoon,
  });
}

export function startProducts(): void {
  ['price1m', 'price30cm', 'price1cm'].forEach((id) => formatWhileTyping(field(id)));
  field('pricingType').addEventListener('change', showPriceFields);
  field('productQuoteRule').addEventListener('change', showQuoteMin);
  field('productForm').addEventListener('submit', saveProduct);
  field('resetFormBtn').addEventListener('click', () => {
    clearProductForm();
    editingId = null;
  });
  onEachClick('.edit-product-btn', editProduct);
  onEachClick('.delete-product-btn', deleteProduct);
}
