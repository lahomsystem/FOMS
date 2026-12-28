/** 직원이 고치고 아직 저장하지 않은 칸을 찾는다. */

const NOT_TEXT = /^(checkbox|radio|range|color|file|button|submit|reset|image|hidden)$/;
const CHOICE = /^(checkbox|radio|range|color|file)$/;
const MOST_FIELDS = 50;

let edited: HTMLElement[] = [];

const typeOf = (input: HTMLInputElement): string => String(input.type || 'text').toLowerCase();

/** 글을 치거나 값을 고르는 칸. 커서가 여기에 있으면 직원이 쓰는 중이다. */
export function isTextEntry(target: unknown): target is HTMLElement {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT') return true;
  return target instanceof HTMLInputElement && !NOT_TEXT.test(typeOf(target));
}

/** 폼 밖의 체크 칸은 누르는 즉시 저장하는 단추이므로 고친 칸으로 치지 않는다. */
function countsAsEdit(target: unknown): target is HTMLElement {
  if (target instanceof HTMLInputElement && CHOICE.test(typeOf(target))) return !!target.form;
  return isTextEntry(target);
}

function selectChanged(select: HTMLSelectElement): boolean {
  const options = Array.from(select.options);
  if (select.multiple) return options.some((option) => option.selected !== option.defaultSelected);
  const drawn = options.findIndex((option) => option.defaultSelected);
  return select.selectedIndex !== Math.max(drawn, 0);
}

function inputChanged(input: HTMLInputElement): boolean {
  switch (typeOf(input)) {
    case 'checkbox':
    case 'radio':
      return input.checked !== input.defaultChecked;
    case 'file':
      return !!input.files?.length;
    case 'search':
      // 쳐 둔 찾을 말도 새로 읽으면 사라진다. 닫힌 창 안에 남은 말은 치지 않는다.
      return input.value !== input.defaultValue && input.getClientRects().length > 0;
    default:
      return input.value !== input.defaultValue;
  }
}

/** 서버가 그려 준 값과 다른지 본다. 되돌려 놓았으면 고친 칸이 아니다. */
function stillChanged(field: HTMLElement): boolean {
  if (field.isContentEditable) return true;
  if (field instanceof HTMLSelectElement) return selectChanged(field);
  if (field instanceof HTMLInputElement) return inputChanged(field);
  const area = field as HTMLTextAreaElement;
  return area.value !== area.defaultValue;
}

export function hasUnsavedEdits(): boolean {
  edited = edited.filter((field) => field.isConnected);
  return edited.some(stillChanged);
}

function remember({ target }: Event): void {
  if (countsAsEdit(target) && !edited.includes(target) && edited.length < MOST_FIELDS) edited.push(target);
}

export function watchEdits(): void {
  document.addEventListener('input', remember, true);
  document.addEventListener('change', remember, true);
}
