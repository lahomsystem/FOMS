/** 추가 옵션 목록의 수정 · 삭제 단추. */
import { onEachClick, readIds } from './fields';
import { fillOptionForm, OPTIONS_URL, startOptionForm } from './option-form';
import { optionCategories } from './page-data';
import { reloadSoon, sendDelete } from './send';
import { showToast } from './toast';

function readOptionIds({ dataset }: HTMLButtonElement, event: MouseEvent): number[] | null {
  event.preventDefault();
  event.stopPropagation();
  return readIds('옵션', [dataset.categoryId, dataset.optionId]);
}

function editOption(button: HTMLButtonElement, event: MouseEvent): void {
  const ids = readOptionIds(button, event);
  if (!ids) return;
  const [categoryId, optionId] = ids as [number, number];
  const category = optionCategories().find((one) => one?.id === categoryId);
  if (!category) return showToast('카테고리를 찾을 수 없습니다.', false);
  if (!Array.isArray(category.options)) return showToast('옵션 목록을 찾을 수 없습니다.', false);
  const option = category.options.find((one) => one?.id === optionId);
  if (!option) return showToast('옵션을 찾을 수 없습니다.', false);
  fillOptionForm(categoryId, optionId, button.dataset.categoryName || category.name, option);
}

function deleteOption(button: HTMLButtonElement, event: MouseEvent): void {
  const ids = readOptionIds(button, event);
  if (!ids) return;
  const row = button.closest('tr');
  const categoryName = row?.querySelector('td:nth-child(2) strong')?.textContent;
  const name = row?.querySelector('td:nth-child(3)')?.textContent;
  const target = categoryName && name ? `"${categoryName} > ${name}"` : '이';
  if (!confirm(`정말 ${target} 옵션을 삭제하시겠습니까?\n삭제된 옵션은 복구할 수 없습니다.`)) return;
  void sendDelete({
    url: `${OPTIONS_URL}/${ids[0]}/options/${ids[1]}`,
    button,
    done: '옵션이 삭제되었습니다.',
    failed: '옵션 삭제에 실패했습니다.',
    after: reloadSoon,
  });
}

export function startOptions(): void {
  startOptionForm();
  onEachClick('.edit-additional-option-btn', editOption);
  onEachClick('.delete-additional-option-btn', deleteOption);
}
