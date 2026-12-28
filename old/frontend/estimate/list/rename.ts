/** 견적 이름 고치기 창. 카드 안의 칸은 좁아 긴 이름을 적을 수 없다. */
import { html, setHtml } from '../../shell/html';
import { getEstimates } from '../state';
import { displayNameOf } from './card';
import { renderEstimatesList } from './render';

const WINDOW = html`
  <div class="wd-name-modal__box">
    <div class="wd-name-modal__title">견적 이름 고치기</div>
    <textarea class="form-control wd-name-modal__input estimate-display-name-input" rows="3"></textarea>
    <div class="wd-name-modal__actions">
      <button class="btn btn-outline-secondary estimate-display-name-cancel-btn" type="button">취소</button>
      <button class="btn btn-primary estimate-display-name-save-btn" type="button">저장</button>
    </div>
  </div>`;

/** 비워 두고 저장하면 앞 이름이 그대로 남는다. */
function rename(index: number, written: string): void {
  const name = written.trim();
  const estimate = getEstimates()[index];
  if (!name || !estimate) return;
  estimate.displayName = name;
  setTimeout(renderEstimatesList, 10);
}

export function openRenameWindow(index: number): void {
  if (document.querySelector('.wd-name-modal')) return;
  const overlay = document.createElement('div');
  overlay.className = 'wd-name-modal';
  setHtml(overlay, WINDOW);
  const input = overlay.querySelector('textarea')!;
  input.value = displayNameOf(getEstimates()[index]!);
  const close = () => overlay.remove();
  const save = () => {
    close();
    rename(index, input.value);
  };
  overlay.querySelector('.estimate-display-name-save-btn')!.addEventListener('click', save);
  overlay.querySelector('.estimate-display-name-cancel-btn')!.addEventListener('click', close);
  overlay.addEventListener('click', ({ target }) => {
    if (target === overlay) close();
  });
  input.addEventListener('keydown', (event) => {
    // 한글을 조합하는 중의 Enter 는 글자를 마치는 것이고, Shift 와 함께 누르면 줄을 바꾼다.
    const saving = event.key === 'Enter' && !event.shiftKey && !event.isComposing;
    if (!saving && event.key !== 'Escape') return;
    event.preventDefault();
    if (saving) save();
    else close();
  });
  document.body.append(overlay);
  setTimeout(() => {
    if (!overlay.isConnected) return;
    input.focus();
    input.select();
  }, 0);
}
