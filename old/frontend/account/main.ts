// 내 정보 화면의 비밀번호 칸 검사. 어긋난 칸에 안내 글을 달아 브라우저가 보내지 못하게 한다.
function onConfirmInput(this: HTMLInputElement): void {
  const newPassword = (document.getElementById('new_password') as HTMLInputElement).value;
  const confirmPassword = this.value;

  if (newPassword && newPassword !== confirmPassword) {
    this.setCustomValidity('비밀번호가 일치하지 않습니다.');
  } else {
    this.setCustomValidity('');
  }
}

function onNewPasswordInput(this: HTMLInputElement): void {
  const currentPassword = (document.getElementById('current_password') as HTMLInputElement).value;

  if (this.value && !currentPassword) {
    this.setCustomValidity('현재 비밀번호를 먼저 입력해주세요.');
  } else {
    this.setCustomValidity('');

    // 확인 칸도 다시 본다.
    const confirmPassword = document.getElementById('confirm_password') as HTMLInputElement;
    if (confirmPassword.value && this.value !== confirmPassword.value) {
      confirmPassword.setCustomValidity('비밀번호가 일치하지 않습니다.');
    } else {
      confirmPassword.setCustomValidity('');
    }
  }
}

const newPasswordField = document.getElementById('new_password') as HTMLInputElement;
newPasswordField.addEventListener('input', onNewPasswordInput);
(document.getElementById('confirm_password') as HTMLInputElement).addEventListener('input', onConfirmInput);

// 이 파일이 실리기 전에 적은 비밀번호까지 본 뒤에야 보낼 수 있게 한다.
onNewPasswordInput.call(newPasswordField);
(document.querySelector('[data-profile-save]') as HTMLButtonElement).type = 'submit';

export {};
