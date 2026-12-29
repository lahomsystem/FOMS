/** '내 할 일' 위에 뜨는 처리 창 · 보류 창 · 그림 창. 이때 Esc · 바깥 누름 · 뒤로 가기는 위에 뜬 창이 먼저 받는다. */
import { closeBigPhoto, hideModal, isBigPhotoOpen } from '../../shell/shared-scripts';

const DIALOG = '.modal.show';
/** 날짜를 바꾼 까닭을 묻는 공용 창과 그 창을 닫는 단추. */
const REASON = '.foms-reason-modal';
const REASON_LATER = '.foms-reason-later';
/** 보류 창과 그 창을 닫는 단추. */
const HOLD = '.hd-ov';
const HOLD_CLOSE = '.hd-x';

export function isCovered(): boolean {
  return isBigPhotoOpen() || document.querySelector(`${DIALOG}, ${REASON}, ${HOLD}`) !== null;
}

/** 위에 뜬 창 하나를 닫는다. 답을 기다리는 처리 창은 스스로 닫히지 않게 막고 있어 그대로 남는다. */
export function closeCover(): void {
  if (isBigPhotoOpen()) {
    closeBigPhoto();
    return;
  }
  const later = document.querySelector<HTMLElement>(`${REASON} ${REASON_LATER}, ${HOLD} ${HOLD_CLOSE}`);
  if (later) {
    later.click();
    return;
  }
  const dialog = document.querySelector(DIALOG);
  if (dialog) hideModal(dialog);
}
