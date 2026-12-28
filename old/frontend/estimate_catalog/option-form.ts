/** 추가 옵션 입력 칸. 저장하면 새 분류를 만들거나, 있던 분류에 넣거나, 고르던 옵션을 고친다. */
import { field, scrollToForm } from './fields';
import { addComma, formatWhileTyping, readWhole } from './numbers';
import { findById, optionCategories, type CatalogOption } from './page-data';
import { renameCategory, saveThenReload, type Editing } from './send';
import { showToast } from './toast';

export const OPTIONS_URL = '/api/wdcalculator/additional-options/categories';

let editing: Editing = { categoryId: null, optionId: null };

function saveOption(categoryId: unknown, option: object): Promise<void> {
  return saveThenReload(`${OPTIONS_URL}/${categoryId}/options`, option);
}

async function changeOption(categoryId: number, categoryName: string, option: object): Promise<void> {
  const category = findById(optionCategories(), categoryId);
  if (!category) {
    showToast('카테고리를 찾을 수 없습니다.', false);
    return;
  }
  if (category.name !== categoryName) {
    if (!(await renameCategory(OPTIONS_URL, categoryId, categoryName))) return;
    category.name = categoryName;
  }
  await saveOption(categoryId, option);
}

function addOption(categoryName: string, option: object): Promise<void> {
  const categoryId = editing.categoryId || optionCategories().find((one) => one.name === categoryName)?.id;
  if (categoryId) return saveOption(categoryId, option);
  return saveThenReload(OPTIONS_URL, { name: categoryName, options: [option] });
}

function submit(event: Event): void {
  event.preventDefault();
  const categoryName = field('additionalOptionCategoryName').value.trim();
  const name = field('additionalOptionName').value.trim();
  const price = readWhole(field('additionalOptionPrice').value);
  // 기본 구성처럼 값이 없는 옵션이 있어 0원은 받는다.
  if (!categoryName || !name || price < 0) {
    showToast('카테고리·옵션명을 입력하고 가격은 0원 이상으로 입력해주세요.', false);
    return;
  }
  const option = { id: editing.optionId || null, name, price };
  void (editing.categoryId && editing.optionId
    ? changeOption(editing.categoryId, categoryName, option)
    : addOption(categoryName, option));
}

function clear(): void {
  (document.getElementById('additionalOptionForm') as HTMLFormElement).reset();
  field('additionalOptionId').value = '';
  field('additionalOptionCategoryId').value = '';
  editing = { categoryId: null, optionId: null };
}

export function fillOptionForm(categoryId: number, optionId: number, categoryName: string, option: CatalogOption): void {
  editing = { categoryId, optionId };
  field('additionalOptionId').value = String(optionId);
  field('additionalOptionCategoryId').value = String(categoryId);
  field('additionalOptionCategoryName').value = categoryName;
  field('additionalOptionName').value = option.name || '';
  field('additionalOptionPrice').value = addComma(option.price) || '0';
  scrollToForm('additionalOptionForm', { block: 'start' });
}

export function startOptionForm(): void {
  formatWhileTyping(field('additionalOptionPrice'));
  field('additionalOptionForm').addEventListener('submit', submit);
  field('resetAdditionalOptionFormBtn').addEventListener('click', clear);
}
