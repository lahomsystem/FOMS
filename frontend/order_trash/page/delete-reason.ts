/** 주문을 지울 때 까닭을 묻는다. */

/** 폼에 hidden 값을 넣는다(이미 있으면 값만 바꾼다). */
function setHidden(form, name, value) {
  let input = form.querySelector('input[type="hidden"][name="' + name + '"]');
  if (!input) {
    input = document.createElement('input');
    input.type = 'hidden';
    input.name = name;
    form.appendChild(input);
  }
  input.value = value;
}

export function startDeleteReason(): void {
  document.addEventListener('click', function (event) {
    var button = event.target.closest ? event.target.closest('[data-foms-delete-reason]') : null;
    if (!button) return;
    if (button.dataset.fomsReasonPicked === '1') return;   // 두 번째 클릭(실제 제출)은 통과.

    var form = document.getElementById(button.getAttribute('form'));
    if (!form || !window.FomsChangeReason) return;         // 자산이 없으면 기존 흐름 그대로.

    event.preventDefault();
    var orderId = button.dataset.fomsDeleteReason;

    window.FomsChangeReason.prompt({
      orderId: orderId,
      collect: true,
      title: '이 주문을 취소하는 이유를 골라주세요',
      hint: '휴지통으로 이동합니다. 나중에 "왜 취소했나"를 묻는 자리에서 이 기록이 근거가 됩니다.',
    }).then(function (picked) {
      if (!picked || !picked.code) return;                 // 닫으면 삭제하지 않는다.
      setHidden(form, 'reason_code', picked.code);
      setHidden(form, 'reason_note', picked.note || '');
      button.dataset.fomsReasonPicked = '1';
      button.click();
    });
  });
}
