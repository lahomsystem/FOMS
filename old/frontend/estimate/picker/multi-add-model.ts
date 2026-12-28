/** 여러 개 고르기 창에 늘어놓을 것. 서버가 화면에 실어 둔 단가표에서 만든다. */
import { formatNumber } from '../base/numbers';
import { type ChoiceCategory, noteCategories, optionCategories } from '../state';

export type Mode = 'options' | 'notes';

/** 골라 담은 것 하나. 옵션의 `value` 는 고르기 칸의 값과 같은 꼴이고, 비고의 `value` 는 비고 글이다. */
export interface Picked {
  value: string;
  name?: string;
  price?: number;
}

export interface Item {
  label: string;
  meta: string;
  picked: Picked;
}

export interface ItemGroup {
  label: string | null | undefined;
  items: Item[];
}

type Option = NonNullable<ChoiceCategory['options']>[number];

function groupsOf(categories: ChoiceCategory[], itemOf: (category: ChoiceCategory, option: Option) => Item | null): ItemGroup[] {
  return categories.flatMap((category) => {
    if (!Array.isArray(category?.options)) return [];
    const items = category.options.flatMap((option) => itemOf(category, option) ?? []);
    return items.length ? [{ label: category.name, items }] : [];
  });
}

export function optionGroups(): ItemGroup[] {
  return groupsOf(optionCategories(), (category, option) => {
    if (!option?.name || option.price === undefined) return null;
    return {
      label: option.name,
      meta: `${formatNumber(Number(option.price))}원`,
      picked: {
        value: `${category.name}|${option.name}|${option.price}`,
        name: `${category.name} > ${option.name}`,
        price: Math.max(0, parseFloat(String(option.price)) || 0),
      },
    };
  });
}

export function noteGroups(): ItemGroup[] {
  return groupsOf(noteCategories(), (category, option) =>
    option?.name ? { label: option.name, meta: '', picked: { value: `${category.name} > ${option.name}` } } : null);
}
