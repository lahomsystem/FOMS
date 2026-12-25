/** 되돌리기 어려운 단추를 누르면 한 번 더 묻고 양식을 보낸다. */

/**
 * `data-confirm` 에 물을 글이 적힌 단추를 맡는다.
 *
 * 단추는 `type="button"` 이어야 한다. 그래야 이 파일이 실리기 전에 눌러도 묻지 않고 보내는 일이 없다.
 */
export function askBeforeSubmit(root: ParentNode): void {
  root.querySelectorAll<HTMLButtonElement>('button[data-confirm]').forEach((button) => {
    button.addEventListener('click', () => {
      if (button.form && window.confirm(button.dataset.confirm)) send(button.form);
    });
  });
}

/** 사파리 15 까지는 `requestSubmit` 이 없어, 보내는 단추를 잠깐 넣어 누른다. */
function send(form: HTMLFormElement): void {
  if (typeof form.requestSubmit === 'function') {
    form.requestSubmit();
    return;
  }
  const button = document.createElement('button');
  button.type = 'submit';
  button.hidden = true;
  form.append(button);
  button.click();
  button.remove();
}
