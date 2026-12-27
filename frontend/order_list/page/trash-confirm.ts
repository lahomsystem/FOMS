/** 줄마다 있는 휴지통 단추를 누르면 정말 옮길지 먼저 묻는다. 아니오면 보내지 않는다. */

function onClick(event: Event): void {
  if (!(event.target instanceof Element)) return;
  const question = event.target.closest<HTMLElement>('[data-list-confirm]')?.dataset.listConfirm;
  if (question && !window.confirm(question)) event.preventDefault();
}

/** 주문 목록 화면의 뿌리에 건다. 같은 뿌리에 두 번 불러도 한 번만 걸리고, 화면을 갈아 끼우면 새 뿌리로 다시 부른다. */
export function startTrashConfirm(root: HTMLElement): void {
  root.addEventListener('click', onClick);
}
