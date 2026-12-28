/** 서버에 묻는 동안 화면의 단추를 모두 잠그고, 끝나면 처음부터 잠겨 있던 것만 빼고 다시 연다. */

export function lockButtons(root: HTMLElement): void {
  root.querySelectorAll('button').forEach(function (btn) {
    btn.setAttribute('data-cs-was-disabled', btn.disabled ? '1' : '0');
    btn.disabled = true;
  });
}

export function unlockButtons(root: HTMLElement): void {
  root.querySelectorAll('button').forEach(function (btn) {
    if (btn.getAttribute('data-cs-was-disabled') === '0') btn.disabled = false;
  });
}
