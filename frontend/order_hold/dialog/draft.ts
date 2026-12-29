/** 창을 최신 내용으로 다시 그릴 때, 그사이 직원이 고른 것과 적은 것을 살린다. */

type Field = HTMLInputElement | HTMLSelectElement;

const isTicked = (field: Field): field is HTMLInputElement => field instanceof HTMLInputElement && ['checkbox', 'radio'].includes(field.type);

const keyOf = (field: Field): string => (isTicked(field) ? `${field.name}=${field.value}` : field.id);

const fieldsOf = (box: Element): Field[] => [...box.querySelectorAll<Field>('input, select')];

function firstValue(field: Field): string {
  if (field instanceof HTMLInputElement) return field.defaultValue;
  return ([...field.options].find((option) => option.hasAttribute('selected')) ?? field.options[0])?.value ?? '';
}

/** 처음 그린 값에서 바뀐 칸만 적어 둔다. */
export function takeDraft(box: Element): Map<string, string | boolean> {
  const draft = new Map<string, string | boolean>();
  for (const field of fieldsOf(box)) {
    if (isTicked(field)) {
      if (field.checked !== field.defaultChecked) draft.set(keyOf(field), field.checked);
    } else if (field.value !== firstValue(field)) draft.set(keyOf(field), field.value);
  }
  return draft;
}

export function putDraft(box: Element, draft: ReadonlyMap<string, string | boolean>): void {
  for (const field of fieldsOf(box)) {
    const value = draft.get(keyOf(field));
    if (value === undefined) continue;
    if (isTicked(field)) field.checked = value === true;
    else if (field instanceof HTMLInputElement || [...field.options].some((option) => option.value === value)) field.value = String(value);
  }
}
