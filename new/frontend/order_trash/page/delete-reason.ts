/** 주문을 지울 때 까닭을 묻는다. */
import { ask } from '../../shell/hub';

/** 주문 변경 까닭을 고르는 창. 주문 변경 이력 구역이 내놓는다. */
interface ChangeReason {
  prompt(options: {
    orderId: string | undefined;
    collect: boolean;
    title: string;
    hint: string;
  }): Promise<{ code?: string; note?: string } | null | undefined>;
}

/** 폼에 hidden 값을 넣는다(이미 있으면 값만 바꾼다). */
function setHidden(form: HTMLElement, name: string, value: string): void {
  let input = form.querySelector<HTMLInputElement>('input[type="hidden"][name="' + name + '"]');
  if (!input) {
    input = document.createElement('input');
    input.type = 'hidden';
    input.name = name;
    form.appendChild(input);
  }
  input.value = value;
}

/** 까닭을 고르면 폼에 담고 단추를 다시 눌러 제출한다. */
function askThenSubmit(button: HTMLElement, form: HTMLElement, changeReason: ChangeReason): void {
  changeReason.prompt({
    orderId: button.dataset.fomsDeleteReason,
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
}

function onDeleteClick(event: MouseEvent): void {
  const target = event.target as Element;
  const button = target.closest ? target.closest<HTMLElement>('[data-foms-delete-reason]') : null;
  if (!button) return;
  if (button.dataset.fomsReasonPicked === '1') return;   // 두 번째 클릭(실제 제출)은 통과.

  const form = document.getElementById(String(button.getAttribute('form')));
  const changeReason = ask<ChangeReason>('FomsChangeReason');
  if (!form || !changeReason) return;                    // 창이 없으면 기존 흐름 그대로.

  event.preventDefault();
  askThenSubmit(button, form, changeReason);
}

/** 여러 번 불러도 같은 함수라 문서에는 한 번만 걸린다. 창이 두 번 뜨지 않는다. */
export function startDeleteReason(): void {
  document.addEventListener('click', onDeleteClick); // perf-ok: 시작 파일이 허브 표시를 보고 탭마다 한 번만 부른다
}
