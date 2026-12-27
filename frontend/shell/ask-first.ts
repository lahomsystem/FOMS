/** 되돌리기 어려운 단추를 누르면 보내기 전에 한 번 더 묻는다. */

function onClick(event: Event): void {
  if (!(event.target instanceof Element)) return;
  const question = event.target.closest<HTMLElement>('[data-ask-first]')?.dataset.askFirst;
  if (question && !window.confirm(question)) event.preventDefault();
}

/**
 * `data-ask-first` 에 물을 글이 적힌 단추를 맡는다. 아니라고 하면 보내지 않는다.
 *
 * 화면에는 `type="button"` 으로 그린다. 그래야 이 파일이 실리기 전에 눌러도 묻지 않고 보내는 일이 없다. 물을 준비가 되면 보내는 단추로 바꾼다.
 */
export function askFirst(root: HTMLElement): void {
  root.addEventListener('click', onClick);
  root.querySelectorAll<HTMLButtonElement>('button[data-ask-first]').forEach((button) => { button.type = 'submit'; });
}
