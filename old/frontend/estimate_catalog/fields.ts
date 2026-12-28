/** 입력 칸 찾기와, 단추에 적힌 번호 읽기. */
import { showToast } from './toast';

export function field(id: string): HTMLInputElement {
  return document.getElementById(id) as HTMLInputElement;
}

export function scrollToForm(id: string, options: ScrollIntoViewOptions): void {
  document.getElementById(id)!.scrollIntoView({ behavior: 'smooth', ...options });
}

export function onEachClick(selector: string, run: (button: HTMLButtonElement, event: MouseEvent) => void): void {
  document.querySelectorAll<HTMLButtonElement>(selector).forEach((button) => {
    button.addEventListener('click', (event) => run(button, event));
  });
}

/** 번호를 모두 읽는다. 하나라도 없거나 숫자가 아니면 알리고 `null`. 서버는 빈 번호를 `None` 으로 적는다. */
export function readIds(what: '제품' | '옵션', texts: (string | undefined)[]): number[] | null {
  if (texts.some((text) => !text || text === 'None')) {
    showToast(`${what} 정보를 불러올 수 없습니다. 페이지를 새로고침해주세요.`, false);
    return null;
  }
  const ids = texts.map((text) => parseInt(text!, 10));
  if (ids.some(Number.isNaN)) {
    showToast(`${what} 정보가 올바르지 않습니다.`, false);
    return null;
  }
  return ids;
}
