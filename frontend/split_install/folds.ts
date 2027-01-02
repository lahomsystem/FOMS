/** 접어 둔 도면과 사진을 펴고 접는다. 단추는 `data-spl-more="상자 id"` 와 접었을 때 · 폈을 때의 글을 갖는다. */

/** 접는 상자 안의 도면을 보고 있었으면 맨 앞 도면으로 돌아간다. */
function leaveFolded(box: HTMLElement): void {
  if (box.querySelector('.is-active')) box.parentElement?.querySelector<HTMLElement>('button')?.click();
}

function toggle(button: HTMLElement): void {
  const box = document.getElementById(button.dataset.splMore ?? '');
  if (!box) return;
  box.hidden = !box.hidden;
  button.setAttribute('aria-expanded', String(!box.hidden));
  button.textContent = (box.hidden ? button.dataset.splOpen : button.dataset.splClose) ?? '';
  if (box.hidden) leaveFolded(box);
}

export function startFolds(): void {
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-spl-more]') : null;
    if (button) toggle(button);
  });
}
