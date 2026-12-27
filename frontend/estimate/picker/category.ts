/**
 * 제품 · 옵션 · 비고 고르기 칸을 분류별로 펼쳐 고르는 창으로 바꾼다.
 * 원래 `<select>` 는 값과 알림의 주인으로 남기고 숨기기만 한다. 그래야 입력 칸 코드가 그대로 움직인다.
 */
import { element } from './shell';
import { openPanel } from './category-panel';

const ENHANCED = 'data-wd-cat-enhanced';
const TARGETS = 'select.base-product-select, select.category-option-select, select.note-select';
const TITLES: readonly (readonly [string, string])[] = [
  ['base-product-select', '제품 선택'],
  ['category-option-select', '카테고리 > 옵션 선택'],
  ['note-select', '비고 선택'],
];

function currentOption(select: HTMLSelectElement): HTMLOptionElement | null {
  return select.selectedIndex < 0 ? null : (select.options[select.selectedIndex] ?? null);
}

function labelText(select: HTMLSelectElement): string {
  const option = currentOption(select);
  if (!option || option.value === '') return select.options[0]?.textContent || '선택하세요';
  const parent = option.parentNode as HTMLOptGroupElement | null;
  if (parent?.tagName === 'OPTGROUP' && parent.label) return `${parent.label} > ${option.textContent || ''}`;
  return option.textContent || '';
}

function updateTrigger(select: HTMLSelectElement, trigger: HTMLElement): void {
  const option = currentOption(select);
  const label = trigger.querySelector('.wd-cat-trigger__label');
  if (label) label.textContent = labelText(select);
  trigger.classList.toggle('wd-cat-trigger--placeholder', !(option && option.value !== ''));
}

/** 직접 입력으로 바꿔 칸이 숨으면 단추도 함께 숨긴다. */
function mirrorVisibility(select: HTMLSelectElement, trigger: HTMLElement): void {
  const hidden = select.classList.contains('d-none') || select.style.display === 'none';
  trigger.style.display = hidden ? 'none' : '';
}

function createTrigger(select: HTMLSelectElement): HTMLButtonElement {
  const trigger = element('button', 'wd-cat-trigger');
  trigger.type = 'button';
  trigger.setAttribute('data-wd-cat-title', TITLES.find(([name]) => select.classList.contains(name))?.[1] ?? '선택');
  trigger.append(element('span', 'wd-cat-trigger__label'), element('span', 'wd-cat-trigger__caret', '▾'));
  return trigger;
}

function attachTrigger(select: HTMLSelectElement): void {
  const trigger = createTrigger(select);
  select.parentNode!.insertBefore(trigger, select);
  const update = () => updateTrigger(select, trigger);
  trigger.addEventListener('click', (event) => {
    event.preventDefault();
    openPanel(select, trigger, update);
  });
  select.addEventListener('change', update);
  update();
  mirrorVisibility(select, trigger);
  new MutationObserver(() => mirrorVisibility(select, trigger))
    .observe(select, { attributes: true, attributeFilter: ['style', 'class'] });
}

function enhance(select: HTMLSelectElement): void {
  if (select.getAttribute(ENHANCED) === '1') return;
  try {
    select.setAttribute(ENHANCED, '1');
    select.classList.add('wd-cat-src');
    attachTrigger(select);
  } catch (error) {
    // 단추를 못 붙여도 원래 칸으로는 고를 수 있어야 한다.
    select.classList.remove('wd-cat-src');
    console.error('[wd-cat-picker] 고르기 단추를 붙이지 못해 원래 칸을 보입니다', error);
  }
}

function enhanceAll(scope: ParentNode): void {
  scope.querySelectorAll<HTMLSelectElement>(TARGETS).forEach(enhance);
}

function enhanceAdded(node: Node): void {
  if (node.nodeType !== 1) return;
  const added = node as Element;
  if (added.matches(TARGETS)) enhance(added as HTMLSelectElement);
  enhanceAll(added);
}

/** 줄은 화면을 연 뒤에도 새로 생기므로 본문을 지켜보다가 그때 붙인다. */
export function startCategoryPicker(): void {
  enhanceAll(document);
  new MutationObserver((mutations) => {
    mutations.forEach((mutation) => mutation.addedNodes.forEach(enhanceAdded));
  }).observe(document.body, { childList: true, subtree: true });
}
